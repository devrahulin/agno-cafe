"""Time-slot availability and load-balancer check schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class TimeSlotRead(BaseModel):
    """5-minute slot view annotated with optional order-specific eligibility."""

    slot_id: str
    outlet: str = "canteen"
    start_time: datetime
    end_time: datetime
    label: str
    max_capacity_points: int
    used_capacity_points: int
    remaining_points: int
    status: str
    is_lead_time_ok: bool = True
    is_eligible: bool = True
    block_reason: str | None = None


class SlotCheckItemInput(BaseModel):
    """Item reference used when checking capacity/lead-time before order placement."""

    menu_item_id: int
    quantity: int = Field(ge=1)


class SlotCheckRequest(BaseModel):
    """Request payload for checking a slot_id or custom From/To pickup time range."""

    slot_id: str | None = None
    pickup_from: str | None = None
    pickup_to: str | None = None
    outlet: str = "canteen"
    items: list[SlotCheckItemInput] = Field(min_length=1)
    reference_time: datetime | None = None


class SlotCheckResponse(BaseModel):
    """Slot eligibility assessment plus nearest open alternatives if blocked."""

    eligible: bool
    reason: str | None = None
    message: str
    slot_id: str
    window_label: str | None = None
    available_points: int | None = None
    order_complexity: int
    required_lead_minutes: int
    nearest_slots: list[TimeSlotRead] = Field(default_factory=list)
