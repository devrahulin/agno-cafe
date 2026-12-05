"""Authentication request and session response schemas for Student & Cafe portals."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

PortalType = Literal["student", "cafe"]
AppViewType = Literal["student", "kds", "manager"]


class LoginRequest(BaseModel):
    """Portal credentials submitted from the Student/Cafe login screen."""

    portal: PortalType
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=4, max_length=128)


class RegisterStudentRequest(BaseModel):
    """Self-service registration payload for a new Student account."""

    username: str = Field(min_length=3, max_length=32)
    display_name: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=4, max_length=128)


class AuthSessionResponse(BaseModel):
    """Signed session payload returned on successful Student or Cafe login."""

    access_token: str
    portal: PortalType
    user_id: str
    display_name: str
    staff_role: str
    outlet: str = "canteen"
    default_view: AppViewType
    allowed_views: list[AppViewType]
