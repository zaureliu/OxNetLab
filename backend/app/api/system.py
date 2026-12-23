"""System metrics, network interfaces and historical metric series."""
import json
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import schemas
from app.collectors.system_collector import (
    get_system_collector,
    host_identity,
    live_process_count,
    select_active_interface,
)
from app.database import get_db
from app.models import MetricSample
from app.services.history_sampling import sampled_row_numbers

router = APIRouter()


@router.get("/api/system/current", response_model=schemas.SystemSnapshot)
def system_current() -> schemas.SystemSnapshot:
    """Fresh on-demand collection (not persisted)."""
    return schemas.SystemSnapshot(**get_system_collector().collect())


@router.get("/api/system/latest", response_model=schemas.SystemSnapshot)
def system_latest(db: Session = Depends(get_db)) -> schemas.SystemSnapshot:
    """Most recent persisted sample; 404 before the first collection cycle.

    ``process_count`` is not a persisted column, so it reports the live value
    instead of a misleading zero.
    """
    row = db.query(MetricSample).order_by(MetricSample.ts.desc()).first()
    if row is None:
        raise HTTPException(status_code=404, detail="No metric sample stored yet.")
    hostname, os_name = host_identity()
    try:
        _upload, _download, interfaces = get_system_collector().collect_network_view()
        network_status = "AVAILABLE"
    except Exception:  # noqa: BLE001
        interfaces = []
        network_status = "UNAVAILABLE"
    active = select_active_interface(interfaces)
    process_count = live_process_count()
    return schemas.SystemSnapshot(
        ts=row.ts,
        cpu_total=row.cpu_total,
        cpu_per_core=json.loads(row.cpu_per_core_json),
        ram_used_mb=row.ram_used_mb,
        ram_available_mb=row.ram_available_mb,
        ram_percent=row.ram_percent,
        disks=json.loads(row.disks_json),
        disk_total_gb=row.disk_total_gb,
        disk_free_gb=row.disk_free_gb,
        disk_percent=row.disk_percent,
        upload_bps=row.upload_bps,
        download_bps=row.download_bps,
        uptime_seconds=row.uptime_seconds,
        process_count=process_count,
        hostname=hostname,
        os_name=os_name,
        active_interface=active["name"] if active else None,
        active_ipv4=(active["ipv4"][0] if active and active.get("ipv4") else None),
        bytes_sent=int(active["bytes_sent"]) if active else 0,
        bytes_recv=int(active["bytes_recv"]) if active else 0,
        availability=schemas.AvailabilityMap(
            cpu="AVAILABLE",
            ram="AVAILABLE",
            disk="AVAILABLE",
            network=network_status,
            identity="AVAILABLE" if hostname else "UNAVAILABLE",
            process_count="AVAILABLE" if process_count > 0 else "UNAVAILABLE",
        ),
    )


@router.get("/api/network", response_model=schemas.NetworkInfo)
def network_info() -> schemas.NetworkInfo:
    upload_bps, download_bps, interfaces = get_system_collector().collect_network_view()
    active = select_active_interface(interfaces)
    return schemas.NetworkInfo(
        ts=time.time(),
        interfaces=interfaces,
        upload_bps=upload_bps,
        download_bps=download_bps,
        active_interface=active["name"] if active else None,
        active_ipv4=(active["ipv4"][0] if active and active.get("ipv4") else None),
    )


@router.get("/api/metrics/history", response_model=schemas.MetricsHistory)
def metrics_history(
    minutes: int = Query(default=30, ge=1, le=60 * 24 * 30),
    max_points: int = Query(default=300, ge=10, le=2000),
    db: Session = Depends(get_db),
) -> schemas.MetricsHistory:
    """Persisted CPU/RAM/throughput series, downsampled to ``max_points``."""
    cutoff = time.time() - minutes * 60
    total = db.query(MetricSample).filter(MetricSample.ts >= cutoff).count()
    numbered = (
        db.query(
            MetricSample.ts.label("ts"),
            MetricSample.cpu_total.label("cpu_total"),
            MetricSample.ram_percent.label("ram_percent"),
            MetricSample.upload_bps.label("upload_bps"),
            MetricSample.download_bps.label("download_bps"),
            func.row_number().over(order_by=MetricSample.ts.asc()).label("row_number"),
        )
        .filter(MetricSample.ts >= cutoff)
        .subquery()
    )
    rows = (
        db.query(
            numbered.c.ts,
            numbered.c.cpu_total,
            numbered.c.ram_percent,
            numbered.c.upload_bps,
            numbered.c.download_bps,
        )
        .filter(numbered.c.row_number.in_(sampled_row_numbers(total, max_points)))
        .order_by(numbered.c.ts.asc())
        .all()
    )
    points = [
        schemas.MetricPoint(
            ts=row.ts,
            cpu_total=row.cpu_total,
            ram_percent=row.ram_percent,
            upload_bps=row.upload_bps,
            download_bps=row.download_bps,
        )
        for row in rows
    ]
    return schemas.MetricsHistory(points=points, count=len(points))
