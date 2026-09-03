"""Pytest fixtures: isolated temp database and TestClient with background disabled."""
import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_TEST_DIR = tempfile.mkdtemp(prefix="oxnetlab_tests_")
os.environ.setdefault("OXNET_DB_PATH", os.path.join(_TEST_DIR, "test.db"))
os.environ["OXNET_DISABLE_BACKGROUND"] = "1"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402


@pytest.fixture()
def client():
    """TestClient with lifespan executed (seeding runs, monitor loop disabled)."""
    init_db()
    with TestClient(fastapi_app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_database():
    """Ensure schema exists and wipe all tables after each test for isolation."""
    from app.services.monitor_service import monitor_service

    monitor_service.last_overview = None
    yield
    from app.database import SessionLocal, init_db

    init_db()
    db = SessionLocal()
    try:
        for model in (
            models.PingResult,
            models.Target,
            models.DnsCheckResult,
            models.HttpCheckResult,
            models.HttpEndpoint,
            models.Alert,
            models.MetricSample,
            models.Setting,
        ):
            db.query(model).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
