"""SQLAlchemy database engine and session management (SQLite default, PostgreSQL ready)."""

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from src.core.config import get_settings


class Base(DeclarativeBase):
    pass


def create_db_engine(database_url: str | None = None):
    settings = get_settings()
    url = database_url or settings.database_url

    if url.startswith("sqlite:///"):
        db_path_str = url.replace("sqlite:///", "", 1)
        if db_path_str != ":memory:":
            Path(db_path_str).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(
            url,
            connect_args={"check_same_thread": False, "timeout": 30},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.close()

        return engine

    # PostgreSQL / other relational DBs
    return create_engine(url, pool_pre_ping=True, future=True)


_engine = create_db_engine()
SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_engine():
    return _engine


def init_db(engine=None) -> None:
    target_engine = engine or _engine
    Base.metadata.create_all(bind=target_engine)


def reset_db_engine(database_url: str) -> None:
    """Rebind global engine and sessionmaker (primarily for isolated tests)."""
    global _engine, SessionLocal
    _engine = create_db_engine(database_url)
    SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    init_db(_engine)


@contextmanager
def get_db_session() -> Iterator[Session]:
    """Provide a transactional database session scope."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
