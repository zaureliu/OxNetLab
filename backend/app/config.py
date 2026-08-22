"""Application configuration loaded from environment variables (.env supported)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent

load_dotenv(BACKEND_DIR / ".env")


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise RuntimeError(f"Environment variable {name} must be numeric (got {raw!r}).") from exc


def _int_env(name: str, default: int) -> int:
    return int(_float_env(name, float(default)))


class Config:
    """Static bootstrap configuration. Runtime-tunable values live in the settings table."""

    APP_NAME: str = "OxNetLab"
    VERSION: str = "1.0.0"

    HOST: str = os.getenv("OXNET_HOST", "127.0.0.1")
    PORT: int = _int_env("OXNET_PORT", 8000)

    DB_PATH: Path = Path(os.getenv("OXNET_DB_PATH", str(BACKEND_DIR / "data" / "oxnetlab.db")))

    COLLECT_INTERVAL_SECONDS: float = _float_env("OXNET_COLLECT_INTERVAL_SECONDS", 5.0)
    PING_TIMEOUT_MS: int = _int_env("OXNET_PING_TIMEOUT_MS", 2000)
    DNS_INTERVAL_SECONDS: float = _float_env("OXNET_DNS_INTERVAL_SECONDS", 120.0)
    HTTP_CHECK_INTERVAL_SECONDS: float = _float_env("OXNET_HTTP_CHECK_INTERVAL_SECONDS", 60.0)
    RETENTION_HOURS: float = _float_env("OXNET_RETENTION_HOURS", 24.0)
    RETENTION_SWEEP_SECONDS: float = _float_env("OXNET_RETENTION_SWEEP_SECONDS", 600.0)

    LOG_LEVEL: str = os.getenv("OXNET_LOG_LEVEL", "INFO").upper()
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "OXNET_CORS_ORIGINS",
            "http://127.0.0.1:5173,http://localhost:5173",
        ).split(",")
        if origin.strip()
    ]


config = Config()
