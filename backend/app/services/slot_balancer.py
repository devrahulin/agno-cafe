"""5-minute complexity-weighted slot load balancer and atomic order booking."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timedelta

from sqlalchemy import update
from sqlmodel import Session, select

from app.config import get_settings, normalize_canteen_dt
from app.db.models import MenuItem, Order, OrderItem, TimeSlot
from app.schemas.common import ApiError
from app.schemas.order import OrderCreate, OrderItemCreate
from app.schemas.slot import SlotCheckItemInput, SlotCheckResponse, TimeSlotRead
from app.services.qr_tokens import sign_qr_token
from app.services.serializers import format_slot_label, serialize_slot

_HHMM_RE = re.compile(r"^(?P<hh>[01]?\d|2[0-3]):(?P<mm>[0-5]\d)$")


def compute_cart_metrics(
    session: Session,
    items: list[OrderItemCreate] | list[SlotCheckItemInput],
) -> tuple[int, int, int, list[tuple[MenuItem, int, list[str]]]]:
    """Resolve menu items and compute total price, complexity weight, and max prep minutes."""
    menu_ids = [item.menu_item_id for item in items]
    rows = session.exec(select(MenuItem).where(MenuItem.id.in_(menu_ids))).all()  # type: ignore[union-attr]
    menu_map = {row.id: row for row in rows if row.id is not None}

    total_price = 0
    total_complexity = 0
    max_prep = 0
    resolved: list[tuple[MenuItem, int, list[str]]] = []

    for item in items:
        dish = menu_map.get(item.menu_item_id)
        if dish is None:
            raise ApiError(
                status_code=404,
                error_code="MENU_ITEM_NOT_FOUND",
                message=f"Menu item {item.menu_item_id} does not exist.",
            )
        if not dish.is_available:
            raise ApiError(
                status_code=409,
                error_code="MENU_ITEM_UNAVAILABLE",
                message=f"{dish.name} is currently marked unavailable.",
            )
        modifiers = getattr(item, "modifiers", [])
        total_price += dish.price_inr * item.quantity
        total_complexity += dish.complexity_weight * item.quantity
        max_prep = max(max_prep, dish.prep_minutes)
        resolved.append((dish, item.quantity, list(modifiers)))

    return total_price, total_complexity, max_prep, resolved


def find_nearest_eligible_slots(
    session: Session,
    target_start: datetime,
    order_complexity: int,
    max_prep_minutes: int,
    now: datetime,
    outlet: str = "canteen",
    limit: int = 3,
    exclude_slot_id: str | None = None,
) -> list[TimeSlotRead]:
    """Find the top-N nearest future slots passing both prep lead time and capacity checks."""
    settings = get_settings()
    earliest_allowed = now + timedelta(
        minutes=max_prep_minutes + settings.prep_buffer_minutes
    )
    all_slots = session.exec(
        select(TimeSlot)
        .where(TimeSlot.outlet == outlet)
        .order_by(TimeSlot.start_time)
    ).all()

    candidates: list[tuple[float, datetime, TimeSlotRead]] = []
    for slot in all_slots:
        if exclude_slot_id and slot.slot_id == exclude_slot_id:
            continue
        view = serialize_slot(
            slot,
            order_complexity=order_complexity,
            earliest_allowed=earliest_allowed,
            now=now,
        )
        if view.is_eligible:
            distance = abs((slot.start_time - target_start).total_seconds())
            candidates.append((distance, slot.start_time, view))

    candidates.sort(key=lambda pair: (pair[0], pair[1]))
    return [pair[2] for pair in candidates[:limit]]


def evaluate_slot_eligibility(
    session: Session,
    slot_id: str,
    order_complexity: int,
    max_prep_minutes: int,
    reference_time: datetime | None = None,
) -> SlotCheckResponse:
    """Assess whether a slot can accept an order and return nearest alternatives if not."""
    settings = get_settings()
    now = normalize_canteen_dt(reference_time) or settings.default_reference_time()
    required_lead = max_prep_minutes + settings.prep_buffer_minutes
    earliest_allowed = now + timedelta(minutes=required_lead)

    slot = session.get(TimeSlot, slot_id)
    inferred_outlet = slot_id.split("@", 1)[0] if "@" in slot_id else "canteen"
    if slot is None:
        nearest = find_nearest_eligible_slots(
            session,
            target_start=earliest_allowed,
            order_complexity=order_complexity,
            max_prep_minutes=max_prep_minutes,
            now=now,
            outlet=inferred_outlet,
        )
        return SlotCheckResponse(
            eligible=False,
            reason="SLOT_NOT_FOUND",
            message=f"Requested slot '{slot_id}' does not exist.",
            slot_id=slot_id,
            order_complexity=order_complexity,
            required_lead_minutes=required_lead,
            nearest_slots=nearest,
        )

    view = serialize_slot(
        slot,
        order_complexity=order_complexity,
        earliest_allowed=earliest_allowed,
        now=now,
    )
    if view.is_eligible:
        return SlotCheckResponse(
            eligible=True,
            reason=None,
            message=f"Slot {view.label} is open ({view.remaining_points} pts available).",
            slot_id=slot_id,
            window_label=view.label,
            available_points=view.remaining_points,
            order_complexity=order_complexity,
            required_lead_minutes=required_lead,
            nearest_slots=[],
        )

    reason = view.block_reason or "SLOT_UNAVAILABLE"
    reason_messages = {
        "SLOT_PAST": f"Slot {view.label} has already passed.",
        "INSUFFICIENT_PREP_TIME": (
            f"Needs {required_lead} min prep + buffer; {view.label} starts too soon."
        ),
        "SLOT_CLOSED": f"Slot {view.label} is closed.",
        "SLOT_FULL": (
            f"Slot {view.label} is at kitchen capacity "
            f"({slot.used_capacity_points}/{slot.max_capacity_points} pts used; "
            f"order needs {order_complexity} pts)."
        ),
    }
    nearest = find_nearest_eligible_slots(
        session,
        target_start=slot.start_time,
        order_complexity=order_complexity,
        max_prep_minutes=max_prep_minutes,
        now=now,
        outlet=slot.outlet,
        exclude_slot_id=slot.slot_id,
    )
    return SlotCheckResponse(
        eligible=False,
        reason=reason,
        message=reason_messages.get(reason, "Slot is unavailable."),
        slot_id=slot_id,
        window_label=view.label,
        available_points=view.remaining_points,
        order_complexity=order_complexity,
        required_lead_minutes=required_lead,
        nearest_slots=nearest,
    )


def _parse_hhmm(hhmm: str, base: datetime) -> datetime | None:
    m = _HHMM_RE.match(hhmm.strip())
    if not m:
        return None
    return base.replace(
        hour=int(m.group("hh")),
        minute=int(m.group("mm")),
        second=0,
        microsecond=0,
    )


def evaluate_custom_window_eligibility(
    session: Session,
    outlet: str,
    pickup_from: str,
    pickup_to: str,
    order_complexity: int,
    max_prep_minutes: int,
    reference_time: datetime | None = None,
) -> tuple[SlotCheckResponse, datetime | None, datetime | None]:
    """Validate a custom From-To pickup window and map to an eligible kitchen slot."""
    settings = get_settings()
    now = normalize_canteen_dt(reference_time) or settings.default_reference_time()
    required_lead = max_prep_minutes + settings.prep_buffer_minutes
    earliest_allowed = now + timedelta(minutes=required_lead)

    start_dt = _parse_hhmm(pickup_from, now)
    end_dt = _parse_hhmm(pickup_to, now)
    if start_dt is None or end_dt is None:
        nearest = find_nearest_eligible_slots(
            session, earliest_allowed, order_complexity, max_prep_minutes, now, outlet=outlet
        )
        return (
            SlotCheckResponse(
                eligible=False,
                reason="INVALID_TIME_RANGE",
                message="Enter valid From and To times in HH:MM format.",
                slot_id="",
                order_complexity=order_complexity,
                required_lead_minutes=required_lead,
                nearest_slots=nearest,
            ),
            None,
            None,
        )

    duration_min = int((end_dt - start_dt).total_seconds() // 60)
    if duration_min < 5 or duration_min > 120:
        nearest = find_nearest_eligible_slots(
            session, max(start_dt, earliest_allowed), order_complexity, max_prep_minutes, now, outlet=outlet
        )
        return (
            SlotCheckResponse(
                eligible=False,
                reason="INVALID_TIME_RANGE",
                message="Pickup window must be between 5 minutes and 2 hours (To after From).",
                slot_id="",
                order_complexity=order_complexity,
                required_lead_minutes=required_lead,
                nearest_slots=nearest,
            ),
            None,
            None,
        )

    open_dt = now.replace(
        hour=settings.canteen_open_hour, minute=settings.canteen_open_minute, second=0, microsecond=0
    )
    close_dt = now.replace(
        hour=settings.canteen_close_hour, minute=settings.canteen_close_minute, second=0, microsecond=0
    )
    if start_dt < open_dt or end_dt > close_dt:
        nearest = find_nearest_eligible_slots(
            session, earliest_allowed, order_complexity, max_prep_minutes, now, outlet=outlet
        )
        return (
            SlotCheckResponse(
                eligible=False,
                reason="OUTSIDE_CANTEEN_HOURS",
                message="Canteen pickup hours are 8:30 AM to 6:30 PM.",
                slot_id="",
                order_complexity=order_complexity,
                required_lead_minutes=required_lead,
                nearest_slots=nearest,
            ),
            None,
            None,
        )

    # Align start down to 5-min kitchen bucket boundary overlapping [start_dt, end_dt)
    aligned_start = start_dt.replace(minute=(start_dt.minute // 5) * 5)
    overlapping_slots = session.exec(
        select(TimeSlot)
        .where(TimeSlot.outlet == outlet)
        .where(TimeSlot.start_time >= aligned_start)
        .where(TimeSlot.start_time < end_dt)
        .order_by(TimeSlot.start_time)
    ).all()

    eligible_views: list[TimeSlotRead] = []
    block_reasons: list[str] = []
    for slot in overlapping_slots:
        view = serialize_slot(
            slot,
            order_complexity=order_complexity,
            earliest_allowed=earliest_allowed,
            now=now,
        )
        if view.is_eligible:
            eligible_views.append(view)
        elif view.block_reason:
            block_reasons.append(view.block_reason)

    window_label = format_slot_label(start_dt, end_dt)
    if eligible_views:
        # Prefer earliest open 5-min window inside the custom range
        chosen = eligible_views[0]
        return (
            SlotCheckResponse(
                eligible=True,
                reason=None,
                message=f"Window {window_label} available ({chosen.remaining_points} pts free).",
                slot_id=chosen.slot_id,
                window_label=window_label,
                available_points=chosen.remaining_points,
                order_complexity=order_complexity,
                required_lead_minutes=required_lead,
                nearest_slots=[],
            ),
            start_dt,
            end_dt,
        )

    reason = "SLOT_FULL"
    if block_reasons and all(r in ("SLOT_PAST", "INSUFFICIENT_PREP_TIME") for r in block_reasons):
        reason = "INSUFFICIENT_PREP_TIME" if "INSUFFICIENT_PREP_TIME" in block_reasons else "SLOT_PAST"

    nearest = find_nearest_eligible_slots(
        session,
        target_start=max(start_dt, earliest_allowed),
        order_complexity=order_complexity,
        max_prep_minutes=max_prep_minutes,
        now=now,
        outlet=outlet,
    )
    msg_map = {
        "SLOT_PAST": f"Window {window_label} has already passed.",
        "INSUFFICIENT_PREP_TIME": (
            f"Needs {required_lead} min prep + buffer — earliest pickup starts at "
            f"{earliest_allowed.strftime('%-I:%M %p')}."
        ),
        "SLOT_FULL": f"All kitchen capacity in {window_label} is full.",
    }
    return (
        SlotCheckResponse(
            eligible=False,
            reason=reason,
            message=msg_map.get(reason, "Selected pickup window is unavailable."),
            slot_id="",
            window_label=window_label,
            available_points=0,
            order_complexity=order_complexity,
            required_lead_minutes=required_lead,
            nearest_slots=nearest,
        ),
        start_dt,
        end_dt,
    )


def _generate_order_code() -> str:
    """Generate a short collision-resistant human-readable pickup code."""
    token = uuid.uuid4().hex[:5].upper()
    return f"AF-{token}"


def book_order_atomically(
    session: Session,
    payload: OrderCreate,
) -> tuple[Order, TimeSlot]:
    """Validate slot/window rules, reserve capacity atomically, and create Order + signed QR."""
    settings = get_settings()
    now = normalize_canteen_dt(payload.reference_time) or settings.default_reference_time()

    total_price, total_complexity, max_prep, resolved = compute_cart_metrics(
        session, payload.items
    )
    for dish, _, _ in resolved:
        if dish.outlet != payload.outlet:
            raise ApiError(
                status_code=400,
                error_code="OUTLET_MISMATCH",
                message=f"{dish.name} does not belong to outlet '{payload.outlet}'.",
            )

    custom_start: datetime | None = None
    custom_end: datetime | None = None

    if payload.pickup_from and payload.pickup_to:
        check, custom_start, custom_end = evaluate_custom_window_eligibility(
            session=session,
            outlet=payload.outlet,
            pickup_from=payload.pickup_from,
            pickup_to=payload.pickup_to,
            order_complexity=total_complexity,
            max_prep_minutes=max_prep,
            reference_time=now,
        )
        target_slot_id = check.slot_id
    elif payload.slot_id:
        check = evaluate_slot_eligibility(
            session,
            slot_id=payload.slot_id,
            order_complexity=total_complexity,
            max_prep_minutes=max_prep,
            reference_time=now,
        )
        target_slot_id = payload.slot_id
    else:
        raise ApiError(
            status_code=422,
            error_code="MISSING_PICKUP_WINDOW",
            message="Provide either slot_id or custom pickup_from and pickup_to times.",
        )

    if not check.eligible or not target_slot_id:
        raise ApiError(
            status_code=409,
            error_code=check.reason or "SLOT_UNAVAILABLE",
            message=check.message,
            details={
                "slot_id": target_slot_id,
                "order_complexity": total_complexity,
                "required_lead_minutes": check.required_lead_minutes,
                "nearest_slots": [s.model_dump(mode="json") for s in check.nearest_slots],
            },
        )

    # Atomic SQL UPDATE prevents double-booking under concurrent requests.
    stmt = (
        update(TimeSlot)
        .where(TimeSlot.slot_id == target_slot_id)
        .where(TimeSlot.status != "CLOSED")
        .where(TimeSlot.used_capacity_points + total_complexity <= TimeSlot.max_capacity_points)
        .values(used_capacity_points=TimeSlot.used_capacity_points + total_complexity)
    )
    result = session.exec(stmt)  # type: ignore[call-overload]
    if result.rowcount == 0:
        session.rollback()
        refreshed_check = evaluate_slot_eligibility(
            session,
            slot_id=target_slot_id,
            order_complexity=total_complexity,
            max_prep_minutes=max_prep,
            reference_time=now,
        )
        raise ApiError(
            status_code=409,
            error_code=refreshed_check.reason or "SLOT_FULL",
            message=refreshed_check.message,
            details={
                "slot_id": target_slot_id,
                "nearest_slots": [
                    s.model_dump(mode="json") for s in refreshed_check.nearest_slots
                ],
            },
        )

    slot = session.get(TimeSlot, target_slot_id)
    assert slot is not None
    session.refresh(slot)
    if slot.used_capacity_points >= slot.max_capacity_points:
        slot.status = "THROTTLED"
        session.add(slot)

    order = Order(
        order_code=_generate_order_code(),
        student_id=payload.student_id,
        student_name=payload.student_name,
        raw_input_text=payload.raw_input_text,
        outlet=slot.outlet,
        slot_id=slot.slot_id,
        custom_start_time=custom_start,
        custom_end_time=custom_end,
        total_price_inr=total_price,
        total_complexity=total_complexity,
        status="CONFIRMED",
        created_at=now,
    )
    session.add(order)
    session.flush()
    assert order.id is not None

    for dish, qty, modifiers in resolved:
        assert dish.id is not None
        session.add(
            OrderItem(
                order_id=order.id,
                menu_item_id=dish.id,
                quantity=qty,
                modifiers_json=json.dumps(modifiers),
                unit_price_inr=dish.price_inr,
                complexity_subtotal=dish.complexity_weight * qty,
            )
        )

    effective_end = custom_end or slot.end_time
    payload_b64, sig_hex, _ = sign_qr_token(
        order_id=order.id,
        order_code=order.order_code,
        slot_id=slot.slot_id,
        slot_end=effective_end,
        secret=settings.qr_secret,
        grace_minutes=settings.qr_grace_minutes,
    )
    order.qr_payload = payload_b64
    order.qr_signature = sig_hex
    session.add(order)
    session.commit()
    session.refresh(order)
    session.refresh(slot)
    return order, slot
