"""Background monitor loop orchestrating collectors, persistence, alerts and WS fan-out."""
import asyncio
import json
import logging
import time

from sqlalchemy.orm import Session

from app.collectors.dns_service import measure_domain
from app.collectors.http_check_service import check_url, close_http_client
from app.collectors.ping_service import ping_host
from app.collectors.system_collector import get_system_collector
from app.database import SessionLocal
from app.models import Alert, DnsCheckResult, HttpCheckResult, HttpEndpoint, MetricSample, PingResult, Target
from app.services import settings_service, target_status
from app.services.alert_engine import (
    build_http_conditions,
    build_system_conditions,
    build_target_conditions,
    sync_alerts,
)
from app.services.health_service import build_overview_from_db
from app.ws_manager import broadcast_event, manager

logger = logging.getLogger(__name__)

# Concurrency caps for probe fan-out. Ping spawns one subprocess per target
# and HTTP checks share one client, so an unbounded gather over a large
# configured list could exhaust processes or sockets in a single cycle.
_MAX_CONCURRENT_PINGS = 20
_MAX_CONCURRENT_HTTP_CHECKS = 10


async def _gather_bounded(coroutines, limit: int) -> list:
    """``asyncio.gather`` with at most ``limit`` coroutines running at once.

    Order and ``return_exceptions=True`` semantics match ``asyncio.gather``.
    """
    semaphore = asyncio.Semaphore(limit)

    async def run(coroutine):
        async with semaphore:
            return await coroutine

    return await asyncio.gather(*(run(coroutine) for coroutine in coroutines), return_exceptions=True)


class MonitorService:
    """Owns the periodic collection task. One instance per application."""

    def __init__(self) -> None:
        self.collector = get_system_collector()
        self.running = False
        self.last_cycle_ts: float | None = None
        self.last_overview: dict | None = None
        self.cycles_completed = 0
        self._task: asyncio.Task | None = None
        self._last_dns_run = 0.0
        self._last_http_run = 0.0
        self._last_retention_sweep = 0.0
        self.started_ts = time.time()
        self.last_cycle_duration_ms: float | None = None

    async def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self.running = True
        self.started_ts = time.time()
        self._task = asyncio.create_task(self._loop(), name="oxnetlab-monitor")
        logger.info("Monitor service started")

    async def stop(self) -> None:
        self.running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                logger.info("Monitor service stopped")
            self._task = None
        await close_http_client()

    async def _loop(self) -> None:
        while self.running:
            cycle_started = time.time()
            interval = 5.0
            db = SessionLocal()
            try:
                settings = settings_service.get_all_settings(db)
                interval = float(settings["collect_interval_seconds"])
                await self.run_cycle(db, settings)
                self.cycles_completed += 1
                self.last_cycle_ts = time.time()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - a failed cycle must never kill the loop
                logger.exception("Monitor cycle failed; retrying next tick")
            finally:
                db.close()
            elapsed = time.time() - cycle_started
            await asyncio.sleep(max(0.2, interval - elapsed))

    async def run_cycle(self, db: Session, settings: dict[str, str]) -> None:
        now = time.time()

        # 1) System metrics -------------------------------------------------
        snapshot = self.collector.collect()
        db.add(
            MetricSample(
                ts=snapshot["ts"],
                cpu_total=snapshot["cpu_total"],
                cpu_per_core_json=json.dumps(snapshot["cpu_per_core"]),
                ram_used_mb=snapshot["ram_used_mb"],
                ram_available_mb=snapshot["ram_available_mb"],
                ram_percent=snapshot["ram_percent"],
                disk_total_gb=snapshot["disk_total_gb"],
                disk_free_gb=snapshot["disk_free_gb"],
                disk_percent=snapshot["disk_percent"],
                disks_json=json.dumps(snapshot["disks"]),
                upload_bps=snapshot["upload_bps"],
                download_bps=snapshot["download_bps"],
                uptime_seconds=snapshot["uptime_seconds"],
            )
        )
        db.commit()
        snapshot["backend_uptime_seconds"] = round(max(0.0, time.time() - self.started_ts), 0)
        snapshot["ws_clients"] = manager.active_count
        snapshot["cycle_duration_ms"] = self.last_cycle_duration_ms
        await broadcast_event("metrics", snapshot)

        # 2) Ping sweep (concurrent, one probe per enabled target) ----------
        ping_timeout_ms = int(float(settings["ping_timeout_ms"]))
        targets = db.query(Target).filter(Target.enabled.is_(True)).all()
        outcomes = await _gather_bounded(
            [ping_host(target.address, ping_timeout_ms) for target in targets],
            _MAX_CONCURRENT_PINGS,
        )
        for target, outcome in zip(targets, outcomes):
            if isinstance(outcome, Exception):
                success, latency, error = False, None, f"{type(outcome).__name__}: {outcome}"
            else:
                success, latency, error = outcome
            db.add(PingResult(target_id=target.id, ts=now, success=success, latency_ms=latency, error=error))
        if targets:
            db.commit()
        target_statuses = target_status.compute_all_target_statuses(db)
        await broadcast_event("targets", target_statuses)

        # 3) DNS checks -----------------------------------------------------
        dns_interval = float(settings["dns_check_interval_seconds"])
        new_dns: list[dict] = []
        if now - self._last_dns_run >= dns_interval:
            self._last_dns_run = now
            for domain in settings_service.get_domains(db):
                result = await measure_domain(domain)
                db.add(
                    DnsCheckResult(
                        domain=result["domain"],
                        resolver=result["resolver"],
                        success=result["success"],
                        ips_json=json.dumps(result["ips"]),
                        duration_ms=result["duration_ms"],
                        error=result["error"],
                        ts=result["ts"],
                    )
                )
                new_dns.append(result)
            if new_dns:
                db.commit()
                await broadcast_event("dns", new_dns)

        # 4) HTTP checks ----------------------------------------------------
        http_interval = float(settings["http_check_interval_seconds"])
        endpoint_statuses: list[dict] = []
        if now - self._last_http_run >= http_interval:
            self._last_http_run = now
            endpoints = db.query(HttpEndpoint).filter(HttpEndpoint.enabled.is_(True)).all()
            results = await _gather_bounded(
                [check_url(endpoint.url) for endpoint in endpoints],
                _MAX_CONCURRENT_HTTP_CHECKS,
            )
            for endpoint, outcome in zip(endpoints, results):
                if isinstance(outcome, Exception):
                    payload = {
                        "url": endpoint.url,
                        "status_code": None,
                        "online": False,
                        "duration_ms": None,
                        "error": f"{type(outcome).__name__}: {outcome}"[:255],
                        "ts": now,
                    }
                else:
                    payload = outcome
                db.add(
                    HttpCheckResult(
                        endpoint_id=endpoint.id,
                        url=payload["url"],
                        status_code=payload["status_code"],
                        online=payload["online"],
                        duration_ms=payload["duration_ms"],
                        error=payload["error"],
                        ts=payload["ts"],
                    )
                )
            db.commit()

        endpoint_statuses = target_status.compute_endpoint_statuses(db)
        await broadcast_event("http", endpoint_statuses)

        # 5) Alert evaluation ----------------------------------------------
        persist_n = 3
        try:
            persist_n = max(1, min(12, int(float(settings.get("alert_persistence_samples", "3")))))
        except (TypeError, ValueError, OverflowError):
            persist_n = 3
        recent_rows = (
            db.query(MetricSample.cpu_total, MetricSample.ram_percent, MetricSample.ram_available_mb)
            .order_by(MetricSample.ts.desc())
            .limit(persist_n)
            .all()
        )
        recent_snapshots = [
            {
                "cpu_total": row.cpu_total,
                "ram_percent": row.ram_percent,
                "ram_available_mb": row.ram_available_mb,
            }
            for row in reversed(recent_rows)
        ]
        conditions = (
            build_system_conditions(snapshot, settings, recent_snapshots)
            + build_target_conditions(target_statuses, settings)
            + build_http_conditions(endpoint_statuses)
        )
        created, resolved = sync_alerts(db, conditions, float(settings["alert_cooldown_seconds"]))
        if created or resolved:
            await broadcast_event(
                "alerts",
                {
                    "created": [
                        {
                            "id": row.id,
                            "type": row.type,
                            "severity": row.severity,
                            "title": row.title,
                            "source": row.source,
                        }
                        for row in created
                    ],
                    "resolved": [{"id": row.id, "title": row.title} for row in resolved],
                },
            )

        # 6) Operational health snapshot (no extra probes) ------------------
        active_alerts = db.query(Alert).filter(Alert.status == "active").all()
        _upload, _download, interfaces = self.collector.collect_network_view()
        overview = build_overview_from_db(
            db,
            database_ok=True,
            collector_running=True,
            last_cycle_ts=now,
            snapshot=snapshot,
            interfaces=interfaces,
            targets=target_statuses,
            settings=settings,
            alerts=active_alerts,
        )
        self.last_overview = overview
        await broadcast_event("health", overview)

        # 7) Retention sweep ------------------------------------------------
        sweep_interval = _retention_sweep_interval(settings)
        if now - self._last_retention_sweep >= sweep_interval:
            self._last_retention_sweep = now
            deleted = apply_retention(db, float(settings["retention_hours"]))
            if deleted:
                logger.info("Retention sweep removed %s stale rows", deleted)
        self.last_cycle_duration_ms = round((time.time() - now) * 1000.0, 1)


def _retention_sweep_interval(settings: dict[str, str]) -> float:
    from app.config import config

    return max(config.RETENTION_SWEEP_SECONDS, 60.0)


def apply_retention(db: Session, retention_hours: float) -> int:
    """Delete rows older than ``retention_hours``. Returns removed count."""
    cutoff = time.time() - retention_hours * 3600.0
    removed = 0
    for model in (MetricSample, PingResult, DnsCheckResult, HttpCheckResult):
        removed += db.query(model).filter(model.ts < cutoff).delete(synchronize_session=False)
    db.commit()
    return removed


monitor_service = MonitorService()
