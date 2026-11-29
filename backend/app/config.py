"""Application configuration loaded from environment variables."""

from __future__ import annotations

import logging
from datetime import datetime
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("agno.config")

DEV_DEFAULT_QR_SECRET = "agno-dev-qr-secret-change-in-prod"


class AgnoSettings(BaseSettings):
    """Runtime settings for Agno Food backend."""

    model_config = SettingsConfigDict(env_prefix="AGNO_", env_file=".env", extra="ignore")

    app_name: str = "Agno Food API"
    nlp_mode: str = "fast_local"
    qr_secret: str = DEV_DEFAULT_QR_SECRET
    db_url: str = "sqlite:///./agno_food.db"
    seed: int = 42

    slot_capacity_points: int = 25
    slot_duration_minutes: int = 5
    prep_buffer_minutes: int = 2
    qr_grace_minutes: int = 10

    canteen_open_hour: int = 8
    canteen_open_minute: int = 30
    canteen_close_hour: int = 18
    canteen_close_minute: int = 30

    # Fixed default demo reference clock so 12:55 PM peak slots stay active at any hour.
    demo_clock_hhmm: str = "12:55"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    def validate_security_logging(self) -> None:
        """Log a visible warning when running with the dev fallback QR secret."""
        if self.qr_secret == DEV_DEFAULT_QR_SECRET:
            logger.warning(
                "Using development default AGNO_QR_SECRET. Override via environment variable before production use."
            )

    def default_reference_time(self, now: datetime | None = None) -> datetime:
        """Return today's canteen reference datetime anchored to demo_clock_hhmm."""
        base = normalize_canteen_dt(now) or datetime.now().replace(tzinfo=None)
        hour_str, min_str = self.demo_clock_hhmm.split(":")
        return base.replace(hour=int(hour_str), minute=int(min_str), second=0, microsecond=0)


def normalize_canteen_dt(dt: datetime | None) -> datetime | None:
    """Convert any aware datetime to local naive canteen time for SQLite consistency."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone().replace(tzinfo=None)
    return dt


@lru_cache
def get_settings() -> AgnoSettings:
    """Return cached application settings instance."""
    return AgnoSettings()
