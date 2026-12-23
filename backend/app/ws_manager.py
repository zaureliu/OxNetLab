"""WebSocket connection manager broadcasting realtime events to dashboards."""
import asyncio
import json
import logging

from fastapi import WebSocket

logger = logging.getLogger(__name__)

# A dashboard that cannot accept a small JSON frame within this window is
# considered stuck and dropped, so it cannot stall the monitor cycle or
# delay delivery to healthy clients.
_SEND_TIMEOUT_SECONDS = 2.0
_CLOSE_TIMEOUT_SECONDS = 1.0


class ConnectionManager:
    """Tracks connected WebSocket clients and fans out JSON messages."""

    def __init__(self, send_timeout_seconds: float = _SEND_TIMEOUT_SECONDS) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._send_timeout_seconds = send_timeout_seconds

    @property
    def active_count(self) -> int:
        return len(self._connections)

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)
        logger.info("WebSocket client connected (%s total)", len(self._connections))

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)

    async def _send_one(self, websocket: WebSocket, message: str) -> bool:
        try:
            async with asyncio.timeout(self._send_timeout_seconds):
                await websocket.send_text(message)
            return True
        except Exception:  # noqa: BLE001 - individual client failures must not break others
            return False

    async def _close_quietly(self, websocket: WebSocket) -> None:
        try:
            async with asyncio.timeout(_CLOSE_TIMEOUT_SECONDS):
                await websocket.close(code=1011)
        except Exception:  # noqa: BLE001 - best effort, client is already dropped
            pass

    async def broadcast(self, payload: dict) -> None:
        """Send ``payload`` to every client in parallel.

        Broken or slow sockets are dropped quietly. Delivery to healthy
        clients never waits on a stuck one beyond the send timeout.
        """
        if not self._connections:
            return
        message = json.dumps(payload, default=str)
        async with self._lock:
            targets = list(self._connections)
        results = await asyncio.gather(*(self._send_one(websocket, message) for websocket in targets))
        stale = [websocket for websocket, delivered in zip(targets, results) if not delivered]
        if stale:
            async with self._lock:
                for websocket in stale:
                    self._connections.discard(websocket)
            await asyncio.gather(*(self._close_quietly(websocket) for websocket in stale))
            logger.info("Dropped %s stale WebSocket clients", len(stale))


manager = ConnectionManager()


async def broadcast_event(event_type: str, data: object) -> None:
    """Helper used across services to emit typed events on /ws."""
    await manager.broadcast({"type": event_type, "data": data})
