"""Idempotent Phase 1 database seeding for menu catalog, 5-min slots, and sample KDS orders."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.config import get_settings
from app.db.menu_catalog import CANTEEN_MENU_CATALOG
from app.db.models import MenuItem, Order, OrderItem, TimeSlot
from app.services.auth_service import ensure_demo_users_seeded
from app.services.qr_tokens import sign_qr_token


def _slot_id_for(dt: datetime) -> str:
    """Format a 5-minute window start timestamp as a canonical slot_id."""
    return dt.strftime("%Y-%m-%dT%H:%M")


def ensure_menu_seeded(session: Session) -> dict[str, MenuItem]:
    """Insert missing catalog dishes idempotently and return slug->MenuItem map."""
    existing = {item.slug: item for item in session.exec(select(MenuItem)).all()}
    created = False
    for entry in CANTEEN_MENU_CATALOG:
        if entry["slug"] not in existing:
            item = MenuItem(
                slug=entry["slug"],
                name=entry["name"],
                category=entry["category"],
                price_inr=entry["price_inr"],
                prep_minutes=entry["prep_minutes"],
                complexity_weight=entry["complexity_weight"],
                aliases_json=json.dumps(entry["aliases"]),
                allowed_modifiers_json=json.dumps(entry["allowed_modifiers"]),
                is_available=True,
            )
            session.add(item)
            existing[item.slug] = item
            created = True

    if created:
        session.commit()
        for slug in list(existing.keys()):
            session.refresh(existing[slug])
    return existing


def ensure_slots_seeded(
    session: Session, reference_time: datetime | None = None
) -> list[TimeSlot]:
    """Generate today's 5-minute pickup slots across canteen operating hours."""
    settings = get_settings()
    ref = reference_time or settings.default_reference_time()
    open_dt = ref.replace(
        hour=settings.canteen_open_hour,
        minute=settings.canteen_open_minute,
        second=0,
        microsecond=0,
    )
    close_dt = ref.replace(
        hour=settings.canteen_close_hour,
        minute=settings.canteen_close_minute,
        second=0,
        microsecond=0,
    )

    existing_ids = set(session.exec(select(TimeSlot.slot_id)).all())
    step = timedelta(minutes=settings.slot_duration_minutes)
    cursor = open_dt
    added = False

    while cursor < close_dt:
        sid = _slot_id_for(cursor)
        if sid not in existing_ids:
            session.add(
                TimeSlot(
                    slot_id=sid,
                    start_time=cursor,
                    end_time=cursor + step,
                    max_capacity_points=settings.slot_capacity_points,
                    used_capacity_points=0,
                    status="OPEN",
                )
            )
            added = True
        cursor += step

    if added:
        session.commit()

    return list(
        session.exec(select(TimeSlot).order_by(TimeSlot.start_time)).all()
    )


def ensure_demo_orders_seeded(
    session: Session,
    menu_by_slug: dict[str, MenuItem],
    reference_time: datetime | None = None,
) -> None:
    """Seed a small realistic batch of active KDS orders if the orders table is empty."""
    has_orders = session.exec(select(Order.id).limit(1)).first()
    if has_orders is not None:
        return

    settings = get_settings()
    ref = reference_time or settings.default_reference_time()

    demo_orders = [
        {
            "order_code": "AF-1001",
            "student_id": "25901",
            "student_name": "Student 25901",
            "raw_input_text": "2 masala dosa crispy, 1 chai kam sugar",
            "offset_min": 10,  # 13:05 relative to 12:55
            "status": "PREPARING",
            "lines": [
                ("masala-dosa", 2, ["crispy"]),
                ("masala-chai", 1, ["less_sugar"]),
            ],
        },
        {
            "order_code": "AF-1002",
            "student_id": "25902",
            "student_name": "Student 25902",
            "raw_input_text": "1 masala dosa less oil, 2 samosa",
            "offset_min": 10,  # 13:05 batching with AF-1001
            "status": "CONFIRMED",
            "lines": [
                ("masala-dosa", 1, ["less_oil"]),
                ("samosa", 2, []),
            ],
        },
        {
            "order_code": "AF-1003",
            "student_id": "25903",
            "student_name": "Student 25903",
            "raw_input_text": "1 chole bhature, 1 cold coffee less sugar",
            "offset_min": 20,  # 13:15 slot (partially loaded, leaves room for demo)
            "status": "CONFIRMED",
            "lines": [
                ("chole-bhature", 1, []),
                ("cold-coffee", 1, ["less_sugar"]),
            ],
        },
    ]

    for spec in demo_orders:
        slot_start = ref + timedelta(minutes=spec["offset_min"])
        # Align cleanly to 5-minute boundary
        aligned_minute = (slot_start.minute // 5) * 5
        slot_start = slot_start.replace(minute=aligned_minute, second=0, microsecond=0)
        slot_id = _slot_id_for(slot_start)
        slot = session.get(TimeSlot, slot_id)
        if slot is None:
            continue

        total_price = 0
        total_complexity = 0
        order_items: list[OrderItem] = []

        for slug, qty, mods in spec["lines"]:
            dish = menu_by_slug[slug]
            assert dish.id is not None
            subtotal_c = dish.complexity_weight * qty
            total_price += dish.price_inr * qty
            total_complexity += subtotal_c
            order_items.append(
                OrderItem(
                    order_id=0,
                    menu_item_id=dish.id,
                    quantity=qty,
                    modifiers_json=json.dumps(mods),
                    unit_price_inr=dish.price_inr,
                    complexity_subtotal=subtotal_c,
                )
            )

        order = Order(
            order_code=spec["order_code"],
            student_id=spec["student_id"],
            student_name=spec["student_name"],
            raw_input_text=spec["raw_input_text"],
            slot_id=slot.slot_id,
            total_price_inr=total_price,
            total_complexity=total_complexity,
            status=spec["status"],
            created_at=ref,
        )
        session.add(order)
        session.flush()
        assert order.id is not None

        for item in order_items:
            item.order_id = order.id
            session.add(item)

        payload_b64, sig_hex, _ = sign_qr_token(
            order_id=order.id,
            order_code=order.order_code,
            slot_id=slot.slot_id,
            slot_end=slot.end_time,
            secret=settings.qr_secret,
            grace_minutes=settings.qr_grace_minutes,
        )
        order.qr_payload = payload_b64
        order.qr_signature = sig_hex

        slot.used_capacity_points += total_complexity
        if slot.used_capacity_points >= slot.max_capacity_points:
            slot.status = "THROTTLED"
        session.add(slot)
        session.add(order)

    session.commit()


def seed_phase1_data(session: Session, reference_time: datetime | None = None) -> None:
    """Ensure demo accounts, catalog, today's 5-min slots, and sample KDS orders are seeded."""
    ensure_demo_users_seeded(session)
    menu_by_slug = ensure_menu_seeded(session)
    ensure_slots_seeded(session, reference_time=reference_time)
    ensure_demo_orders_seeded(session, menu_by_slug, reference_time=reference_time)
