"""Shared status computation used by the monitor loop and the REST API."""
from sqlalchemy.orm import Session

from app.models import HttpCheckResult, HttpEndpoint, PingResult, Target
from app.services.stats_service import summarize_ping_window

PING_WINDOW_ROWS = 30
PING_WINDOW_SECONDS = 900.0


def compute_all_target_statuses(db: Session) -> list[dict]:
    """Latest availability/latency stats for every target (windowed)."""
    statuses: list[dict] = []
    cutoff = 0.0
    targets = db.query(Target).order_by(Target.id).all()
    for target in targets:
        rows = (
            db.query(PingResult.ts, PingResult.success, PingResult.latency_ms, PingResult.error)
            .filter(
                PingResult.target_id == target.id,
            )
            .order_by(PingResult.ts.desc())
            .limit(PING_WINDOW_ROWS)
            .all()
        )
        rows = [row for row in reversed(rows)]
        summary = summarize_ping_window(rows)
        statuses.append(
            {
                "id": target.id,
                "name": target.name,
                "address": target.address,
                "enabled": target.enabled,
                "created_at": target.created_at,
                "online": summary.online,
                "current_latency_ms": summary.current_latency_ms,
                "latency_min_ms": summary.latency_min_ms,
                "latency_max_ms": summary.latency_max_ms,
                "latency_avg_ms": summary.latency_avg_ms,
                "jitter_ms": summary.jitter_ms,
                "packet_loss_pct": summary.packet_loss_pct,
                "latency_p95_ms": summary.latency_p95_ms,
                "session_availability_pct": summary.session_availability_pct,
                "samples_in_window": summary.samples_in_window,
                "consecutive_failures": summary.consecutive_failures,
                "last_check_ts": summary.last_check_ts,
                "last_error": summary.last_error,
            }
        )
    return statuses


def compute_endpoint_statuses(db: Session) -> list[dict]:
    """Latest online state for every configured HTTP endpoint."""
    statuses: list[dict] = []
    for endpoint in db.query(HttpEndpoint).order_by(HttpEndpoint.id).all():
        latest = (
            db.query(HttpCheckResult)
            .filter(HttpCheckResult.endpoint_id == endpoint.id)
            .order_by(HttpCheckResult.ts.desc())
            .first()
        )
        statuses.append(
            {
                "id": endpoint.id,
                "name": endpoint.name,
                "url": endpoint.url,
                "enabled": endpoint.enabled,
                "created_at": endpoint.created_at,
                "online": latest.online if latest is not None else None,
                "last_status_code": latest.status_code if latest is not None else None,
                "last_response_ms": latest.duration_ms if latest is not None else None,
                "last_check_ts": latest.ts if latest is not None else None,
                "last_error": latest.error if (latest is not None and not latest.online) else None,
            }
        )
    return statuses
