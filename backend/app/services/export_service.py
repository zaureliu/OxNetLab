"""CSV/JSON export built exclusively from real stored data."""
import csv
import io
import json
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import Alert, DnsCheckResult, HttpCheckResult, MetricSample, PingResult, Target

DATASETS = ("metrics", "ping", "alerts", "dns", "http")


@dataclass(frozen=True)
class ExportPayload:
    content: str
    media_type: str
    filename: str
    rows: int


def _iso(dt_value) -> str | None:
    return dt_value.isoformat() if dt_value is not None else None


def fetch_rows(db: Session, dataset: str, minutes: int, limit: int) -> tuple[list[str], list[dict]]:
    """Return ``(headers, records)`` for the requested dataset window."""
    import time

    cutoff = time.time() - minutes * 60

    if dataset == "metrics":
        headers = [
            "ts", "cpu_total", "ram_used_mb", "ram_available_mb", "ram_percent",
            "disk_total_gb", "disk_free_gb", "disk_percent", "upload_bps",
            "download_bps", "uptime_seconds",
        ]
        query = db.query(MetricSample).filter(MetricSample.ts >= cutoff).order_by(MetricSample.ts.desc()).limit(limit)
        records = [
            {
                "ts": row.ts,
                "cpu_total": row.cpu_total,
                "ram_used_mb": row.ram_used_mb,
                "ram_available_mb": row.ram_available_mb,
                "ram_percent": row.ram_percent,
                "disk_total_gb": row.disk_total_gb,
                "disk_free_gb": row.disk_free_gb,
                "disk_percent": row.disk_percent,
                "upload_bps": row.upload_bps,
                "download_bps": row.download_bps,
                "uptime_seconds": row.uptime_seconds,
            }
            for row in query.all()
        ]
    elif dataset == "ping":
        headers = ["ts", "target_name", "target_address", "success", "latency_ms", "error"]
        query = (
            db.query(PingResult, Target)
            .join(Target, PingResult.target_id == Target.id)
            .filter(PingResult.ts >= cutoff)
            .order_by(PingResult.ts.desc())
            .limit(limit)
        )
        records = [
            {
                "ts": result.ts,
                "target_name": target.name,
                "target_address": target.address,
                "success": result.success,
                "latency_ms": result.latency_ms,
                "error": result.error or "",
            }
            for result, target in query.all()
        ]
    elif dataset == "alerts":
        headers = [
            "id", "type", "severity", "title", "source", "observed_value",
            "threshold", "status", "acknowledged", "first_seen_at", "last_seen_at", "resolved_at",
        ]
        from datetime import datetime, timezone

        cutoff_dt = datetime.fromtimestamp(cutoff, tz=timezone.utc)
        query = db.query(Alert).filter(Alert.first_seen_at >= cutoff_dt).order_by(Alert.id.desc()).limit(limit)
        records = [
            {
                "id": row.id,
                "type": row.type,
                "severity": row.severity,
                "title": row.title,
                "source": row.source,
                "observed_value": row.observed_value,
                "threshold": row.threshold,
                "status": row.status,
                "acknowledged": row.acknowledged,
                "first_seen_at": _iso(row.first_seen_at),
                "last_seen_at": _iso(row.last_seen_at),
                "resolved_at": _iso(row.resolved_at),
            }
            for row in query.all()
        ]
    elif dataset == "dns":
        headers = ["ts", "domain", "resolver", "success", "ips", "duration_ms", "error"]
        query = db.query(DnsCheckResult).filter(DnsCheckResult.ts >= cutoff).order_by(DnsCheckResult.ts.desc()).limit(limit)
        records = [
            {
                "ts": row.ts,
                "domain": row.domain,
                "resolver": row.resolver,
                "success": row.success,
                "ips": ", ".join(json.loads(row.ips_json)),
                "duration_ms": row.duration_ms,
                "error": row.error or "",
            }
            for row in query.all()
        ]
    elif dataset == "http":
        headers = ["ts", "url", "status_code", "online", "duration_ms", "error"]
        query = db.query(HttpCheckResult).filter(HttpCheckResult.ts >= cutoff).order_by(HttpCheckResult.ts.desc()).limit(limit)
        records = [
            {
                "ts": row.ts,
                "url": row.url,
                "status_code": row.status_code,
                "online": row.online,
                "duration_ms": row.duration_ms,
                "error": row.error or "",
            }
            for row in query.all()
        ]
    else:  # pragma: no cover - router validates dataset before calling
        raise ValueError(f"unsupported dataset: {dataset}")

    return headers, records


def _csv_safe(value: object) -> object:
    """Neutralize CSV formula injection for spreadsheet applications.

    Cells whose first character could be interpreted as a formula by Excel /
    LibreOffice (``=``, ``+``, ``-``, ``@``, tab) are prefixed with a single
    quote. Numeric columns are never affected because they are rendered from
    floats/ints, and JSON exports are left untouched.
    """
    if isinstance(value, str) and value[:1] in {"=", "+", "-", "@", "\t"}:
        return f"'{value}"
    return value


def build_export(db: Session, dataset: str, output_format: str, minutes: int, limit: int) -> ExportPayload:
    """Render ``dataset`` as CSV or JSON using only persisted measurements."""
    if dataset not in DATASETS:
        raise ValueError(f"unsupported dataset: {dataset}")
    if output_format not in ("csv", "json"):
        raise ValueError(f"unsupported format: {output_format}")

    headers, records = fetch_rows(db, dataset, minutes, limit)

    if output_format == "json":
        content = json.dumps({"dataset": dataset, "count": len(records), "rows": records}, default=str, ensure_ascii=False, indent=2)
        media_type = "application/json"
    else:
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        for record in records:
            writer.writerow({header: _csv_safe(record.get(header, "")) for header in headers})
        content = buffer.getvalue()
        media_type = "text/csv; charset=utf-8"

    filename = f"oxnetlab_{dataset}_{minutes}min.{output_format}"
    return ExportPayload(content=content, media_type=media_type, filename=filename, rows=len(records))
