"""NLP API contracts matching ARCHITECTURE.md Section 4."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ParseOrderRequest(BaseModel):
    """Code-mixed text or voice transcript sent for intent & slot extraction."""

    text: str = Field(min_length=1, max_length=500)
    outlet: str = "canteen"
    reference_time: datetime | None = None


class ParsedOrderItem(BaseModel):
    """Single extracted menu item with quantity, modifiers, and confidence."""

    menu_item_id: int
    dish_name: str
    quantity: int = Field(ge=1)
    modifiers: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    matched_span: str


class ParseOrderResponse(BaseModel):
    """Structured NLP order parse result."""

    intent: str
    items: list[ParsedOrderItem]
    requested_slot: str | None = None
    unparsed_tokens: list[str] = Field(default_factory=list)
    overall_confidence: float = Field(ge=0.0, le=1.0)
    needs_confirmation: bool
    latency_ms: float
    engine_mode: str
