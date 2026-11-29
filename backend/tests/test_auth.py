"""Tests for Student (25901-25975) and Cafe portal authentication."""

from __future__ import annotations

import pytest


@pytest.mark.parametrize("roll_id", ["25901", "25940", "25975"])
def test_student_range_login_and_me_verification(client, roll_id: str) -> None:
    """Seeded students 25901..25975 log in with password 0007 and restrict views."""
    res = client.post(
        "/api/auth/login",
        json={"portal": "student", "username": roll_id, "password": "0007"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["portal"] == "student"
    assert body["user_id"] == roll_id
    assert body["display_name"] == f"Student {roll_id}"
    assert body["default_view"] == "student"
    assert body["allowed_views"] == ["student"]

    me_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["user_id"] == roll_id


@pytest.mark.parametrize("invalid_roll", ["25900", "25976"])
def test_student_outside_range_rejected(client, invalid_roll: str) -> None:
    """Roll IDs outside 25901..25975 are rejected with 401."""
    res = client.post(
        "/api/auth/login",
        json={"portal": "student", "username": invalid_roll, "password": "0007"},
    )
    assert res.status_code == 401
    assert res.json()["error_code"] == "INVALID_CREDENTIALS"


@pytest.mark.parametrize(
    ("cafe_user", "expected_view"),
    [
        ("cafe 1", "kds"),
        ("cafe1", "kds"),
        ("cafe 2", "kds"),
        ("canteen", "manager"),
    ],
)
def test_cafe_login_routes_kds_and_manager_with_admin(
    client, cafe_user: str, expected_view: str
) -> None:
    """Cafe accounts cafe 1, cafe 2, and canteen log in with password admin."""
    res = client.post(
        "/api/auth/login",
        json={"portal": "cafe", "username": cafe_user, "password": "admin"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["portal"] == "cafe"
    assert data["default_view"] == expected_view
    assert data["allowed_views"] == ["kds", "manager"]


def test_portal_mismatch_and_bad_pin_rejected(client) -> None:
    """Student cannot sign in through Cafe portal and wrong PIN returns 401."""
    mismatch = client.post(
        "/api/auth/login",
        json={"portal": "cafe", "username": "25901", "password": "0007"},
    )
    assert mismatch.status_code == 401
    assert mismatch.json()["error_code"] == "INVALID_CREDENTIALS"

    bad_pin = client.post(
        "/api/auth/login",
        json={"portal": "student", "username": "25901", "password": "1234"},
    )
    assert bad_pin.status_code == 401


def test_student_self_registration_and_duplicate_conflict(client) -> None:
    """New students can register and duplicate roll IDs fail with 409."""
    reg = client.post(
        "/api/auth/register",
        json={"username": "25999", "display_name": "Rohan K.", "password": "0007"},
    )
    assert reg.status_code == 201
    assert reg.json()["user_id"] == "25999"
    assert reg.json()["portal"] == "student"

    dup = client.post(
        "/api/auth/register",
        json={"username": "25901", "display_name": "Dup", "password": "0007"},
    )
    assert dup.status_code == 409
    assert dup.json()["error_code"] == "ACCOUNT_EXISTS"
