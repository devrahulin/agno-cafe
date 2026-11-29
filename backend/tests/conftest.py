"""Pytest fixtures providing isolated temporary SQLite databases and TestClient."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel

from app.config import get_settings
from app.db.database import build_engine, get_session
from app.db.seeder import seed_phase1_data
from app.main import create_app


@pytest.fixture
def ref_time() -> datetime:
    """Fixed 12:55 PM peak reference time matching demo clock."""
    return get_settings().default_reference_time(datetime(2026, 11, 29, 12, 55, 0))


@pytest.fixture
def test_engine(tmp_path: Path, ref_time: datetime):
    """Create an isolated file-backed SQLite engine seeded with Phase 1 data."""
    db_file = tmp_path / "test_agno.db"
    eng = build_engine(f"sqlite:///{db_file}")
    SQLModel.metadata.create_all(eng)
    with Session(eng) as session:
        seed_phase1_data(session, reference_time=ref_time)
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture
def db_session(test_engine) -> Generator[Session, None, None]:
    """Provide a scoped Session backed by the isolated test engine."""
    with Session(test_engine) as session:
        yield session


@pytest.fixture
def client(test_engine) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated temporary SQLite DB."""
    app = create_app()

    def _override_session() -> Generator[Session, None, None]:
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_session] = _override_session
    with TestClient(app) as tc:
        yield tc
