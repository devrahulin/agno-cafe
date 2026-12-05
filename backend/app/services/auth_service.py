"""Portal authentication, PBKDF2 password hashing, and HMAC session tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.config import get_settings
from app.db.models import UserAccount
from app.schemas.auth import AppViewType, AuthSessionResponse, PortalType
from app.schemas.common import ApiError

STUDENT_ID_START = 25901
STUDENT_ID_END = 25975
DEFAULT_STUDENT_PASSWORD = "0007"
DEFAULT_CAFE_PASSWORD = "admin"

DEMO_ACCOUNTS: list[dict[str, str]] = [
    *[
        {
            "username": str(roll),
            "display_name": f"Student {roll}",
            "portal": "student",
            "staff_role": "student",
            "pin": DEFAULT_STUDENT_PASSWORD,
        }
        for roll in range(STUDENT_ID_START, STUDENT_ID_END + 1)
    ],
    {
        "username": "CAFE 1",
        "display_name": "Cafe 1",
        "portal": "cafe",
        "staff_role": "kds",
        "pin": DEFAULT_CAFE_PASSWORD,
    },
    {
        "username": "CAFE 2",
        "display_name": "Cafe 2",
        "portal": "cafe",
        "staff_role": "kds",
        "pin": DEFAULT_CAFE_PASSWORD,
    },
    {
        "username": "CANTEEN",
        "display_name": "Canteen",
        "portal": "cafe",
        "staff_role": "manager",
        "pin": DEFAULT_CAFE_PASSWORD,
    },
]


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash a password/PIN using PBKDF2-HMAC-SHA256 with a random salt."""
    used_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        used_salt.encode("ascii"),
        120_000,
    ).hex()
    return f"{used_salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password/PIN against a stored PBKDF2 hash in constant time."""
    if "$" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split("$", 1)
    candidate = hash_password(password, salt=salt).split("$", 1)[1]
    return hmac.compare_digest(expected_digest, candidate)


def ensure_demo_users_seeded(session: Session) -> None:
    """Idempotently seed Student (25901-25975, PIN 0007) and Cafe (cafe 1, cafe 2, canteen, pass admin)."""
    existing_rows = session.exec(select(UserAccount)).all()
    by_username = {u.username: u for u in existing_rows}
    changed = False

    for legacy_id in ("STU-101", "STU-102", "STU-103", "CAFE-KDS", "CAFE-MGR"):
        legacy = by_username.get(legacy_id)
        if legacy is not None:
            session.delete(legacy)
            changed = True

    for acct in DEMO_ACCOUNTS:
        current = by_username.get(acct["username"])
        if current is None:
            session.add(
                UserAccount(
                    username=acct["username"],
                    display_name=acct["display_name"],
                    portal=acct["portal"],
                    staff_role=acct["staff_role"],
                    password_hash=hash_password(acct["pin"]),
                )
            )
            changed = True
        elif not verify_password(acct["pin"], current.password_hash):
            current.password_hash = hash_password(acct["pin"])
            current.display_name = acct["display_name"]
            current.staff_role = acct["staff_role"]
            session.add(current)
            changed = True

    if changed:
        session.commit()


def _views_for_user(portal: str, staff_role: str) -> tuple[AppViewType, list[AppViewType]]:
    if portal == "student":
        return "student", ["student"]
    if staff_role == "manager":
        return "manager", ["kds", "manager"]
    return "kds", ["kds", "manager"]


def _sign_session_token(user: UserAccount) -> str:
    settings = get_settings()
    exp = int((datetime.now() + timedelta(hours=24)).timestamp())
    payload = {
        "username": user.username,
        "display_name": user.display_name,
        "portal": user.portal,
        "staff_role": user.staff_role,
        "exp": exp,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(
        settings.qr_secret.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload_b64}.{sig}"


def _outlet_for_user(user: UserAccount) -> str:
    if user.username == "CAFE 1":
        return "cafe_1"
    if user.username == "CAFE 2":
        return "cafe_2"
    return "canteen"


def build_session_response(user: UserAccount, token: str | None = None) -> AuthSessionResponse:
    """Convert a UserAccount into an AuthSessionResponse with allowed views."""
    default_view, allowed_views = _views_for_user(user.portal, user.staff_role)
    portal: PortalType = "cafe" if user.portal == "cafe" else "student"
    return AuthSessionResponse(
        access_token=token or _sign_session_token(user),
        portal=portal,
        user_id=user.username,
        display_name=user.display_name,
        staff_role=user.staff_role,
        outlet=_outlet_for_user(user),
        default_view=default_view,
        allowed_views=allowed_views,
    )


def _normalize_username(portal: PortalType, username: str) -> str:
    cleaned = " ".join(username.strip().upper().split())
    if portal == "cafe":
        cleaned = re.sub(r"^CAFE\s*([12])$", r"CAFE \1", cleaned)
    return cleaned


def authenticate_user(
    session: Session,
    portal: PortalType,
    username: str,
    password: str,
) -> AuthSessionResponse:
    """Validate portal credentials and return a signed AuthSessionResponse."""
    normalized_username = _normalize_username(portal, username)
    user = session.exec(
        select(UserAccount).where(UserAccount.username == normalized_username)
    ).first()

    if user is None or user.portal != portal or not verify_password(password, user.password_hash):
        raise ApiError(
            status_code=401,
            error_code="INVALID_CREDENTIALS",
            message=f"Invalid {portal} ID or PIN. Check your portal selection and try again.",
        )

    return build_session_response(user)


def register_student(
    session: Session,
    username: str,
    display_name: str,
    password: str,
) -> AuthSessionResponse:
    """Register a new Student account and immediately return a signed session."""
    normalized_username = username.strip().upper()
    existing = session.exec(
        select(UserAccount).where(UserAccount.username == normalized_username)
    ).first()
    if existing is not None:
        raise ApiError(
            status_code=409,
            error_code="ACCOUNT_EXISTS",
            message=f"Student ID '{normalized_username}' is already registered.",
        )

    user = UserAccount(
        username=normalized_username,
        display_name=display_name.strip(),
        portal="student",
        staff_role="student",
        password_hash=hash_password(password),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return build_session_response(user)


def decode_session_token(session: Session, token: str) -> AuthSessionResponse:
    """Verify an HMAC-signed bearer session token and load its UserAccount."""
    settings = get_settings()
    cleaned = token.strip()
    if "." not in cleaned:
        raise ApiError(
            status_code=401,
            error_code="INVALID_TOKEN",
            message="Malformed session token.",
        )
    payload_b64, sig = cleaned.split(".", 1)
    expected = hmac.new(
        settings.qr_secret.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected, sig):
        raise ApiError(
            status_code=401,
            error_code="INVALID_TOKEN",
            message="Invalid session signature.",
        )

    padding = "=" * (-len(payload_b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(payload_b64 + padding).decode("utf-8"))
        username = str(payload["username"])
        exp = int(payload["exp"])
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        raise ApiError(
            status_code=401,
            error_code="INVALID_TOKEN",
            message="Unreadable session payload.",
        ) from exc

    if int(datetime.now().timestamp()) > exp:
        raise ApiError(
            status_code=401,
            error_code="SESSION_EXPIRED",
            message="Session expired — please sign in again.",
        )

    user = session.exec(
        select(UserAccount).where(UserAccount.username == username)
    ).first()
    if user is None:
        raise ApiError(
            status_code=401,
            error_code="ACCOUNT_NOT_FOUND",
            message="Account no longer exists.",
        )
    return build_session_response(user, token=cleaned)
