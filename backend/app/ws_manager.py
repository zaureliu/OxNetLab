"""WebSocket connection manager broadcasting realtime events to dashboards."""
import asyncio
import json
import logging

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Tracks connected WebSocket clients and fans out JSON messages."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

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

    async def broadcast(self, payload: dict) -> None:
        """Send ``payload`` to every client; broken sockets are dropped quietly."""
        if not self._connections:
            return
        message = json.dumps(payload, default=str)
        stale: list[WebSocket] = []
        async with self._lock:
            targets = list(self._connections)
        for websocket in targets:
            try:
                await websocket.send_text(message)
            except Exception:  # noqa: BLE001 - individual client failures must not break others
                stale.append(websocket)
        if stale:
            async with self._lock:
                for websocket in stale:
                    self._connections.discard(websocket)
            logger.info("Dropped %s stale WebSocket clients", len(stale))


manager = ConnectionManager()


async def broadcast_event(event_type: str, data: object) -> None:
    """Helper used across services to emit typed events on /ws."""
    await manager.broadcast({"type": event_type, "data": data})
