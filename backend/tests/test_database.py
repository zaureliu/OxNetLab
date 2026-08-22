"""Database bootstrap: schema creation and settings seeding."""
from sqlalchemy import inspect

from app.database import SessionLocal, engine, init_db
from app.services.settings_service import DEFAULTS, get_all_settings

EXPECTED_TABLES = {
    "settings",
    "metric_samples",
    "targets",
    "ping_results",
    "dns_check_results",
    "http_endpoints",
    "http_check_results",
    "alerts",
}


def test_init_db_creates_all_tables(client):
    init_db()
    inspector = inspect(engine)
    created = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(created)


def test_settings_seeded_with_defaults(client):
    db = SessionLocal()
    try:
        values = get_all_settings(db)
    finally:
        db.close()
    for key in DEFAULTS:
        assert key in values, f"missing default setting {key}"
        assert values[key] != ""
    float(values["collect_interval_seconds"])
    float(values["retention_hours"])


def test_database_probe_succeeds(client):
    from app.database import check_database

    assert check_database() is True
