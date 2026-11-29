"""Student and Cafe portal login, registration, and session inspection routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header
from sqlmodel import Session

from app.db.database import get_session
from app.schemas.auth import AuthSessionResponse, LoginRequest, RegisterStudentRequest
from app.schemas.common import ApiError
from app.services.auth_service import (
    authenticate_user,
    decode_session_token,
    register_student,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=AuthSessionResponse)
def login(
    payload: LoginRequest,
    session: Annotated[Session, Depends(get_session)],
) -> AuthSessionResponse:
    """Authenticate a Student or Cafe staff account."""
    return authenticate_user(
        session=session,
        portal=payload.portal,
        username=payload.username,
        password=payload.password,
    )


@router.post("/register", response_model=AuthSessionResponse, status_code=201)
def register(
    payload: RegisterStudentRequest,
    session: Annotated[Session, Depends(get_session)],
) -> AuthSessionResponse:
    """Register a new Student portal account."""
    return register_student(
        session=session,
        username=payload.username,
        display_name=payload.display_name,
        password=payload.password,
    )


@router.get("/me", response_model=AuthSessionResponse)
def me(
    session: Annotated[Session, Depends(get_session)],
    authorization: Annotated[str | None, Header()] = None,
) -> AuthSessionResponse:
    """Verify Bearer session token and return the active user profile."""
    if not authorization or not authorization.startswith("Bearer "):
        raise ApiError(
            status_code=401,
            error_code="MISSING_TOKEN",
            message="Authorization Bearer token required.",
        )
    token = authorization.removeprefix("Bearer ").strip()
    return decode_session_token(session, token)
