"""Alert listing, filtering and acknowledgement."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.models import Alert

router = APIRouter(prefix="/api/alerts")


@router.get("", response_model=list[schemas.AlertOut])
def list_alerts(
    status: str | None = Query(default=None, pattern="^(active|resolved)$"),
    severity: str | None = Query(default=None),
    type: str | None = Query(default=None),
    minutes: int = Query(default=None, ge=1, le=60 * 24 * 365),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[Alert]:
    query = db.query(Alert)
    if status:
        query = query.filter(Alert.status == status)
    if severity:
        query = query.filter(Alert.severity == severity.upper())
    if type:
        query = query.filter(Alert.type == type)
    if minutes:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        query = query.filter(Alert.first_seen_at >= cutoff)
    return query.order_by(Alert.last_seen_at.desc()).limit(limit).all()


@router.post("/{alert_id}/ack", response_model=schemas.AlertOut)
def acknowledge_alert(alert_id: int, payload: schemas.AlertAckRequest, db: Session = Depends(get_db)) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.acknowledged = payload.acknowledged
    db.commit()
    db.refresh(alert)
    return alert
