"""Menu catalog endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from app.db.database import get_session
from app.db.models import MenuItem
from app.schemas.menu import MenuItemRead
from app.services.serializers import serialize_menu_item

router = APIRouter(prefix="/api/menu", tags=["menu"])


@router.get("", response_model=list[MenuItemRead])
def list_menu(
    session: Annotated[Session, Depends(get_session)],
    outlet: Annotated[str | None, Query()] = None,
) -> list[MenuItemRead]:
    """Return curated menu items, optionally filtered by outlet ('canteen', 'cafe_1', 'cafe_2')."""
    stmt = select(MenuItem).order_by(MenuItem.id)
    if outlet:
        stmt = stmt.where(MenuItem.outlet == outlet)
    items = session.exec(stmt).all()
    return [serialize_menu_item(item) for item in items]
