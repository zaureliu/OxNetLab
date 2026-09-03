"""Runtime identity and operational mode (read-only)."""
from fastapi import APIRouter

from app import schemas
from app.config import config
from app.paths import is_frozen, monitor_mode_enabled
from app.services.monitor_service import monitor_service
from app.ws_manager import manager

router = APIRouter()


@router.get("/api/runtime", response_model=schemas.RuntimeInfo)
def runtime() -> schemas.RuntimeInfo:
    snapshot = getattr(monitor_service.collector, "_last_snapshot", None) or {}
    started = monitor_service.started_ts
    return schemas.RuntimeInfo(
        app=config.APP_NAME,
        version=config.VERSION,
        monitor_mode=monitor_mode_enabled(),
        readonly=monitor_mode_enabled(),
        frozen=is_frozen(),
        bind_host=config.HOST,
        bind_port=config.PORT,
        started_ts=started,
        last_cycle_ts=monitor_service.last_cycle_ts,
        last_cycle_duration_ms=monitor_service.last_cycle_duration_ms,
        ws_clients=manager.active_count,
        self_cpu_percent=snapshot.get("self_cpu_percent"),
        self_cpu_host_pct=snapshot.get("self_cpu_host_pct"),
        self_rss_mb=snapshot.get("self_rss_mb"),
        collector_running=monitor_service.running,
    )
