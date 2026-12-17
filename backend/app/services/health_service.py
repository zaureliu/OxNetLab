"""Deterministic operational health (HEALTHY / WARNING / CRITICAL).

Classifies connectivity and resource state from data the monitor already
collects. This module never opens sockets, never pings and never runs DNS
or HTTP checks of its own.
"""
from __future__ import annotations

from ipaddress import ip_address, ip_network
from typing import Any

from sqlalchemy.orm import Session

from app.collectors.system_collector import get_system_collector, select_active_interface
from app.models import Alert, DnsCheckResult, MetricSample
from app.services import settings_service, target_status

HEALTHY = "HEALTHY"
WARNING = "WARNING"
CRITICAL = "CRITICAL"
UNKNOWN = "UNKNOWN"
INITIALIZING = "INITIALIZING"

_RANK = {HEALTHY: 0, INITIALIZING: 1, UNKNOWN: 1, WARNING: 2, CRITICAL: 3}
_PRIVATE_NETS = (
    ip_network("10.0.0.0/8"),
    ip_network("172.16.0.0/12"),
    ip_network("192.168.0.0/16"),
    ip_network("127.0.0.0/8"),
    ip_network("169.254.0.0/16"),
)


def _rank(status: str) -> int:
    return _RANK.get(status, 1)


def _worst(*statuses: str) -> str:
    return max(statuses, key=_rank) if statuses else HEALTHY


def _check(name: str, status: str, detail: str) -> dict[str, str]:
    return {"name": name, "status": status, "detail": detail}


def is_loopback_address(address: str) -> bool:
    value = (address or "").strip().lower()
    return value in {"127.0.0.1", "::1", "localhost"} or value.startswith("127.")


def is_private_address(address: str) -> bool:
    """True for RFC1918 / loopback / link-local IPv4. Hostnames count as public."""
    if is_loopback_address(address):
        return True
    try:
        parsed = ip_address(address.split("%")[0])
    except ValueError:
        return False
    return any(parsed in network for network in _PRIVATE_NETS)


def _is_loopback_iface(iface: dict) -> bool:
    name = str(iface.get("name") or "").lower()
    if "loopback" in name or name in {"lo", "localhost"}:
        return True
    ipv4 = iface.get("ipv4") or []
    return bool(ipv4) and all(is_loopback_address(addr) for addr in ipv4)


def _float_setting(settings: dict[str, str], key: str, default: float) -> float:
    raw = settings.get(key)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def classify_app(
    database_ok: bool,
    collector_running: bool,
    *,
    initializing: bool = False,
) -> dict[str, str]:
    if not database_ok:
        return _check("app", CRITICAL, "banco de dados indisponível")
    if initializing:
        return _check("app", INITIALIZING, "aguardando primeira amostra")
    if not collector_running:
        return _check("app", CRITICAL, "coletor em segundo plano parado")
    return _check("app", HEALTHY, "aplicação e coletor em execução")


def classify_local_interface(interfaces: list[dict]) -> dict[str, str]:
    if not interfaces:
        return _check("local_interface", UNKNOWN, "ainda sem dados de interface")
    up = [iface for iface in interfaces if iface.get("is_up") and not _is_loopback_iface(iface)]
    if not up:
        return _check("local_interface", CRITICAL, "nenhuma interface não-loopback está UP")
    active = select_active_interface(interfaces)
    label = active["name"] if active else up[0]["name"]
    ipv4 = ""
    if active and active.get("ipv4"):
        ipv4 = f" ({active['ipv4'][0]})"
    return _check("local_interface", HEALTHY, f"{len(up)} interface(s) UP · {label}{ipv4}")


def _gateway_targets(targets: list[dict]) -> list[dict]:
    named = [
        target
        for target in targets
        if target.get("enabled") and "gateway" in str(target.get("name") or "").lower()
    ]
    if named:
        return named
    return [
        target
        for target in targets
        if target.get("enabled")
        and is_private_address(str(target.get("address") or ""))
        and not is_loopback_address(str(target.get("address") or ""))
    ]


def classify_gateway(targets: list[dict]) -> dict[str, str] | None:
    gateways = _gateway_targets(targets)
    if not gateways:
        return None
    target = gateways[0]
    label = f"{target.get('name')} ({target.get('address')})"
    online = target.get("online")
    consecutive_failures = int(target.get("consecutive_failures") or 0)
    if online is True:
        latency = target.get("current_latency_ms")
        extra = f" · {latency:.1f} ms" if isinstance(latency, (int, float)) else ""
        return _check("gateway", HEALTHY, f"{label} alcançável{extra}")
    if online is False and consecutive_failures >= 3:
        return _check("gateway", CRITICAL, f"{label} offline ({consecutive_failures} falhas consecutivas)")
    if online is False:
        return _check("gateway", WARNING, f"{label} falhando ({consecutive_failures} falha(s) consecutiva(s))")
    return _check("gateway", UNKNOWN, f"{label} sem amostras ainda")


def _public_targets(targets: list[dict]) -> list[dict]:
    return [
        target
        for target in targets
        if target.get("enabled") and not is_private_address(str(target.get("address") or ""))
    ]


def classify_internet(targets: list[dict]) -> dict[str, str] | None:
    public = _public_targets(targets)
    if not public:
        return None
    online = [target for target in public if target.get("online") is True]
    offline = [target for target in public if target.get("online") is False]
    if online and not offline:
        best = min(online, key=lambda item: item.get("latency_avg_ms") if item.get("latency_avg_ms") is not None else 1e9)
        latency = best.get("current_latency_ms")
        jitter = best.get("jitter_ms")
        loss = best.get("packet_loss_pct") or 0.0
        parts = [f"{len(online)} destino(s) público(s) alcançável(is)"]
        if isinstance(latency, (int, float)):
            parts.append(f"{best.get('name')} {latency:.1f} ms")
        if isinstance(jitter, (int, float)):
            parts.append(f"jitter {jitter:.1f} ms")
        parts.append(f"loss {loss:.0f}%")
        status = WARNING if loss >= 10.0 or (isinstance(latency, (int, float)) and latency >= 300) else HEALTHY
        return _check("internet", status, " · ".join(parts))
    if offline and not online:
        mature = all(int(target.get("consecutive_failures") or 0) >= 3 for target in offline)
        status = CRITICAL if mature else WARNING
        return _check("internet", status, f"todos os {len(offline)} destinos públicos offline")
    if offline:
        names = ", ".join(str(target.get("name")) for target in offline[:3])
        return _check("internet", WARNING, f"{len(offline)}/{len(public)} destinos públicos offline ({names})")
    return _check("internet", UNKNOWN, "destinos públicos sem amostras ainda")


def classify_dns(dns_results: list[dict]) -> dict[str, str] | None:
    if not dns_results:
        return None
    failures = [row for row in dns_results if not row.get("success")]
    if not failures:
        return _check("dns", HEALTHY, f"{len(dns_results)} domínio(s) resolvidos")
    names = ", ".join(str(row.get("domain")) for row in failures[:4])
    if len(failures) == len(dns_results):
        return _check("dns", CRITICAL, f"falha em todos os resolvers ({names})")
    return _check("dns", WARNING, f"{len(failures)}/{len(dns_results)} domínio(s) falharam ({names})")


def _resource_reasons(snapshot: dict | None, settings: dict[str, str]) -> list[tuple[str, str]]:
    if not snapshot:
        return []
    reasons: list[tuple[str, str]] = []
    cpu_limit = _float_setting(settings, "cpu_threshold_percent", 90.0)
    ram_limit = _float_setting(settings, "ram_threshold_percent", 90.0)
    disk_min = _float_setting(settings, "disk_min_free_gb", 2.0)
    cpu = float(snapshot.get("cpu_total") or 0.0)
    ram = float(snapshot.get("ram_percent") or 0.0)
    disk_free = float(snapshot.get("disk_free_gb") or 0.0)
    if cpu > cpu_limit:
        reasons.append((WARNING, f"CPU {cpu:.1f}% acima de {cpu_limit:.0f}%"))
    if ram > ram_limit:
        reasons.append((WARNING, f"RAM {ram:.1f}% acima de {ram_limit:.0f}%"))
    if disk_free < disk_min:
        reasons.append((WARNING, f"disco com {disk_free:.1f} GB livres (mínimo {disk_min:.1f} GB)"))
    return reasons


def _alert_reasons(alerts: list[Any]) -> list[tuple[str, str]]:
    reasons: list[tuple[str, str]] = []
    for alert in alerts:
        severity = str(getattr(alert, "severity", None) or (alert.get("severity") if isinstance(alert, dict) else "") or "")
        title = str(getattr(alert, "title", None) or (alert.get("title") if isinstance(alert, dict) else "") or "alerta")
        if severity == "CRITICAL":
            reasons.append((CRITICAL, title))
        elif severity in {"HIGH", "MEDIUM"}:
            reasons.append((WARNING, title))
    return reasons


def build_overview(
    *,
    database_ok: bool,
    collector_running: bool,
    last_cycle_ts: float | None,
    snapshot: dict | None,
    interfaces: list[dict],
    targets: list[dict],
    dns_results: list[dict],
    alerts: list[Any],
    settings: dict[str, str],
    initializing: bool = False,
) -> dict:
    """Pure classifier. Returns a JSON-ready overview dict."""
    checks = [
        classify_app(database_ok, collector_running, initializing=initializing),
        classify_local_interface(interfaces),
    ]
    gateway = classify_gateway(targets)
    internet = classify_internet(targets)
    dns = classify_dns(dns_results)
    if gateway is not None:
        checks.append(gateway)
    if internet is not None:
        checks.append(internet)
    if dns is not None:
        checks.append(dns)

    extra = [] if initializing else (_resource_reasons(snapshot, settings) + _alert_reasons(alerts))
    if initializing and database_ok:
        overall = INITIALIZING
    else:
        overall = _worst(*(item["status"] for item in checks), *(status for status, _ in extra))

    reasons: list[str] = []
    for check in checks:
        if check["status"] in {WARNING, CRITICAL}:
            reasons.append(f"{check['name']}: {check['detail']}")
    for status, text in extra:
        if status in {WARNING, CRITICAL}:
            reasons.append(text)

    active_alert_count = len(alerts)
    return {
        "overall": overall,
        "checks": checks,
        "reasons": reasons[:12],
        "active_alert_count": active_alert_count,
        "last_cycle_ts": last_cycle_ts,
    }


def latest_dns_by_domain(db: Session, limit: int = 80) -> list[dict]:
    rows = (
        db.query(DnsCheckResult)
        .order_by(DnsCheckResult.ts.desc())
        .limit(limit)
        .all()
    )
    seen: set[str] = set()
    latest: list[dict] = []
    for row in rows:
        if row.domain in seen:
            continue
        seen.add(row.domain)
        latest.append(
            {
                "domain": row.domain,
                "success": row.success,
                "error": row.error,
                "duration_ms": row.duration_ms,
                "ts": row.ts,
            }
        )
    return latest


def latest_snapshot_dict(db: Session) -> dict | None:
    row = db.query(MetricSample).order_by(MetricSample.ts.desc()).first()
    if row is None:
        return None
    return {
        "ts": row.ts,
        "cpu_total": row.cpu_total,
        "ram_percent": row.ram_percent,
        "ram_available_mb": row.ram_available_mb,
        "disk_free_gb": row.disk_free_gb,
        "disk_percent": row.disk_percent,
        "upload_bps": row.upload_bps,
        "download_bps": row.download_bps,
        "uptime_seconds": row.uptime_seconds,
    }


def build_overview_from_db(
    db: Session,
    *,
    database_ok: bool,
    collector_running: bool,
    last_cycle_ts: float | None,
    snapshot: dict | None = None,
    interfaces: list[dict] | None = None,
    targets: list[dict] | None = None,
    dns_results: list[dict] | None = None,
    alerts: list[Any] | None = None,
    settings: dict[str, str] | None = None,
    initializing: bool = False,
) -> dict:
    """Load current telemetry from SQLite + cached collector and classify it.

    Callers that already have fresh cycle data should pass it in so this
    function does not repeat target/DNS queries.
    """
    if settings is None:
        settings = settings_service.get_all_settings(db)
    if snapshot is None:
        snapshot = latest_snapshot_dict(db)
    if interfaces is None:
        _upload, _download, interfaces = get_system_collector().collect_network_view()
    if targets is None:
        targets = target_status.compute_all_target_statuses(db)
    if dns_results is None:
        dns_results = latest_dns_by_domain(db)
    if alerts is None:
        alerts = db.query(Alert).filter(Alert.status == "active").all()
    return build_overview(
        database_ok=database_ok,
        collector_running=collector_running,
        last_cycle_ts=last_cycle_ts,
        snapshot=snapshot,
        interfaces=interfaces,
        targets=targets,
        dns_results=dns_results,
        alerts=alerts,
        settings=settings,
        initializing=initializing,
    )
