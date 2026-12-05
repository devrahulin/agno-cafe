"""KDS slot column and batched dish aggregation queries."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.config import get_settings, normalize_canteen_dt
from app.db.models import MenuItem, Order, OrderItem, TimeSlot
from app.schemas.order import KdsBatchesResponse, KdsDishBatch, KdsSlotColumn, OrderRead
from app.services.serializers import format_slot_label, serialize_order


def build_kds_snapshot(
    session: Session,
    reference_time: datetime | None = None,
    outlet: str = "canteen",
) -> KdsBatchesResponse:
    """Group orders into 5-minute KDS columns with dish-level batch breakdowns."""
    settings = get_settings()
    ref = normalize_canteen_dt(reference_time) or settings.default_reference_time()
    window_start = ref - timedelta(minutes=15)
    window_end = ref + timedelta(minutes=45)

    menu_items = session.exec(select(MenuItem)).all()
    menu_map = {m.id: m for m in menu_items if m.id is not None}

    active_orders = session.exec(
        select(Order)
        .where(Order.outlet == outlet)
        .where(Order.status.in_(["CONFIRMED", "PREPARING", "READY", "HOLD_EXPIRED"]))  # type: ignore[attr-defined]
        .order_by(Order.created_at)
    ).all()
    active_slot_ids = {o.slot_id for o in active_orders}

    slots = session.exec(
        select(TimeSlot)
        .where(TimeSlot.outlet == outlet)
        .order_by(TimeSlot.start_time)
    ).all()
    visible_slots = [
        s
        for s in slots
        if (window_start <= s.start_time <= window_end) or (s.slot_id in active_slot_ids)
    ]

    all_visible_slot_ids = {s.slot_id for s in visible_slots}
    all_orders_in_window = session.exec(
        select(Order)
        .where(Order.slot_id.in_(all_visible_slot_ids))  # type: ignore[attr-defined]
        .order_by(Order.created_at)
    ).all() if all_visible_slot_ids else []

    orders_by_slot: dict[str, list[Order]] = defaultdict(list)
    for order in all_orders_in_window:
        orders_by_slot[order.slot_id].append(order)

    columns: list[KdsSlotColumn] = []
    for slot in visible_slots:
        slot_orders = orders_by_slot.get(slot.slot_id, [])
        if not slot_orders and slot.start_time < ref - timedelta(minutes=5):
            continue

        order_reads: list[OrderRead] = [
            serialize_order(session, o, menu_map=menu_map, slot=slot)
            for o in slot_orders
        ]

        # Batch identical dishes per 5-minute window across active + confirmed orders
        batch_totals: dict[int, int] = defaultdict(int)
        batch_active: dict[int, int] = defaultdict(int)
        batch_modifiers: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))

        for o in slot_orders:
            assert o.id is not None
            items = session.exec(select(OrderItem).where(OrderItem.order_id == o.id)).all()
            is_active = o.status in {"CONFIRMED", "PREPARING"}
            for item in items:
                batch_totals[item.menu_item_id] += item.quantity
                if is_active:
                    batch_active[item.menu_item_id] += item.quantity
                mods = json.loads(item.modifiers_json)
                if not mods:
                    batch_modifiers[item.menu_item_id]["regular"] += item.quantity
                else:
                    for mod in mods:
                        batch_modifiers[item.menu_item_id][mod] += item.quantity

        batches: list[KdsDishBatch] = []
        for mid, total_qty in sorted(
            batch_totals.items(), key=lambda pair: (-pair[1], pair[0])
        ):
            dish = menu_map.get(mid)
            batches.append(
                KdsDishBatch(
                    menu_item_id=mid,
                    dish_name=dish.name if dish else f"Dish #{mid}",
                    total_quantity=total_qty,
                    active_quantity=batch_active[mid],
                    modifier_breakdown=dict(batch_modifiers[mid]),
                )
            )

        columns.append(
            KdsSlotColumn(
                slot_id=slot.slot_id,
                label=format_slot_label(slot.start_time, slot.end_time),
                start_time=slot.start_time,
                end_time=slot.end_time,
                max_capacity_points=slot.max_capacity_points,
                used_capacity_points=slot.used_capacity_points,
                status=slot.status,
                batches=batches,
                orders=order_reads,
            )
        )

    return KdsBatchesResponse(reference_time=ref, columns=columns)
