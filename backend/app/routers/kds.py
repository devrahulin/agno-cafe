"""Kitchen Display System (KDS) batching, SSE streaming, and QR verify endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from app.config import get_settings
from app.db.database import get_session
from app.schemas.order import KdsBatchesResponse
from app.schemas.qr import QrVerifyRequest, QrVerifyResponse
from app.services.kds_queries import build_kds_snapshot
from app.services.kds_stream import kds_broadcaster
from app.services.qr_tokens import verify_qr_token

router = APIRouter(prefix="/api/kds", tags=["kds"])


@router.get("/batches", response_model=KdsBatchesResponse)
def get_kds_batches(
    session: Annotated[Session, Depends(get_session)],
    outlet: Annotated[str, Query()] = "canteen",
    reference_time: Annotated[datetime | None, Query()] = None,
) -> KdsBatchesResponse:
    """Return 5-minute KDS columns with grouped dish batches and individual orders."""
    return build_kds_snapshot(session, reference_time=reference_time, outlet=outlet)


@router.get("/stream")
async def stream_kds_events() -> StreamingResponse:
    """Server-Sent Events stream pushing order and QR verification updates."""
    return StreamingResponse(
        kds_broadcaster.subscribe(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/verify-qr", response_model=QrVerifyResponse)
async def verify_pickup_qr(
    payload: QrVerifyRequest,
    session: Annotated[Session, Depends(get_session)],
) -> QrVerifyResponse:
    """Verify signed pickup QR token and broadcast handover update to KDS."""
    settings = get_settings()
    result = verify_qr_token(
        session=session,
        token=payload.token,
        secret=settings.qr_secret,
        now=payload.reference_time,
    )
    if result.valid or result.code == "EXPIRED_HOLD":
        await kds_broadcaster.publish(
            "order_status_updated",
            {"order_code": result.order_code, "code": result.code, "slot_id": result.slot_id},
        )
    return result
