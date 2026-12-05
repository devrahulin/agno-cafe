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


def _ensure_sqlite_outlet_columns(eng: Engine) -> None:
    """Safely add new prototype columns when upgrading an existing SQLite DB."""
    if not str(eng.url).startswith("sqlite"):
        return
    with eng.begin() as conn:
        for table_name in ("menu_items", "time_slots", "orders"):
            cols = {
                row[1]
                for row in conn.exec_driver_sql(f"PRAGMA table_info({table_name})").fetchall()
            }
            if cols and "outlet" not in cols:
                conn.exec_driver_sql(
                    f"ALTER TABLE {table_name} ADD COLUMN outlet VARCHAR NOT NULL DEFAULT 'canteen'"
                )
                conn.exec_driver_sql(
                    f"CREATE INDEX IF NOT EXISTS ix_{table_name}_outlet ON {table_name} (outlet)"
                )
            if table_name == "orders" and cols:
                if "custom_start_time" not in cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE orders ADD COLUMN custom_start_time DATETIME"
                    )
                if "custom_end_time" not in cols:
                    conn.exec_driver_sql(
                        "ALTER TABLE orders ADD COLUMN custom_end_time DATETIME"
                    )


def init_db(target_engine: Engine | None = None) -> None:
    """Create all SQLModel database tables and apply safe prototype migrations."""
    # Ensure all models are imported before metadata creation.
    from app.db import models  # noqa: F401

    eng = target_engine or engine
    SQLModel.metadata.create_all(eng)
    _ensure_sqlite_outlet_columns(eng)


def get_session() -> Generator[Session, None, None]:
    """Yield a scoped SQLModel database session."""
    with Session(engine) as session:
        yield session
