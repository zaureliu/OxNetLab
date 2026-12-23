"""Targets CRUD with validation and live status."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.models import PingResult, Target
from app.services.history_sampling import sampled_row_numbers
from app.services.target_status import compute_all_target_statuses

router = APIRouter(prefix="/api/targets")

_ADDRESS_FORBIDDEN = set(" \t\r\n;&|<>`$")


def _validate_address(address: str) -> str:
    address = address.strip()
    if not address:
        raise HTTPException(status_code=422, detail="Address must not be empty.")
    # Option-like addresses ("-n", "/w") would be parsed as ping.exe flags.
    if len(address) > 253 or address[0] in "-/" or any(ch in _ADDRESS_FORBIDDEN for ch in address):
        raise HTTPException(status_code=422, detail=f"Invalid target address: {address!r}")
    return address


@router.get("", response_model=list[schemas.TargetStatusOut])
def list_targets(db: Session = Depends(get_db)) -> list[dict]:
    return compute_all_target_statuses(db)


@router.post("", response_model=schemas.TargetStatusOut, status_code=201)
def create_target(payload: schemas.TargetCreate, db: Session = Depends(get_db)) -> dict:
    address = _validate_address(payload.address)
    name_clash = db.query(Target).filter(Target.name == payload.name).first()
    if name_clash is not None:
        raise HTTPException(status_code=409, detail=f"A target named {payload.name!r} already exists.")
    address_clash = db.query(Target).filter(Target.address == address).first()
    if address_clash is not None:
        raise HTTPException(status_code=409, detail=f"Address {address!r} is already monitored as {address_clash.name!r}.")
    target = Target(name=payload.name, address=address, enabled=payload.enabled)
    db.add(target)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"A target named {payload.name!r} already exists.")
    db.refresh(target)
    statuses = compute_all_target_statuses(db)
    return next(status for status in statuses if status["id"] == target.id)


@router.patch("/{target_id}", response_model=schemas.TargetStatusOut)
def update_target(target_id: int, payload: schemas.TargetUpdate, db: Session = Depends(get_db)) -> dict:
    target = db.get(Target, target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Target not found.")
    if payload.name is not None and payload.name != target.name:
        clash = db.query(Target).filter(Target.name == payload.name, Target.id != target_id).first()
        if clash is not None:
            raise HTTPException(status_code=409, detail=f"A target named {payload.name!r} already exists.")
        target.name = payload.name
    if payload.address is not None and payload.address != target.address:
        address = _validate_address(payload.address)
        clash = db.query(Target).filter(Target.address == address, Target.id != target_id).first()
        if clash is not None:
            raise HTTPException(status_code=409, detail=f"Address {address!r} is already monitored.")
        target.address = address
    if payload.enabled is not None:
        target.enabled = payload.enabled
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A target with that name already exists.")
    statuses = compute_all_target_statuses(db)
    return next(status for status in statuses if status["id"] == target.id)


@router.delete("/{target_id}", status_code=204)
def delete_target(target_id: int, db: Session = Depends(get_db)) -> None:
    target = db.get(Target, target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Target not found.")
    db.query(PingResult).filter(PingResult.target_id == target_id).delete(synchronize_session=False)
    db.delete(target)
    db.commit()


@router.get("/{target_id}/history", response_model=schemas.LatencyHistory)
def target_history(
    target_id: int,
    minutes: int = Query(default=60, ge=1, le=60 * 24 * 30),
    limit: int = Query(default=600, ge=10, le=5000),
    db: Session = Depends(get_db),
) -> schemas.LatencyHistory:
    import time

    target = db.get(Target, target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Target not found.")
    cutoff = time.time() - minutes * 60
    window = db.query(PingResult).filter(PingResult.target_id == target_id, PingResult.ts >= cutoff)
    total = window.count()
    numbered = (
        db.query(
            PingResult.ts.label("ts"),
            PingResult.latency_ms.label("latency_ms"),
            PingResult.success.label("success"),
            func.row_number().over(order_by=PingResult.ts.asc()).label("row_number"),
        )
        .filter(PingResult.target_id == target_id, PingResult.ts >= cutoff)
        .subquery()
    )
    rows = (
        db.query(numbered.c.ts, numbered.c.latency_ms, numbered.c.success)
        .filter(numbered.c.row_number.in_(sampled_row_numbers(total, limit)))
        .order_by(numbered.c.ts.asc())
        .all()
    )
    points = [schemas.LatencyPoint(ts=row.ts, latency_ms=row.latency_ms, success=row.success) for row in rows]
    return schemas.LatencyHistory(target_id=target_id, points=points, count=len(points))
