"""Cryptographic HMAC-SHA256 QR token signing and verification service."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta

from sqlmodel import Session

from app.config import get_settings, normalize_canteen_dt
from app.db.models import Order
from app.schemas.qr import QrVerifyResponse
from app.services.serializers import serialize_order


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def _compute_signature(payload_b64: str, secret: str) -> str:
    return hmac.new(
        secret.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()


def sign_qr_token(
    order_id: int,
    order_code: str,
    slot_id: str,
    slot_end: datetime,
    secret: str,
    grace_minutes: int = 10,
) -> tuple[str, str, str]:
    """Generate a signed QR payload, HMAC-SHA256 signature, and combined token."""
    grace_end = slot_end + timedelta(minutes=grace_minutes)
    payload = {
        "order_id": order_id,
        "order_code": order_code,
        "slot_id": slot_id,
        "exp_ts": int(grace_end.timestamp()),
    }
    raw_json = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = _b64url_encode(raw_json)
    sig_hex = _compute_signature(payload_b64, secret)
    return payload_b64, sig_hex, f"{payload_b64}.{sig_hex}"


def verify_qr_token(
    session: Session,
    token: str,
    secret: str | None = None,
    now: datetime | None = None,
) -> QrVerifyResponse:
    """Verify QR token signature, redemption state, and 10-min grace window."""
    settings = get_settings()
    active_secret = secret or settings.qr_secret
    check_now = normalize_canteen_dt(now) or settings.default_reference_time()

    cleaned = token.strip()
    if "." not in cleaned:
        return QrVerifyResponse(
            valid=False,
            code="INVALID_FORMAT",
            message="QR token format is invalid.",
        )

    payload_b64, provided_sig = cleaned.split(".", 1)
    if not payload_b64 or not provided_sig:
        return QrVerifyResponse(
            valid=False,
            code="INVALID_FORMAT",
            message="QR token is missing payload or signature.",
        )

    expected_sig = _compute_signature(payload_b64, active_secret)
    if not hmac.compare_digest(expected_sig, provided_sig):
        return QrVerifyResponse(
            valid=False,
            code="INVALID_SIGNATURE",
            message="Invalid QR signature — token may be forged or tampered.",
        )

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        order_id = int(payload["order_id"])
        exp_ts = int(payload["exp_ts"])
    except (ValueError, KeyError, json.JSONDecodeError):
        return QrVerifyResponse(
            valid=False,
            code="INVALID_FORMAT",
            message="QR payload could not be decoded.",
        )

    order = session.get(Order, order_id)
    if order is None:
        return QrVerifyResponse(
            valid=False,
            code="ORDER_NOT_FOUND",
            message="Order referenced by QR token does not exist.",
        )

    if order.status == "PICKED_UP":
        return QrVerifyResponse(
            valid=False,
            code="ALREADY_REDEEMED",
            message=f"Order {order.order_code} was already picked up.",
            order_code=order.order_code,
            slot_id=order.slot_id,
            order=serialize_order(session, order),
        )

    if int(check_now.timestamp()) > exp_ts or order.status == "HOLD_EXPIRED":
        if order.status != "HOLD_EXPIRED":
            order.status = "HOLD_EXPIRED"
            session.add(order)
            session.commit()
            session.refresh(order)
        return QrVerifyResponse(
            valid=False,
            code="EXPIRED_HOLD",
            message=f"Order {order.order_code} exceeded its 10-minute grace window and is on Hold/Expired.",
            order_code=order.order_code,
            slot_id=order.slot_id,
            order=serialize_order(session, order),
        )

    order.status = "PICKED_UP"
    order.picked_up_at = check_now
    session.add(order)
    session.commit()
    session.refresh(order)

    return QrVerifyResponse(
        valid=True,
        code="VERIFIED",
        message=f"Verified — handover {order.order_code}.",
        order_code=order.order_code,
        slot_id=order.slot_id,
        order=serialize_order(session, order),
    )
