"""FastAPI application entrypoint, lifespan seeding, and global error handlers."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlmodel import Session

from app.config import get_settings
from app.db.database import engine, init_db
from app.db.seeder import seed_phase1_data
from app.routers import analytics, auth, kds, menu, nlp, orders, slots
from app.schemas.common import ApiError, ErrorResponse


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize SQLite schema and idempotent Phase 1 seed data on startup."""
    settings = get_settings()
    settings.validate_security_logging()
    init_db()
    with Session(engine) as session:
        seed_phase1_data(session)
    yield


def create_app() -> FastAPI:
    """Create and configure the Agno Food FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ApiError)
    async def api_error_handler(_request: Request, exc: ApiError) -> JSONResponse:
        body = ErrorResponse(
            error_code=exc.error_code,
            message=exc.message,
            details=exc.details,
        )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump())

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="VALIDATION_ERROR",
            message="Request validation failed.",
            details=exc.errors(),
        )
        return JSONResponse(status_code=422, content=body.model_dump())

    @app.exception_handler(HTTPException)
    async def http_error_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        body = ErrorResponse(
            error_code=f"HTTP_{exc.status_code}",
            message=str(exc.detail),
        )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump())

    @app.get("/api/health")
    def health() -> dict[str, str]:
        """Return runtime status, active NLP mode, and default demo clock."""
        ref = settings.default_reference_time()
        return {
            "status": "ok",
            "nlp_mode": settings.nlp_mode,
            "demo_reference_time": ref.isoformat(),
        }

    app.include_router(auth.router)
    app.include_router(menu.router)
    app.include_router(slots.router)
    app.include_router(orders.router)
    app.include_router(kds.router)
    app.include_router(nlp.router)
    app.include_router(analytics.router)

    return app


app = create_app()
