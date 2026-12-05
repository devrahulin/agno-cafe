"""Idempotent Phase 1 database seeding for menu catalog, 5-min slots, and sample KDS orders."""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.config import get_settings
from app.db.menu_catalog import ALL_MENU_CATALOG, OUTLET_IDS
from app.db.models import (
    CampusNotice,
    DailySummaryLog,
    MenuItem,
    Order,
    OrderItem,
    Review,
    TimeSlot,
)
from app.nlp.absa import analyze_review_aspects
from app.services.auth_service import ensure_demo_users_seeded
from app.services.qr_tokens import sign_qr_token


def _slot_id_for(dt: datetime, outlet: str = "canteen") -> str:
    """Format a 5-minute window start timestamp as a canonical slot_id."""
    stamp = dt.strftime("%Y-%m-%dT%H:%M")
    return stamp if outlet == "canteen" else f"{outlet}@{stamp}"


def ensure_menu_seeded(session: Session) -> dict[str, MenuItem]:
    """Sync the database menu cleanly to ALL_MENU_CATALOG."""
    existing = {item.slug: item for item in session.exec(select(MenuItem)).all()}
    desired_slugs = {entry["slug"] for entry in ALL_MENU_CATALOG}
    stale_items = [item for slug, item in existing.items() if slug not in desired_slugs]

    if stale_items:
        stale_ids = [item.id for item in stale_items if item.id is not None]
        if stale_ids:
            stale_order_items = session.exec(
                select(OrderItem).where(OrderItem.menu_item_id.in_(stale_ids))  # type: ignore[attr-defined]
            ).all()
            affected_order_ids = {oi.order_id for oi in stale_order_items}
            if affected_order_ids:
                for order in session.exec(
                    select(Order).where(Order.id.in_(affected_order_ids))  # type: ignore[attr-defined]
                ).all():
                    slot = session.get(TimeSlot, order.slot_id)
                    if slot is not None:
                        slot.used_capacity_points = max(
                            0, slot.used_capacity_points - order.total_complexity
                        )
                        if slot.used_capacity_points < slot.max_capacity_points:
                            slot.status = "OPEN"
                        session.add(slot)
                    for oi in session.exec(
                        select(OrderItem).where(OrderItem.order_id == order.id)
                    ).all():
                        session.delete(oi)
                    session.delete(order)

            for rev in session.exec(
                select(Review).where(Review.menu_item_id.in_(stale_ids))  # type: ignore[attr-defined]
            ).all():
                session.delete(rev)
            for log in session.exec(
                select(DailySummaryLog).where(
                    DailySummaryLog.menu_item_id.in_(stale_ids)  # type: ignore[attr-defined]
                )
            ).all():
                session.delete(log)

        for stale in stale_items:
            existing.pop(stale.slug, None)
            session.delete(stale)
        session.commit()

    changed = False
    for entry in ALL_MENU_CATALOG:
        aliases_json = json.dumps(entry["aliases"])
        modifiers_json = json.dumps(entry["allowed_modifiers"])
        item = existing.get(entry["slug"])
        if item is None:
            item = MenuItem(
                slug=entry["slug"],
                name=entry["name"],
                outlet=entry["outlet"],
                category=entry["category"],
                price_inr=entry["price_inr"],
                prep_minutes=entry["prep_minutes"],
                complexity_weight=entry["complexity_weight"],
                aliases_json=aliases_json,
                allowed_modifiers_json=modifiers_json,
                is_available=True,
            )
            session.add(item)
            existing[entry["slug"]] = item
            changed = True
        elif (
            item.name != entry["name"]
            or item.outlet != entry["outlet"]
            or item.category != entry["category"]
            or item.price_inr != entry["price_inr"]
            or item.prep_minutes != entry["prep_minutes"]
            or item.complexity_weight != entry["complexity_weight"]
            or item.aliases_json != aliases_json
            or item.allowed_modifiers_json != modifiers_json
        ):
            item.name = entry["name"]
            item.outlet = entry["outlet"]
            item.category = entry["category"]
            item.price_inr = entry["price_inr"]
            item.prep_minutes = entry["prep_minutes"]
            item.complexity_weight = entry["complexity_weight"]
            item.aliases_json = aliases_json
            item.allowed_modifiers_json = modifiers_json
            item.is_available = True
            session.add(item)
            changed = True

    if changed:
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
    added = False

    for outlet in OUTLET_IDS:
        cursor = open_dt
        while cursor < close_dt:
            sid = _slot_id_for(cursor, outlet=outlet)
            if sid not in existing_ids:
                session.add(
                    TimeSlot(
                        slot_id=sid,
                        outlet=outlet,
                        start_time=cursor,
                        end_time=cursor + step,
                        max_capacity_points=settings.slot_capacity_points,
                        used_capacity_points=0,
                        status="OPEN",
                    )
                )
                existing_ids.add(sid)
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
            "raw_input_text": "2 masala dosa crispy, 1 tea kam sugar",
            "offset_min": 10,  # 13:05 relative to 12:55
            "status": "PREPARING",
            "lines": [
                ("masala-dosa", 2, ["crispy"]),
                ("tea-coffee", 1, ["less_sugar"]),
            ],
        },
        {
            "order_code": "AF-1002",
            "student_id": "25902",
            "student_name": "Student 25902",
            "raw_input_text": "1 masala dosa less oil, 2 veg samosa",
            "offset_min": 10,  # 13:05 batching with AF-1001
            "status": "CONFIRMED",
            "lines": [
                ("masala-dosa", 1, ["less_oil"]),
                ("veg-samosa", 2, []),
            ],
        },
        {
            "order_code": "AF-1003",
            "student_id": "25903",
            "student_name": "Student 25903",
            "raw_input_text": "1 biriyani chicken, 1 juice less sugar",
            "offset_min": 20,  # 13:15 slot (partially loaded, leaves room for demo)
            "status": "CONFIRMED",
            "lines": [
                ("biriyani", 1, ["chicken"]),
                ("juice", 1, ["less_sugar"]),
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
            outlet="canteen",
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


def ensure_phase3_seeded(
    session: Session,
    menu_by_slug: dict[str, MenuItem],
    reference_time: datetime | None = None,
) -> None:
    """Seed 60 days of daily logs (SEED=42), Hinglish reviews, and campus notices."""
    ref = reference_time or get_settings().default_reference_time()

    if session.exec(select(CampusNotice)).first() is None:
        session.add(
            CampusNotice(
                title="Annual Tech & Cultural Fest",
                raw_text="Annual Tech Fest and Cultural Symposium 10-12 Nov; all UG/PG departments participating.",
                event_type="FEST",
                start_date=(ref.date() - timedelta(days=5)).isoformat(),
                end_date=(ref.date() - timedelta(days=3)).isoformat(),
                affected_departments=json.dumps(["UG", "PG"]),
                footfall_multiplier=1.35,
                confidence=0.90,
                created_at=ref - timedelta(days=6),
            )
        )
        session.add(
            CampusNotice(
                title="Mid-Semester Exams (Afternoon Suspended)",
                raw_text="Mid-sem exams 14-18 Nov for CSE, ECE, and UG batches; afternoon lectures suspended.",
                event_type="EXAM",
                start_date=ref.date().isoformat(),
                end_date=(ref.date() + timedelta(days=4)).isoformat(),
                affected_departments=json.dumps(["CSE", "ECE", "UG"]),
                footfall_multiplier=0.55,
                confidence=0.92,
                created_at=ref,
            )
        )
        session.commit()

    if session.exec(select(Review)).first() is None:
        sample_reviews = [
            ("masala-dosa", "dosa thanda tha aur sambhar watery, par pickup fast"),
            ("masala-dosa", "masala dosa cold and soggy today, wait time was good"),
            ("masala-dosa", "dosa thanda mila aur chutney kam thi, price okay"),
            ("masala-dosa", "lukewarm dosa and watery sambar, quick counter handover"),
            ("tea-coffee", "chai garam aur kadak badhiya thi, instant pickup"),
            ("veg-samosa", "crispy samosa hot and fresh, great value for money"),
            ("biriyani", "biriyani tasty aur filling thi, portion size mast"),
            ("golibaje", "golibaje garam aur crispy, jaldi mila"),
            ("cafe1-chicken-roll", "chicken roll fresh and spicy, fast delivery"),
            ("cafe2-shawarma", "shawarma tasty and filling, thoda spicy aur mast"),
        ]
        for idx, (slug, text) in enumerate(sample_reviews):
            dish = menu_by_slug.get(slug)
            if dish is None or dish.id is None:
                continue
            aspects = analyze_review_aspects(text)
            session.add(
                Review(
                    menu_item_id=dish.id,
                    raw_text=text,
                    aspects_json=json.dumps(aspects),
                    created_at=ref - timedelta(hours=idx + 1),
                )
            )
        session.commit()

    if session.exec(select(DailySummaryLog)).first() is None:
        rng = random.Random(42)
        weathers = ("SUNNY", "MILD", "RAINY")
        tracked_items = [m for m in menu_by_slug.values() if m.id is not None][:28]
        for day_offset in range(60, 0, -1):
            day_dt = ref.date() - timedelta(days=day_offset)
            weather = weathers[(day_offset // 3) % len(weathers)]
            is_exam_day = 10 <= day_offset <= 14
            is_fest_day = 28 <= day_offset <= 30
            notice_mult = 0.6 if is_exam_day else (1.35 if is_fest_day else 1.0)
            weather_mult = 0.85 if weather == "RAINY" else 1.0

            for dish in tracked_items:
                assert dish.id is not None
                base_demand = 22 + (dish.id % 5) * 8
                quality = 0.48 if dish.slug == "masala-dosa" and day_offset <= 5 else 0.82
                q_mult = 0.85 + 0.25 * quality
                ordered = max(
                    5,
                    round(base_demand * notice_mult * weather_mult * q_mult)
                    + rng.randint(-2, 2),
                )
                prepared = max(ordered, round(base_demand * (1.05 if is_exam_day else 1.02)))
                wasted = max(0, prepared - ordered)
                session.add(
                    DailySummaryLog(
                        date=day_dt.isoformat(),
                        menu_item_id=dish.id,
                        units_ordered=ordered,
                        units_prepared=prepared,
                        units_wasted=wasted,
                        weather_condition=weather,
                        avg_absa_quality=round(quality, 2),
                        notice_multiplier=notice_mult,
                    )
                )
        session.commit()


def seed_phase1_data(session: Session, reference_time: datetime | None = None) -> None:
    """Ensure demo accounts, catalog, today's 5-min slots, and sample KDS orders are seeded."""
    ensure_demo_users_seeded(session)
    menu_by_slug = ensure_menu_seeded(session)
    ensure_slots_seeded(session, reference_time=reference_time)
    ensure_demo_orders_seeded(session, menu_by_slug, reference_time=reference_time)
    ensure_phase3_seeded(session, menu_by_slug, reference_time=reference_time)
