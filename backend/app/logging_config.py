"""Central logging configuration for OxNetLab."""
import logging
from logging.handlers import RotatingFileHandler

from .config import config
from .paths import is_frozen, log_file_path

_MAX_BYTES = 2 * 1024 * 1024
_BACKUP_COUNT = 3


_configured = False


def configure_logging() -> None:
    """Install console (dev) and optional rotating file handlers.

    Frozen builds log to the per-user data directory so the install folder
    stays read-only. File logs are size-capped; nothing is shipped off-box.
    Idempotent: a second call is ignored so the desktop host and FastAPI
    lifespan do not steal each other's file handle on Windows.
    """
    global _configured
    if _configured:
        return
    _configured = True
    level = getattr(logging, config.LOG_LEVEL, logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level)

    if not is_frozen():
        stream = logging.StreamHandler()
        stream.setFormatter(formatter)
        root.addHandler(stream)

    log_path = log_file_path()
    if log_path is not None:
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                log_path,
                maxBytes=_MAX_BYTES,
                backupCount=_BACKUP_COUNT,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            root.addHandler(file_handler)
        except OSError:
            fallback = logging.StreamHandler()
            fallback.setFormatter(formatter)
            root.addHandler(fallback)
            logging.getLogger(__name__).warning("Could not open log file %s", log_path)

    if not root.handlers:
        stream = logging.StreamHandler()
        stream.setFormatter(formatter)
        root.addHandler(stream)

    for noisy in ("httpx", "httpcore", "urllib3", "asyncio", "uvicorn.access"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
