"""In-memory Server-Sent Events (SSE) broadcaster for live KDS and slot updates."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from typing import Any


class KdsBroadcaster:
    """Publish/subscribe event fan-out for live KDS clients."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[str]] = set()

    async def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        """Broadcast an SSE event frame to all active subscribers."""
        if not self._subscribers:
            return
        frame = f"event: {event_type}\ndata: {json.dumps(payload, default=str)}\n\n"
        dead: list[asyncio.Queue[str]] = []
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(frame)
            except asyncio.QueueFull:
                dead.append(queue)
        for queue in dead:
            self._subscribers.discard(queue)

    async def subscribe(self) -> AsyncGenerator[str, None]:
        """Yield SSE frames and periodic keepalive comments."""
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=100)
        self._subscribers.add(queue)
        try:
            yield f"event: connected\ndata: {json.dumps({'status': 'live'})}\n\n"
            while True:
                try:
                    frame = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield frame
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            self._subscribers.discard(queue)


kds_broadcaster = KdsBroadcaster()
