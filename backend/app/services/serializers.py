"""Shared serialization helpers mapping SQLModel entities to API schemas."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.config import get_settings
from app.db.menu_catalog import OUTLET_LABELS, OUTLET_PICKUP_LOCATIONS
from app.db.models import MenuItem, Order, OrderItem, TimeSlot
from app.schemas.menu import MenuItemRead
from app.schemas.order import OrderItemRead, OrderRead
from app.schemas.slot import TimeSlotRead


def format_slot_label(start_time: datetime, end_time: datetime) -> str:
    """Format a 5-minute pickup window label (e.g., '1:15 – 1:20 PM')."""
    start_str = start_time.strftime("%-I:%M")
    end_str = end_time.strftime("%-I:%M %p")
    return f"{start_str} – {end_str}"


def serialize_menu_item(item: MenuItem) -> MenuItemRead:
    """Convert a MenuItem row into a MenuItemRead response."""
    assert item.id is not None
    return MenuItemRead(
        id=item.id,
        slug=item.slug,
        name=item.name,
        outlet=item.outlet,
        category=item.category,
        price_inr=item.price_inr,
        prep_minutes=item.prep_minutes,
        complexity_weight=item.complexity_weight,
        aliases=json.loads(item.aliases_json),
        allowed_modifiers=json.loads(item.allowed_modifiers_json),
        is_available=item.is_available,
    )


def serialize_slot(
    slot: TimeSlot,
    order_complexity: int = 0,
    earliest_allowed: datetime | None = None,
    now: datetime | None = None,
) -> TimeSlotRead:
    """Convert a TimeSlot row into a TimeSlotRead annotated with eligibility."""
    remaining = max(0, slot.max_capacity_points - slot.used_capacity_points)
    lead_ok = True
    eligible = True
    block_reason: str | None = None

    if now is not None and slot.end_time <= now:
        lead_ok = False
        eligible = False
        block_reason = "SLOT_PAST"
    elif earliest_allowed is not None and slot.start_time < earliest_allowed:
        lead_ok = False
        eligible = False
        block_reason = "INSUFFICIENT_PREP_TIME"
    elif slot.status == "CLOSED":
        eligible = False
        block_reason = "SLOT_CLOSED"
    elif slot.used_capacity_points + order_complexity > slot.max_capacity_points:
        eligible = False
        block_reason = "SLOT_FULL"

    return TimeSlotRead(
        slot_id=slot.slot_id,
        outlet=slot.outlet,
        start_time=slot.start_time,
        end_time=slot.end_time,
        label=format_slot_label(slot.start_time, slot.end_time),
        max_capacity_points=slot.max_capacity_points,
        used_capacity_points=slot.used_capacity_points,
        remaining_points=remaining,
        status=slot.status,
        is_lead_time_ok=lead_ok,
        is_eligible=eligible,
        block_reason=block_reason,
    )


def serialize_order(
    session: Session,
    order: Order,
    menu_map: dict[int, MenuItem] | None = None,
    slot: TimeSlot | None = None,
) -> OrderRead:
    """Convert an Order + its items into an OrderRead response."""
    assert order.id is not None
    settings = get_settings()

    if menu_map is None:
        menu_items = session.exec(select(MenuItem)).all()
        menu_map = {m.id: m for m in menu_items if m.id is not None}

    if slot is None:
        slot = session.get(TimeSlot, order.slot_id)

    order_items = session.exec(
        select(OrderItem).where(OrderItem.order_id == order.id)
    ).all()

    serialized_items: list[OrderItemRead] = []
    for oi in order_items:
        assert oi.id is not None
        dish = menu_map.get(oi.menu_item_id)
        serialized_items.append(
            OrderItemRead(
                id=oi.id,
                menu_item_id=oi.menu_item_id,
                dish_name=dish.name if dish else f"Dish #{oi.menu_item_id}",
                quantity=oi.quantity,
                modifiers=json.loads(oi.modifiers_json),
                unit_price_inr=oi.unit_price_inr,
                complexity_subtotal=oi.complexity_subtotal,
            )
        )

    if order.custom_start_time is not None and order.custom_end_time is not None:
        slot_end = order.custom_end_time
        slot_label = format_slot_label(order.custom_start_time, order.custom_end_time)
    else:
        slot_end = slot.end_time if slot else order.created_at
        slot_label = (
            format_slot_label(slot.start_time, slot.end_time) if slot else order.slot_id
        )
    grace_expires_at = slot_end + timedelta(minutes=settings.qr_grace_minutes)
    qr_token = f"{order.qr_payload}.{order.qr_signature}" if order.qr_payload else ""

    return OrderRead(
        id=order.id,
        order_code=order.order_code,
        student_id=order.student_id,
        student_name=order.student_name,
        raw_input_text=order.raw_input_text,
        outlet=order.outlet,
        outlet_label=OUTLET_LABELS.get(order.outlet, order.outlet),
        pickup_location=OUTLET_PICKUP_LOCATIONS.get(
            order.outlet, f"{order.outlet} Counter"
        ),
        slot_id=order.slot_id,
        slot_label=slot_label,
        slot_end_time=slot_end,
        grace_expires_at=grace_expires_at,
        total_price_inr=order.total_price_inr,
        total_complexity=order.total_complexity,
        status=order.status,
        qr_token=qr_token,
        created_at=order.created_at,
        picked_up_at=order.picked_up_at,
        items=serialized_items,
    )
