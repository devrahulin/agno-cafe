"""Menu catalog endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.db.database import get_session
from app.db.models import MenuItem
from app.schemas.menu import MenuItemRead
from app.services.serializers import serialize_menu_item

router = APIRouter(prefix="/api/menu", tags=["menu"])


@router.get("", response_model=list[MenuItemRead])
def list_menu(
    session: Annotated[Session, Depends(get_session)],
) -> list[MenuItemRead]:
    """Return all curated canteen menu items sorted by category and ID."""
    items = session.exec(select(MenuItem).order_by(MenuItem.id)).all()
    return [serialize_menu_item(item) for item in items]
