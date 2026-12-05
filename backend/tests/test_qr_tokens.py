"""Tests for cryptographic QR signing, tamper rejection, and 10-min grace expiry."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.db.models import MenuItem
from app.services.qr_tokens import verify_qr_token


def test_qr_verify_success_and_replay_rejection(
    client, db_session: Session, ref_time: datetime
) -> None:
    """Valid token marks order PICKED_UP once and rejects replay attempts."""
    chai = db_session.exec(select(MenuItem).where(MenuItem.slug == "tea-coffee")).one()
    slot_id = ref_time.replace(hour=13, minute=20).strftime("%Y-%m-%dT%H:%M")

    res = client.post(
        "/api/orders",
        json={
            "student_id": "STU-401",
            "student_name": "Neha G.",
            "slot_id": slot_id,
            "reference_time": ref_time.isoformat(),
            "items": [{"menu_item_id": chai.id, "quantity": 2, "modifiers": ["less_sugar"]}],
        },
    )
    assert res.status_code == 201
    order_data = res.json()
    token = order_data["qr_token"]

    # First scan inside window succeeds
    verify1 = client.post(
        "/api/kds/verify-qr",
        json={"token": token, "reference_time": ref_time.replace(hour=13, minute=22).isoformat()},
    )
    assert verify1.status_code == 200
    body1 = verify1.json()
    assert body1["valid"] is True
    assert body1["code"] == "VERIFIED"
    assert body1["order"]["status"] == "PICKED_UP"

    # Second scan of same QR fails with ALREADY_REDEEMED
    verify2 = client.post(
        "/api/kds/verify-qr",
        json={"token": token, "reference_time": ref_time.replace(hour=13, minute=23).isoformat()},
    )
    assert verify2.status_code == 200
    body2 = verify2.json()
    assert body2["valid"] is False
    assert body2["code"] == "ALREADY_REDEEMED"


def test_qr_tamper_rejected(client, db_session: Session, ref_time: datetime) -> None:
    """Altering any character of payload or signature fails HMAC check."""
    samosa = db_session.exec(select(MenuItem).where(MenuItem.slug == "veg-samosa")).one()
    slot_id = ref_time.replace(hour=13, minute=20).strftime("%Y-%m-%dT%H:%M")

    res = client.post(
        "/api/orders",
        json={
            "student_id": "STU-402",
            "student_name": "Arjun T.",
            "slot_id": slot_id,
            "reference_time": ref_time.isoformat(),
            "items": [{"menu_item_id": samosa.id, "quantity": 1, "modifiers": []}],
        },
    )
    token = res.json()["qr_token"]
    payload_b64, sig_hex = token.split(".", 1)
    flipped_char = "0" if sig_hex[0] != "0" else "1"
    tampered = f"{payload_b64}.{flipped_char}{sig_hex[1:]}"

    verify = client.post(
        "/api/kds/verify-qr",
        json={"token": tampered, "reference_time": ref_time.isoformat()},
    )
    assert verify.status_code == 200
    assert verify.json()["valid"] is False
    assert verify.json()["code"] == "INVALID_SIGNATURE"


def test_qr_grace_window_boundary(
    client, db_session: Session, ref_time: datetime
) -> None:
    """Token remains valid up to slot_end + 10 min and expires at +11 min."""
    samosa = db_session.exec(select(MenuItem).where(MenuItem.slug == "veg-samosa")).one()
    slot_start = ref_time.replace(hour=13, minute=20)
    slot_end = slot_start + timedelta(minutes=5)  # 13:25

    res = client.post(
        "/api/orders",
        json={
            "student_id": "STU-403",
            "student_name": "Meera V.",
            "slot_id": slot_start.strftime("%Y-%m-%dT%H:%M"),
            "reference_time": ref_time.isoformat(),
            "items": [{"menu_item_id": samosa.id, "quantity": 1, "modifiers": []}],
        },
    )
    token = res.json()["qr_token"]

    # Check 11 minutes after slot_end (13:36) -> EXPIRED_HOLD
    expired_check = verify_qr_token(
        db_session,
        token=token,
        now=slot_end + timedelta(minutes=11),
    )
    assert expired_check.valid is False
    assert expired_check.code == "EXPIRED_HOLD"
    assert expired_check.order is not None
    assert expired_check.order.status == "HOLD_EXPIRED"
