"""5-minute time-slot listing and eligibility check endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from app.config import get_settings, normalize_canteen_dt
from app.db.database import get_session
from app.db.models import TimeSlot
from app.schemas.common import ApiError
from app.schemas.slot import SlotCheckRequest, SlotCheckResponse, TimeSlotRead
from app.services.serializers import serialize_slot
from app.services.slot_balancer import (
    compute_cart_metrics,
    evaluate_custom_window_eligibility,
    evaluate_slot_eligibility,
)

router = APIRouter(prefix="/api/slots", tags=["slots"])


@router.get("", response_model=list[TimeSlotRead])
def list_slots(
    session: Annotated[Session, Depends(get_session)],
    outlet: Annotated[str, Query()] = "canteen",
    order_complexity: Annotated[int, Query(ge=0)] = 0,
    max_prep_minutes: Annotated[int, Query(ge=0)] = 0,
    reference_time: Annotated[datetime | None, Query()] = None,
) -> list[TimeSlotRead]:
    """Return active upcoming 5-minute pickup slots annotated with order eligibility."""
    settings = get_settings()
    now = normalize_canteen_dt(reference_time) or settings.default_reference_time()
    earliest_allowed = now + timedelta(
        minutes=max_prep_minutes + settings.prep_buffer_minutes
    )
    cutoff_start = now - timedelta(minutes=10)
    cutoff_end = now + timedelta(hours=3)

    slots = session.exec(
        select(TimeSlot)
        .where(TimeSlot.outlet == outlet)
        .where(TimeSlot.start_time >= cutoff_start)
        .where(TimeSlot.start_time <= cutoff_end)
        .order_by(TimeSlot.start_time)
    ).all()

    return [
        serialize_slot(
            slot,
            order_complexity=order_complexity,
            earliest_allowed=earliest_allowed,
            now=now,
        )
        for slot in slots
    ]


@router.post("/check", response_model=SlotCheckResponse)
def check_slot(
    payload: SlotCheckRequest,
    session: Annotated[Session, Depends(get_session)],
) -> SlotCheckResponse:
    """Evaluate a target slot or custom From-To range against cart complexity & lead time."""
    _, total_complexity, max_prep, _ = compute_cart_metrics(session, payload.items)
    if payload.pickup_from and payload.pickup_to:
        check, _, _ = evaluate_custom_window_eligibility(
            session=session,
            outlet=payload.outlet,
            pickup_from=payload.pickup_from,
            pickup_to=payload.pickup_to,
            order_complexity=total_complexity,
            max_prep_minutes=max_prep,
            reference_time=payload.reference_time,
        )
        return check
    if payload.slot_id:
        return evaluate_slot_eligibility(
            session=session,
            slot_id=payload.slot_id,
            order_complexity=total_complexity,
            max_prep_minutes=max_prep,
            reference_time=payload.reference_time,
        )
    raise ApiError(
        status_code=422,
        error_code="MISSING_PICKUP_WINDOW",
        message="Provide either slot_id or pickup_from and pickup_to.",
    )
