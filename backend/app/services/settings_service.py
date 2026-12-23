"""Runtime settings stored in the database with typed defaults and validation."""
import json
import logging
import math

from sqlalchemy.orm import Session

from app.config import config as bootstrap
from app.models import Setting

logger = logging.getLogger(__name__)

def _validate_domain_list(raw_value: str) -> bool:
    domains = json.loads(raw_value)
    if not isinstance(domains, list) or len(domains) > 32:
        return False
    for domain in domains:
        if not isinstance(domain, str) or not 0 < len(domain) <= 253:
            return False
        if not all(ch.isalnum() or ch in ".-" for ch in domain):
            return False
    return True


def _float_between(low: float, high: float):
    def validate(raw: str) -> bool:
        value = float(raw)
        return math.isfinite(value) and low <= value <= high

    return validate


def _int_between(low: int, high: int):
    def validate(raw: str) -> bool:
        value = float(raw)
        return math.isfinite(value) and low <= int(value) <= high

    return validate


# key -> (default value, validator)
DEFAULTS: dict[str, tuple[str, object]] = {
    "collect_interval_seconds": (str(bootstrap.COLLECT_INTERVAL_SECONDS), _float_between(1.0, 3600.0)),
    "retention_hours": (str(bootstrap.RETENTION_HOURS), _float_between(1.0, 24.0 * 30)),
    "cpu_threshold_percent": ("90.0", _float_between(1.0, 100.0)),
    "ram_threshold_percent": ("90.0", _float_between(1.0, 100.0)),
    "disk_min_free_gb": ("2.0", _float_between(0.0, 100000.0)),
    "latency_threshold_ms": ("300.0", _float_between(5.0, 600000.0)),
    "packet_loss_threshold_pct": ("20.0", lambda v: 0.0 < float(v) <= 100.0),
    "dns_check_interval_seconds": (str(bootstrap.DNS_INTERVAL_SECONDS), _float_between(10.0, 86400.0)),
    "http_check_interval_seconds": (str(bootstrap.HTTP_CHECK_INTERVAL_SECONDS), _float_between(10.0, 86400.0)),
    "alert_cooldown_seconds": ("300.0", _float_between(5.0, 86400.0)),
    "alert_persistence_samples": ("3", _int_between(1, 12)),
    "ping_timeout_ms": (str(bootstrap.PING_TIMEOUT_MS), _float_between(200.0, 30000.0)),
    "dns_domains": (json.dumps(["google.com", "cloudflare.com", "microsoft.com"]), _validate_domain_list),
}


def seed_settings(db: Session) -> None:
    """Insert any missing default rows; existing user values are preserved."""
    existing = {row.key for row in db.query(Setting).all()}
    created = False
    for key, (default, _) in DEFAULTS.items():
        if key not in existing:
            db.add(Setting(key=key, value=default))
            created = True
    if created:
        db.commit()
        logger.info("Seeded %s default settings", len(DEFAULTS) - len(existing))


def get_all_settings(db: Session) -> dict[str, str]:
    rows = {row.key: row.value for row in db.query(Setting).all()}
    for key, (default, _) in DEFAULTS.items():
        rows.setdefault(key, default)
    return rows


def get_setting(db: Session, key: str) -> str:
    if key not in DEFAULTS:
        raise KeyError(key)
    row = db.get(Setting, key)
    return row.value if row is not None else DEFAULTS[key][0]


def get_float(db: Session, key: str) -> float:
    return float(get_setting(db, key))


def get_domains(db: Session) -> list[str]:
    raw = get_setting(db, "dns_domains")
    try:
        domains = json.loads(raw)
        return [d for d in domains if isinstance(d, str)]
    except json.JSONDecodeError:
        logger.error("Invalid dns_domains JSON stored: %s", raw)
        return []


def update_settings(db: Session, values: dict[str, str]) -> dict[str, str]:
    """Validate and persist a partial update; raises ValueError on bad input."""
    errors: list[str] = []
    normalized: dict[str, str] = {}
    for key, raw in values.items():
        if key not in DEFAULTS:
            errors.append(f"unknown setting: {key}")
            continue
        validator = DEFAULTS[key][1]
        candidate = str(raw).strip()
        try:
            if not validator(candidate):
                errors.append(f"invalid value for {key}: {candidate!r}")
                continue
        except (ValueError, TypeError, OverflowError, json.JSONDecodeError):
            errors.append(f"invalid value for {key}: {candidate!r}")
            continue
        normalized[key] = candidate

    if errors:
        raise ValueError("; ".join(errors))

    for key, value in normalized.items():
        row = db.get(Setting, key)
        if row is None:
            db.add(Setting(key=key, value=value))
        else:
            row.value = value
    db.commit()
    logger.info("Updated settings keys: %s", sorted(normalized))
    return get_all_settings(db)
