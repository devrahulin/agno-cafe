"""Express QR verification request and response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.order import OrderRead

QrStatusCode = Literal[
    "VERIFIED",
    "INVALID_FORMAT",
    "INVALID_SIGNATURE",
    "ORDER_NOT_FOUND",
    "ALREADY_REDEEMED",
    "EXPIRED_HOLD",
]


class QrVerifyRequest(BaseModel):
    """Payload sent from KDS QR scanner or manual verification input."""

    token: str
    reference_time: datetime | None = None


class QrVerifyResponse(BaseModel):
    """Outcome of cryptographic QR verification + 10-minute grace window check."""

    valid: bool
    code: QrStatusCode
    message: str
    order_code: str | None = None
    slot_id: str | None = None
    order: OrderRead | None = None
