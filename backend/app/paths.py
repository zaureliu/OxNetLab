"""Filesystem locations for source, frozen (PyInstaller) and user-writable data."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """True when running from a PyInstaller (or similar) bundle."""
    return bool(getattr(sys, "frozen", False)) or hasattr(sys, "_MEIPASS")


def resource_root() -> Path:
    """Directory that contains bundled read-only assets."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent.parent.parent


def backend_dir() -> Path:
    if is_frozen():
        return resource_root()
    return Path(__file__).resolve().parent.parent


def project_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def user_data_dir() -> Path:
    """Per-user writable directory (no admin rights required).

    Does not create the folder; callers that need to write should mkdir.
    """
    override = os.getenv("OXNET_USER_DATA", "").strip()
    if override:
        return Path(override)
    root = os.getenv("LOCALAPPDATA") or os.getenv("APPDATA")
    if root:
        return Path(root) / "OxNetLab"
    return Path.home() / "AppData" / "Local" / "OxNetLab"


def ensure_user_data_dir() -> Path:
    path = user_data_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


def default_db_path() -> Path:
    explicit = os.getenv("OXNET_DB_PATH", "").strip()
    if explicit:
        return Path(explicit)
    if is_frozen():
        return user_data_dir() / "oxnetlab.db"
    return backend_dir() / "data" / "oxnetlab.db"


def static_dir() -> Path:
    explicit = os.getenv("OXNET_STATIC_DIR", "").strip()
    if explicit:
        return Path(explicit)
    return resource_root() / "frontend" / "dist"


def log_file_path() -> Path | None:
    explicit = os.getenv("OXNET_LOG_FILE", "").strip()
    if explicit:
        return Path(explicit)
    if is_frozen():
        return user_data_dir() / "logs" / "oxnetlab.log"
    return None


def monitor_mode_enabled() -> bool:
    """Read-only Monitor Mode. Frozen builds default ON; source/dev defaults OFF.

    Override with OXNET_MONITOR_MODE=1/0 (true/false/yes/no/on/off).
    """
    raw = os.getenv("OXNET_MONITOR_MODE")
    if raw is None or raw.strip() == "":
        return is_frozen()
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def serve_frontend_enabled() -> bool:
    raw = os.getenv("OXNET_SERVE_FRONTEND", "").strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    return is_frozen()
