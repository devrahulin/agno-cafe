"""Order, OrderItem, and KDS batch response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

OrderStatusType = Literal["CONFIRMED", "PREPARING", "READY", "PICKED_UP", "HOLD_EXPIRED"]


class OrderItemCreate(BaseModel):
    """Single line item when creating a pre-order."""

    menu_item_id: int
    quantity: int = Field(ge=1, le=20)
    modifiers: list[str] = Field(default_factory=list)


class OrderCreate(BaseModel):
    """Request payload for atomic slot- or range-validated order checkout."""

    student_id: str = "25901"
    student_name: str = "Student 25901"
    raw_input_text: str = ""
    outlet: str = "canteen"
    slot_id: str | None = None
    pickup_from: str | None = None
    pickup_to: str | None = None
    items: list[OrderItemCreate] = Field(min_length=1)
    reference_time: datetime | None = None


class OrderItemRead(BaseModel):
    """Serialized line item attached to an Order."""

    id: int
    menu_item_id: int
    dish_name: str
    quantity: int
    modifiers: list[str]
    unit_price_inr: int
    complexity_subtotal: int


class OrderRead(BaseModel):
    """Full Order view including signed QR token string for Express Pickup."""

    id: int
    order_code: str
    student_id: str
    student_name: str
    raw_input_text: str
    outlet: str = "canteen"
    outlet_label: str = "Canteen"
    pickup_location: str = "College Canteen — Express Pickup Counter"
    slot_id: str
    slot_label: str
    slot_end_time: datetime
    grace_expires_at: datetime
    total_price_inr: int
    total_complexity: int
    status: str
    qr_token: str
    created_at: datetime
    picked_up_at: datetime | None = None
    items: list[OrderItemRead]


class OrderStatusUpdate(BaseModel):
    """KDS status transition payload."""

    status: Literal["CONFIRMED", "PREPARING", "READY"]


class KdsDishBatch(BaseModel):
    """Aggregated dish preparation batch within a single 5-minute window."""

    menu_item_id: int
    dish_name: str
    total_quantity: int
    active_quantity: int
    modifier_breakdown: dict[str, int]


class KdsSlotColumn(BaseModel):
    """One 5-minute window column on the KDS screen."""

    slot_id: str
    label: str
    start_time: datetime
    end_time: datetime
    max_capacity_points: int
    used_capacity_points: int
    status: str
    batches: list[KdsDishBatch]
    orders: list[OrderRead]


class KdsBatchesResponse(BaseModel):
    """Complete live KDS snapshot across active upcoming 5-minute slots."""

    reference_time: datetime
    columns: list[KdsSlotColumn]
