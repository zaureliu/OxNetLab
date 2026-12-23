"""Alert engine: threshold evaluation plus deduplication/cooldown persistence.

Rules produce transient ``AlertCondition`` objects each cycle; the engine then
reconciles them against stored alerts so that a condition firing every cycle
updates a single row instead of flooding the table. When the condition clears,
the matching alert transitions to ``resolved``.
"""
import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.collectors.system_collector import disk_health
from app.models import Alert, utc_now

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AlertCondition:
    type: str
    severity: str
    title: str
    description: str
    source: str
    observed: float | None = None
    threshold: float | None = None

    @property
    def dedup_key(self) -> tuple[str, str]:
        return (self.type, self.source)


def _fmt(value: float | None, suffix: str) -> str:
    if value is None:
        return "n/a"
    return f"{value:.1f}{suffix}"


def _persistence_window(settings: dict, recent_snapshots: list[dict] | None) -> tuple[int, list[dict]]:
    """Return ``(required_samples, window)``.

    When ``recent_snapshots`` is omitted the caller is a unit test of the
    instantaneous rule, so persistence is 1. The monitor always passes the
    last N persisted samples so isolated spikes do not open CPU/RAM alerts.
    """
    if recent_snapshots is None:
        return 1, []
    try:
        required = int(float(settings.get("alert_persistence_samples", "3")))
    except (TypeError, ValueError, OverflowError):
        required = 3
    required = max(1, min(12, required))
    return required, list(recent_snapshots)


def build_system_conditions(
    snapshot: dict,
    settings: dict,
    recent_snapshots: list[dict] | None = None,
) -> list[AlertCondition]:
    """CPU, RAM and disk-space rules evaluated against the latest snapshot.

    CPU and RAM require ``alert_persistence_samples`` consecutive readings
    above threshold when ``recent_snapshots`` is provided (monitor path).
    Disk space is evaluated on the current snapshot only.
    """
    conditions: list[AlertCondition] = []
    required, recent = _persistence_window(settings, recent_snapshots)
    series = recent if recent else [snapshot]
    window = series[-required:]

    cpu_limit = float(settings["cpu_threshold_percent"])
    cpu_persistent = len(window) >= required and all(
        float(sample.get("cpu_total") or 0.0) > cpu_limit for sample in window
    )
    if cpu_persistent:
        conditions.append(
            AlertCondition(
                type="cpu_high",
                severity="HIGH",
                title="CPU usage above threshold",
                description=(
                    f"Total CPU at {snapshot['cpu_total']:.1f}% exceeds the configured "
                    f"limit of {cpu_limit:.1f}% for {required} consecutive sample(s)."
                ),
                source="system.cpu",
                observed=snapshot["cpu_total"],
                threshold=cpu_limit,
            )
        )

    ram_limit = float(settings["ram_threshold_percent"])
    ram_persistent = len(window) >= required and all(
        float(sample.get("ram_percent") or 0.0) > ram_limit for sample in window
    )
    if ram_persistent:
        conditions.append(
            AlertCondition(
                type="ram_high",
                severity="HIGH",
                title="RAM usage above threshold",
                description=(
                    f"Memory at {snapshot['ram_percent']:.1f}% "
                    f"({snapshot.get('ram_available_mb', 0.0):.0f} MB free) exceeds {ram_limit:.1f}% "
                    f"for {required} consecutive sample(s)."
                ),
                source="system.ram",
                observed=snapshot["ram_percent"],
                threshold=ram_limit,
            )
        )

    min_free_gb = float(settings["disk_min_free_gb"])
    for disk in snapshot.get("disks", []):
        health = disk_health(
            float(disk.get("percent") or 0.0),
            float(disk.get("free_gb") or 0.0),
            disk.get("total_gb"),
            min_free_gb=min_free_gb,
        )
        if health == "HEALTHY":
            continue
        conditions.append(
            AlertCondition(
                type="disk_low_free",
                severity="HIGH" if health == "CRITICAL" else "MEDIUM",
                title=f"Low free space on {disk['mount']}",
                description=(
                    f"{disk['mount']} is {health}: {disk.get('percent', 0.0):.1f}% used, "
                    f"{float(disk.get('free_gb') or 0.0):.1f} GB free "
                    f"of {float(disk.get('total_gb') or 0.0):.1f} GB."
                ),
                source=f"disk:{disk['mount']}",
                observed=disk.get("percent"),
                threshold=min_free_gb,
            )
        )
    return conditions


def build_target_conditions(statuses: list[dict], settings: dict) -> list[AlertCondition]:
    """Per-target availability, latency and packet-loss rules."""
    conditions: list[AlertCondition] = []
    latency_limit = float(settings["latency_threshold_ms"])
    loss_limit = float(settings["packet_loss_threshold_pct"])

    for status in statuses:
        label = f"{status['name']} ({status['address']})"
        window = int(status.get("samples_in_window", 0))
        consecutive_failures = int(status.get("consecutive_failures") or 0)

        if status.get("online") is False and consecutive_failures >= 3:
            conditions.append(
                AlertCondition(
                    type="target_offline",
                    severity="HIGH",
                    title=f"Target offline: {label}",
                    description=(
                        f"{consecutive_failures} consecutive probes failed"
                        + (f"; last error: {status['last_error']}" if status.get("last_error") else ".")
                    ),
                    source=f"target:{status['id']}",
                    observed=None,
                    threshold=None,
                )
            )

        avg_latency = status.get("latency_avg_ms")
        if status.get("online") and avg_latency is not None and avg_latency > latency_limit:
            conditions.append(
                AlertCondition(
                    type="latency_high",
                    severity="MEDIUM",
                    title=f"High latency to {label}",
                    description=(
                        f"Average latency {_fmt(avg_latency, ' ms')} above limit "
                        f"{_fmt(latency_limit, ' ms')}."
                    ),
                    source=f"target:{status['id']}",
                    observed=avg_latency,
                    threshold=latency_limit,
                )
            )

        loss = status.get("packet_loss_pct", 0.0) or 0.0
        # A fully offline target already raises target_offline; avoid double-alerting.
        if window >= 5 and loss >= loss_limit and status.get("online") is not False:
            conditions.append(
                AlertCondition(
                    type="packet_loss_high",
                    severity="HIGH",
                    title=f"Packet loss on {label}",
                    description=f"{loss:.1f}% of probes failed in the last {window} samples (limit {loss_limit:.1f}%).",
                    source=f"target:{status['id']}",
                    observed=loss,
                    threshold=loss_limit,
                )
            )
    return conditions


def build_http_conditions(statuses: list[dict]) -> list[AlertCondition]:
    """HTTP monitor rule: enabled endpoint without a successful recent check."""
    conditions: list[AlertCondition] = []
    for status in statuses:
        if not status.get("enabled"):
            continue
        if status.get("online") is False:
            detail = status.get("last_error") or "no successful response recorded"
            conditions.append(
                AlertCondition(
                    type="http_endpoint_down",
                    severity="HIGH",
                    title=f"HTTP endpoint down: {status['name']}",
                    description=f"{status['url']} reported: {detail}",
                    source=f"http:{status['id']}",
                    observed=float(status["last_status_code"]) if status.get("last_status_code") else None,
                    threshold=200.0,
                )
            )
    return conditions


def sync_alerts(db: Session, conditions: list[AlertCondition], cooldown_seconds: float) -> tuple[list[Alert], list[Alert]]:
    """Reconcile ``conditions`` with stored alerts.

    - Active alert for the same (type, source): update counters only (dedup).
    - Same key resolved within cooldown: suppress re-opening.
    - Active alerts whose condition disappeared: mark resolved.

    Returns ``(created_alerts, resolved_alerts)`` for WebSocket fan-out.
    """
    now = utc_now()
    active_rows = db.query(Alert).filter(Alert.status == "active").all()
    active_by_key = {(row.type, row.source): row for row in active_rows}

    seen_keys: set[tuple[str, str]] = set()
    created: list[Alert] = []

    for condition in conditions:
        seen_keys.add(condition.dedup_key)
        existing = active_by_key.get(condition.dedup_key)
        if existing is not None:
            existing.last_seen_at = now
            existing.occurrence_count += 1
            existing.observed_value = condition.observed
            existing.description = condition.description
            continue

        last_resolved = (
            db.query(Alert)
            .filter(
                Alert.type == condition.type,
                Alert.source == condition.source,
                Alert.status == "resolved",
            )
            .order_by(Alert.resolved_at.desc())
            .first()
        )
        if last_resolved is not None and last_resolved.resolved_at is not None:
            elapsed = (now - last_resolved.resolved_at).total_seconds()
            if elapsed < cooldown_seconds:
                logger.debug("Alert %s/%s suppressed by cooldown (%.0fs)", condition.type, condition.source, elapsed)
                continue

        row = Alert(
            type=condition.type,
            severity=condition.severity,
            title=condition.title,
            description=condition.description,
            source=condition.source,
            observed_value=condition.observed,
            threshold=condition.threshold,
            status="active",
            first_seen_at=now,
            last_seen_at=now,
        )
        db.add(row)
        db.flush()
        created.append(row)
        logger.info("ALERT [%s] %s", condition.severity, condition.title)

    resolved: list[Alert] = []
    for key, row in active_by_key.items():
        if key not in seen_keys:
            row.status = "resolved"
            row.resolved_at = now
            row.last_seen_at = now
            resolved.append(row)
            logger.info("RESOLVED %s/%s", row.type, row.source)

    db.commit()
    return created, resolved
