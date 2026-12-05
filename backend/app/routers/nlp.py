"""NLP endpoints behind Pluggable Dual-Mode interfaces."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.db.database import get_session
from app.db.models import MenuItem
from app.nlp.order_parser import get_order_parser
from app.schemas.nlp import ParseOrderRequest, ParseOrderResponse

router = APIRouter(prefix="/api/nlp", tags=["nlp"])


@router.post("/parse-order", response_model=ParseOrderResponse)
def parse_order(
    payload: ParseOrderRequest,
    session: Annotated[Session, Depends(get_session)],
) -> ParseOrderResponse:
    """Extract dishes, quantities, modifiers, and target slot from informal input."""
    menu_items = list(
        session.exec(select(MenuItem).where(MenuItem.outlet == payload.outlet)).all()
    )
    parser = get_order_parser()
    return parser.parse(
        text=payload.text,
        menu_items=menu_items,
        reference_time=payload.reference_time,
    )
