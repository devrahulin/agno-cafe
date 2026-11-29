"""Pluggable Dual-Mode NLP Engine interfaces shared across live and research modes."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from app.db.models import MenuItem
from app.schemas.nlp import ParseOrderResponse


class OrderParserEngine(Protocol):
    """Contract for Code-Mixed Order Parsers (fast_local or transformer)."""

    engine_mode: str

    def parse(
        self,
        text: str,
        menu_items: list[MenuItem],
        reference_time: datetime | None = None,
    ) -> ParseOrderResponse:
        """Extract structured dishes, quantities, modifiers, and pickup slot."""
        ...
