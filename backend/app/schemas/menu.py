"""Menu item response schemas."""

from __future__ import annotations

from pydantic import BaseModel


class MenuItemRead(BaseModel):
    """Serialized menu item with parsed aliases and allowed modifiers."""

    id: int
    slug: str
    name: str
    outlet: str = "canteen"
    category: str
    price_inr: int
    prep_minutes: int
    complexity_weight: int
    aliases: list[str]
    allowed_modifiers: list[str]
    is_available: bool
