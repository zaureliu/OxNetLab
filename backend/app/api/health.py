"""Health endpoint confirming app, database and collector state."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.config import config
from app.database import check_database, get_db
from app.services.monitor_service import monitor_service

router = APIRouter()


@router.get("/api/health", response_model=schemas.HealthResponse)
def health(db: Session = Depends(get_db)) -> schemas.HealthResponse:
    database_ok = check_database()
    collector_running = monitor_service.running and monitor_service.last_cycle_ts is not None
    healthy = database_ok and collector_running
    return schemas.HealthResponse(
        status="ok" if healthy else "degraded",
        app=config.APP_NAME,
        version=config.VERSION,
        database_ok=database_ok,
        collector_running=collector_running,
        last_cycle_ts=monitor_service.last_cycle_ts,
        timestamp=datetime.now(timezone.utc),
    )
