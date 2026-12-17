"""HTTP monitor: endpoint CRUD, on-demand checks and stored history."""
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import schemas
from app.collectors.http_check_service import check_url
from app.database import get_db
from app.models import HttpCheckResult, HttpEndpoint
from app.services.target_status import compute_endpoint_statuses

router = APIRouter(prefix="/api/http-monitor")


@router.get("/endpoints", response_model=list[schemas.HttpEndpointStatusOut])
def list_endpoints(db: Session = Depends(get_db)) -> list[dict]:
    return compute_endpoint_statuses(db)


@router.post("/endpoints", response_model=schemas.HttpEndpointStatusOut, status_code=201)
def create_endpoint(payload: schemas.HttpEndpointCreate, db: Session = Depends(get_db)) -> dict:
    name_clash = db.query(HttpEndpoint).filter(HttpEndpoint.name == payload.name).first()
    if name_clash is not None:
        raise HTTPException(status_code=409, detail=f"An endpoint named {payload.name!r} already exists.")
    url_clash = db.query(HttpEndpoint).filter(HttpEndpoint.url == payload.url).first()
    if url_clash is not None:
        raise HTTPException(status_code=409, detail=f"URL {payload.url!r} is already monitored.")
    endpoint = HttpEndpoint(name=payload.name, url=payload.url)
    db.add(endpoint)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"An endpoint named {payload.name!r} already exists.")
    db.refresh(endpoint)
    statuses = compute_endpoint_statuses(db)
    return next(status for status in statuses if status["id"] == endpoint.id)


@router.patch("/endpoints/{endpoint_id}", response_model=schemas.HttpEndpointStatusOut)
def update_endpoint(endpoint_id: int, payload: schemas.HttpEndpointUpdate, db: Session = Depends(get_db)) -> dict:
    endpoint = db.get(HttpEndpoint, endpoint_id)
    if endpoint is None:
        raise HTTPException(status_code=404, detail="Endpoint not found.")
    if payload.name is not None and payload.name != endpoint.name:
        clash = (
            db.query(HttpEndpoint)
            .filter(HttpEndpoint.name == payload.name, HttpEndpoint.id != endpoint_id)
            .first()
        )
        if clash is not None:
            raise HTTPException(status_code=409, detail=f"An endpoint named {payload.name!r} already exists.")
        endpoint.name = payload.name
    if payload.url is not None and payload.url != endpoint.url:
        clash = (
            db.query(HttpEndpoint)
            .filter(HttpEndpoint.url == payload.url, HttpEndpoint.id != endpoint_id)
            .first()
        )
        if clash is not None:
            raise HTTPException(status_code=409, detail=f"URL {payload.url!r} is already monitored.")
        endpoint.url = payload.url
    if payload.enabled is not None:
        endpoint.enabled = payload.enabled
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An endpoint with that name already exists.")
    statuses = compute_endpoint_statuses(db)
    return next(status for status in statuses if status["id"] == endpoint.id)


@router.delete("/endpoints/{endpoint_id}", status_code=204)
def delete_endpoint(endpoint_id: int, db: Session = Depends(get_db)) -> None:
    endpoint = db.get(HttpEndpoint, endpoint_id)
    if endpoint is None:
        raise HTTPException(status_code=404, detail="Endpoint not found.")
    db.query(HttpCheckResult).filter(HttpCheckResult.endpoint_id == endpoint_id).delete(synchronize_session=False)
    db.delete(endpoint)
    db.commit()


@router.post("/endpoints/{endpoint_id}/check", response_model=schemas.HttpResultOut, status_code=201)
async def check_endpoint_now(endpoint_id: int, db: Session = Depends(get_db)) -> HttpCheckResult:
    endpoint = db.get(HttpEndpoint, endpoint_id)
    if endpoint is None:
        raise HTTPException(status_code=404, detail="Endpoint not found.")
    result = await check_url(endpoint.url)
    row = HttpCheckResult(
        endpoint_id=endpoint.id,
        url=result["url"],
        status_code=result["status_code"],
        online=result["online"],
        duration_ms=result["duration_ms"],
        error=result["error"],
        ts=result["ts"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/results", response_model=list[schemas.HttpResultOut])
def list_results(
    endpoint_id: int | None = Query(default=None, ge=1),
    minutes: int = Query(default=1440, ge=1, le=60 * 24 * 30),
    limit: int = Query(default=300, ge=1, le=2000),
    db: Session = Depends(get_db),
) -> list[HttpCheckResult]:
    cutoff = time.time() - minutes * 60
    query = db.query(HttpCheckResult).filter(HttpCheckResult.ts >= cutoff)
    if endpoint_id is not None:
        query = query.filter(HttpCheckResult.endpoint_id == endpoint_id)
    return query.order_by(HttpCheckResult.ts.desc()).limit(limit).all()
