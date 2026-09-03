"""Health endpoint confirming app, database, collector and operational state."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.config import config
from app.database import check_database, get_db
from app.paths import monitor_mode_enabled
from app.services.health_service import build_overview_from_db
from app.services.monitor_service import monitor_service

router = APIRouter()


@router.get("/api/health", response_model=schemas.HealthResponse)
def health(db: Session = Depends(get_db)) -> schemas.HealthResponse:
    database_ok = check_database()
    loop_alive = bool(monitor_service.running)
    has_sample = monitor_service.last_cycle_ts is not None
    collector_running = loop_alive and has_sample
    initializing = loop_alive and not has_sample
    healthy = database_ok and collector_running
    # Prefer the last cycle snapshot so this endpoint never contends with the
    # monitor's open SQLite session. Tests (collector off) compute on the fly.
    overview = None if initializing else monitor_service.last_overview
    if overview is None:
        overview = build_overview_from_db(
            db,
            database_ok=database_ok,
            collector_running=collector_running,
            last_cycle_ts=monitor_service.last_cycle_ts,
            initializing=initializing,
        )
    return schemas.HealthResponse(
        status="ok" if healthy else "degraded",
        app=config.APP_NAME,
        version=config.VERSION,
        database_ok=database_ok,
        collector_running=collector_running,
        last_cycle_ts=monitor_service.last_cycle_ts,
        timestamp=datetime.now(timezone.utc),
        overall=overview["overall"],
        checks=overview["checks"],
        reasons=overview["reasons"],
        active_alert_count=overview["active_alert_count"],
        monitor_mode=monitor_mode_enabled(),
    )
