"""FastAPI application factory for OxNetLab."""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import (
    alerts,
    dns,
    export_api,
    health,
    http_monitor,
    runtime,
    settings_api,
    system,
    targets,
    ws_api,
)
from app.config import BACKEND_DIR, config
from app.database import SessionLocal, init_db
from app.logging_config import configure_logging
from app.models import HttpEndpoint, Target
from app.monitor_mode import MonitorModeMiddleware
from app.paths import monitor_mode_enabled, serve_frontend_enabled, static_dir
from app.services.monitor_service import monitor_service
from app.services.settings_service import seed_settings

load_dotenv(BACKEND_DIR / ".env")
logger = logging.getLogger(__name__)

DISABLE_BACKGROUND = os.getenv("OXNET_DISABLE_BACKGROUND", "").strip().lower() in {"1", "true", "yes"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    init_db()

    db = SessionLocal()
    try:
        seed_settings(db)
        seed_default_targets(db)
        seed_default_http_endpoint(db)
    finally:
        db.close()

    logger.info("%s v%s starting on http://%s:%s", config.APP_NAME, config.VERSION, config.HOST, config.PORT)
    if monitor_mode_enabled():
        logger.info("Monitor Mode ON — mutation endpoints return 403")

    if DISABLE_BACKGROUND:
        logger.info("Background monitor disabled via OXNET_DISABLE_BACKGROUND (test mode)")
    else:
        await monitor_service.start()

    yield

    await monitor_service.stop()
    logger.info("%s shutdown complete", config.APP_NAME)


def detect_default_gateway() -> str | None:
    """Read the default IPv4 gateway from the Windows route table.

    Only numeric ASCII fields are parsed, so this works regardless of the
    console language. Returns None when detection fails.
    """
    import re
    import subprocess

    try:
        output = subprocess.run(
            ["route", "print", "-4", "0.0.0.0"],
            capture_output=True,
            text=True,
            encoding="oem",
            errors="replace",
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
        match = re.search(
            r"^\s*0\.0\.0\.0\s+0\.0\.0\.0\s+(\d{1,3}(?:\.\d{1,3}){3})",
            output,
            re.MULTILINE,
        )
        if match:
            return match.group(1)
    except Exception as exc:  # noqa: BLE001 - gateway detection must never break startup
        logger.warning("Gateway detection failed: %s", exc)
    return None


def seed_default_targets(db) -> None:
    """Seed localhost, detected gateway and public resolvers on first run."""
    desired = [
        ("Localhost", "127.0.0.1"),
        ("Cloudflare DNS", "1.1.1.1"),
        ("Google DNS", "8.8.8.8"),
    ]
    gateway = detect_default_gateway()
    if gateway and gateway != "127.0.0.1" and not gateway.startswith("127."):
        desired.insert(1, ("Gateway padrão", gateway))

    existing_addresses = {row.address for row in db.query(Target).all()}
    existing_names = {row.name for row in db.query(Target).all()}
    created = 0
    for name, address in desired:
        if address in existing_addresses or name in existing_names:
            continue
        db.add(Target(name=name, address=address, enabled=True))
        created += 1
    if created:
        db.commit()
        logger.info("Seeded %s default targets (gateway=%s)", created, gateway)


def seed_default_http_endpoint(db) -> None:
    """One safe public URL so the HTTP monitor has real data from the start."""
    if db.query(HttpEndpoint).count() == 0:
        db.add(HttpEndpoint(name="Cloudflare", url="https://www.cloudflare.com", enabled=True))
        db.commit()
        logger.info("Seeded default HTTP endpoint")


def _mount_frontend(app: FastAPI) -> None:
    dist = static_dir()
    index = dist / "index.html"
    if not index.is_file():
        logger.warning("Frontend bundle not found at %s — UI will not be served by this process", dist)
        return

    @app.get("/favicon.ico")
    def favicon():
        ico = dist / "favicon.ico"
        if ico.is_file():
            return FileResponse(ico)
        raise HTTPException(status_code=404, detail="No favicon")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        if full_path.startswith("api/") or full_path in {"ws", "docs", "redoc", "openapi.json"}:
            raise HTTPException(status_code=404, detail="Not found")
        if full_path.startswith("assets/"):
            candidate = dist / full_path
            if candidate.is_file() and _is_inside(dist, candidate):
                return FileResponse(candidate)
            raise HTTPException(status_code=404, detail="Not found")
        candidate = dist / full_path
        if full_path and candidate.is_file() and _is_inside(dist, candidate):
            return FileResponse(candidate)
        return FileResponse(index)

    logger.info("Serving frontend from %s", dist)


def _is_inside(root: Path, candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def create_app() -> FastAPI:
    monitor = monitor_mode_enabled()
    app = FastAPI(
        title=config.APP_NAME,
        version=config.VERSION,
        lifespan=lifespan,
        docs_url=None if monitor else "/docs",
        redoc_url=None if monitor else "/redoc",
        openapi_url=None if monitor else "/openapi.json",
    )

    if config.HOST in {"127.0.0.1", "localhost"}:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    app.add_middleware(MonitorModeMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "HEAD", "OPTIONS"] if monitor else ["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(runtime.router)
    app.include_router(system.router)
    app.include_router(targets.router)
    app.include_router(alerts.router)
    app.include_router(dns.router)
    app.include_router(http_monitor.router)
    app.include_router(settings_api.router)
    app.include_router(export_api.router)
    app.include_router(ws_api.router)

    if serve_frontend_enabled():
        _mount_frontend(app)

    return app


app = create_app()
