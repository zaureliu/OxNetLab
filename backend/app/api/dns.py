"""DNS checks: on-demand resolution, domain configuration and stored history."""
import json
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import schemas
from app.collectors.dns_service import measure_domain
from app.database import get_db
from app.models import DnsCheckResult
from app.services import settings_service

router = APIRouter(prefix="/api/dns")


@router.get("/results", response_model=list[schemas.DnsResultOut])
def list_results(
    minutes: int = Query(default=1440, ge=1, le=60 * 24 * 30),
    limit: int = Query(default=300, ge=1, le=2000),
    db: Session = Depends(get_db),
) -> list[DnsCheckResult]:
    cutoff = time.time() - minutes * 60
    return (
        db.query(DnsCheckResult)
        .filter(DnsCheckResult.ts >= cutoff)
        .order_by(DnsCheckResult.ts.desc())
        .limit(limit)
        .all()
    )


@router.post("/check", response_model=schemas.DnsResultOut, status_code=201)
async def run_check(payload: schemas.DnsRunRequest, db: Session = Depends(get_db)) -> DnsCheckResult:
    """Execute one real DNS resolution now and persist it."""
    result = await measure_domain(payload.domain)
    row = DnsCheckResult(
        domain=result["domain"],
        resolver=result["resolver"],
        success=result["success"],
        ips_json=json.dumps(result["ips"]),
        duration_ms=result["duration_ms"],
        error=result["error"],
        ts=result["ts"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/domains")
def get_domains(db: Session = Depends(get_db)) -> dict[str, list[str]]:
    return {"domains": settings_service.get_domains(db)}


@router.put("/domains")
def put_domains(payload: schemas.DnsDomainConfig, db: Session = Depends(get_db)) -> dict[str, list[str]]:
    try:
        settings_service.update_settings(db, {"dns_domains": json.dumps(payload.domains)})
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"domains": payload.domains}
