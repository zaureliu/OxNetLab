"""SQLAlchemy engine/session wiring and schema bootstrap for SQLite."""
import logging
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import config

logger = logging.getLogger(__name__)

engine = create_engine(
    f"sqlite:///{config.DB_PATH}",
    connect_args={"check_same_thread": False},
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Declarative base class shared by every ORM model."""


def init_db() -> None:
    """Create parent folders and all tables when missing. Never blocks first startup."""
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    from app import models  # noqa: F401  (import registers table metadata)

    Base.metadata.create_all(bind=engine)
    logger.info("Database ready at %s", config.DB_PATH)


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a scoped session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database() -> bool:
    """Return True when the engine can execute a trivial query."""
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        return True
    except Exception:  # pragma: no cover - depends on broken DB state
        logger.exception("Database health probe failed")
        return False
