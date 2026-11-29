"""Tests for 5-minute complexity-weighted slot balancing and concurrency safety."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from sqlmodel import Session, select

from app.db.models import MenuItem, TimeSlot
from app.schemas.common import ApiError
from app.schemas.order import OrderCreate, OrderItemCreate
from app.services.slot_balancer import book_order_atomically, evaluate_slot_eligibility


def _slot_id(ref_time: datetime, hh: int, mm: int) -> str:
    return ref_time.replace(hour=hh, minute=mm, second=0, microsecond=0).strftime(
        "%Y-%m-%dT%H:%M"
    )


def test_prep_lead_time_blocks_immediate_slot_and_suggests_nearest(
    db_session: Session, ref_time: datetime
) -> None:
    """An 8-min prep item (Masala Dosa) requires >=10 min lead time from 12:55."""
    dosa = db_session.exec(select(MenuItem).where(MenuItem.slug == "masala-dosa")).one()
    too_soon_slot = _slot_id(ref_time, 13, 0)  # 13:00 is only 5 min away

    result = evaluate_slot_eligibility(
        session=db_session,
        slot_id=too_soon_slot,
        order_complexity=dosa.complexity_weight,
        max_prep_minutes=dosa.prep_minutes,
        reference_time=ref_time,
    )

    assert result.eligible is False
    assert result.reason == "INSUFFICIENT_PREP_TIME"
    assert len(result.nearest_slots) == 3
    assert all(s.is_eligible for s in result.nearest_slots)
    # 12:55 + 8 + 2 = 13:05 is the earliest valid slot
    assert result.nearest_slots[0].start_time.strftime("%H:%M") == "13:05"


def test_capacity_throttling_blocks_overload_and_suggests_alternatives(
    client, db_session: Session, ref_time: datetime
) -> None:
    """Filling a 25-pt slot throttles it and rejects the next over-cap order with 409."""
    chole = db_session.exec(select(MenuItem).where(MenuItem.slug == "chole-bhature")).one()
    target_slot = _slot_id(ref_time, 13, 25)  # Empty 25-pt slot

    # Book 5 Chole Bhature -> 5 * 5 = 25 points (fills slot completely)
    r1 = client.post(
        "/api/orders",
        json={
            "student_id": "STU-201",
            "student_name": "Riya K.",
            "slot_id": target_slot,
            "reference_time": ref_time.isoformat(),
            "items": [{"menu_item_id": chole.id, "quantity": 5, "modifiers": []}],
        },
    )
    assert r1.status_code == 201

    slot_after = db_session.get(TimeSlot, target_slot)
    assert slot_after is not None
    assert slot_after.used_capacity_points == 25
    assert slot_after.status == "THROTTLED"

    # Next order for the same slot must fail with 409 SLOT_FULL and nearest alternatives
    r2 = client.post(
        "/api/orders",
        json={
            "student_id": "STU-202",
            "student_name": "Vikram P.",
            "slot_id": target_slot,
            "reference_time": ref_time.isoformat(),
            "items": [{"menu_item_id": chole.id, "quantity": 1, "modifiers": []}],
        },
    )
    assert r2.status_code == 409
    err = r2.json()
    assert err["error_code"] == "SLOT_FULL"
    assert len(err["details"]["nearest_slots"]) == 3


def test_concurrent_booking_never_overbooks_slot(
    test_engine, db_session: Session, ref_time: datetime
) -> None:
    """Two concurrent bookings competing for remaining capacity must serialize cleanly."""
    chole = db_session.exec(select(MenuItem).where(MenuItem.slug == "chole-bhature")).one()
    assert chole.id is not None
    target_slot = _slot_id(ref_time, 13, 35)

    # First reserve 15 points (3 * 5) leaving exactly 10 points free
    book_order_atomically(
        db_session,
        OrderCreate(
            student_id="STU-300",
            student_name="Seed",
            slot_id=target_slot,
            reference_time=ref_time,
            items=[OrderItemCreate(menu_item_id=chole.id, quantity=3)],
        ),
    )

    def _try_book(idx: int) -> bool:
        with Session(test_engine) as thread_session:
            try:
                book_order_atomically(
                    thread_session,
                    OrderCreate(
                        student_id=f"STU-30{idx}",
                        student_name=f"User {idx}",
                        slot_id=target_slot,
                        reference_time=ref_time,
                        # Each asks for 10 points (2 * 5), only ONE can fit!
                        items=[OrderItemCreate(menu_item_id=chole.id, quantity=2)],
                    ),
                )
                return True
            except ApiError:
                return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(_try_book, [1, 2]))

    assert outcomes.count(True) == 1
    assert outcomes.count(False) == 1

    db_session.expire_all()
    final_slot = db_session.get(TimeSlot, target_slot)
    assert final_slot is not None
    assert final_slot.used_capacity_points == 25
