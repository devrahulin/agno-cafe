"""Common error response contracts and application exception class."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Structured error body returned by all API endpoints."""

    error_code: str
    message: str
    details: Any = None


class ApiError(Exception):
    """Domain error mapped cleanly to structured JSON HTTP responses."""

    def __init__(
        self,
        status_code: int,
        error_code: str,
        message: str,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.details = details
