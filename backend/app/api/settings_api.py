"""Settings read/update endpoints backed by the settings table."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.services import settings_service

router = APIRouter(prefix="/api/settings")


@router.get("", response_model=schemas.SettingsOut)
def get_settings(db: Session = Depends(get_db)) -> schemas.SettingsOut:
    return schemas.SettingsOut(values=settings_service.get_all_settings(db))


@router.put("", response_model=schemas.SettingsOut)
def put_settings(payload: schemas.SettingsUpdate, db: Session = Depends(get_db)) -> schemas.SettingsOut:
    try:
        updated = settings_service.update_settings(db, payload.values)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return schemas.SettingsOut(values=updated)
