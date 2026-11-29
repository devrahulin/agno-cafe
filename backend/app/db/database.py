"""SQLite engine setup, pragmas, and session dependency."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings


def build_engine(db_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine configured cleanly for SQLite."""
    url = db_url or get_settings().db_url
    connect_args: dict[str, Any] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 10.0

    eng = create_engine(url, echo=False, connect_args=connect_args)

    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            if ":memory:" not in url:
                cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return eng


engine = build_engine()


def init_db(target_engine: Engine | None = None) -> None:
    """Create all SQLModel database tables."""
    # Ensure all models are imported before metadata creation.
    from app.db import models  # noqa: F401

    SQLModel.metadata.create_all(target_engine or engine)


def get_session() -> Generator[Session, None, None]:
    """Yield a scoped SQLModel database session."""
    with Session(engine) as session:
        yield session
