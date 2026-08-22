"""WebSocket endpoint streaming realtime events."""
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.ws_manager import manager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await manager.connect(websocket)
    try:
        while True:
            # Clients only need the push stream; pings keep the socket alive.
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info("WebSocket client disconnected (%s total)", manager.active_count)
