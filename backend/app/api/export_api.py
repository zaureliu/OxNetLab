"""CSV/JSON export endpoints over real stored data."""
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.export_service import build_export

router = APIRouter(prefix="/api/export")


@router.get("/{dataset}")
def export_dataset(
    dataset: str,
    format: str = Query(default="csv", pattern="^(csv|json)$"),
    minutes: int = Query(default=1440, ge=1, le=60 * 24 * 30),
    limit: int = Query(default=10000, ge=1, le=100000),
    db: Session = Depends(get_db),
) -> Response:
    try:
        payload = build_export(db, dataset, format, minutes, limit)
    except ValueError as exc:
        return Response(content=str(exc), status_code=400)
    disposition = f"attachment; filename*=UTF-8''{quote(payload.filename)}"
    return Response(content=payload.content, media_type=payload.media_type, headers={"Content-Disposition": disposition})
