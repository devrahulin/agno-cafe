"""Order placement, lookup, and KDS status transition endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from app.db.database import get_session
from app.db.models import Order
from app.schemas.common import ApiError
from app.schemas.order import OrderCreate, OrderRead, OrderStatusUpdate
from app.services.kds_stream import kds_broadcaster
from app.services.serializers import serialize_order
from app.services.slot_balancer import book_order_atomically

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("", response_model=OrderRead, status_code=201)
async def create_order(
    payload: OrderCreate,
    session: Annotated[Session, Depends(get_session)],
) -> OrderRead:
    """Book an order atomically in a 5-min slot and broadcast live to KDS."""
    order, slot = book_order_atomically(session, payload)
    serialized = serialize_order(session, order, slot=slot)
    await kds_broadcaster.publish(
        "order_created",
        {"order_id": serialized.id, "order_code": serialized.order_code, "slot_id": serialized.slot_id},
    )
    return serialized


@router.get("", response_model=list[OrderRead])
def list_orders(
    session: Annotated[Session, Depends(get_session)],
    student_id: Annotated[str | None, Query()] = None,
) -> list[OrderRead]:
    """List recent orders, optionally filtered by mock student_id."""
    stmt = select(Order).order_by(Order.created_at.desc())  # type: ignore[attr-defined]
    if student_id:
        stmt = stmt.where(Order.student_id == student_id)
    orders = session.exec(stmt.limit(50)).all()
    return [serialize_order(session, o) for o in orders]


@router.get("/{order_id}", response_model=OrderRead)
def get_order(
    order_id: int,
    session: Annotated[Session, Depends(get_session)],
) -> OrderRead:
    """Fetch a single order by ID."""
    order = session.get(Order, order_id)
    if order is None:
        raise ApiError(
            status_code=404,
            error_code="ORDER_NOT_FOUND",
            message=f"Order {order_id} was not found.",
        )
    return serialize_order(session, order)


@router.patch("/{order_id}/status", response_model=OrderRead)
async def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    session: Annotated[Session, Depends(get_session)],
) -> OrderRead:
    """Advance kitchen order state (CONFIRMED -> PREPARING -> READY)."""
    order = session.get(Order, order_id)
    if order is None:
        raise ApiError(
            status_code=404,
            error_code="ORDER_NOT_FOUND",
            message=f"Order {order_id} was not found.",
        )
    if order.status in {"PICKED_UP", "HOLD_EXPIRED"}:
        raise ApiError(
            status_code=409,
            error_code="ORDER_FINALIZED",
            message=f"Order {order.order_code} is already {order.status} and cannot transition.",
        )
    order.status = payload.status
    session.add(order)
    session.commit()
    session.refresh(order)

    serialized = serialize_order(session, order)
    await kds_broadcaster.publish(
        "order_status_updated",
        {"order_id": serialized.id, "order_code": serialized.order_code, "status": serialized.status},
    )
    return serialized
