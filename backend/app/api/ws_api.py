"""WebSocket endpoint streaming realtime events."""
import ipaddress
import logging
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config import config
from app.ws_manager import manager

logger = logging.getLogger(__name__)

router = APIRouter()


def _is_loopback_host(hostname: str | None) -> bool:
    if hostname is None:
        return False
    if hostname.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def _origin_allowed(websocket: WebSocket) -> bool:
    """Reject cross-site browser connections to the local telemetry stream.

    Browsers always send ``Origin`` on WebSocket handshakes, and CORS does
    not apply to WebSockets. Without this check, any website the user visits
    could connect to the loopback backend and read live telemetry. Clients
    without an Origin header are non-browser local tools, which are already
    inside the documented same-session trust boundary.
    """
    origin = websocket.headers.get("origin")
    if not origin:
        return True

    normalized_origin = origin.rstrip("/").lower()
    configured = {item.rstrip("/").lower() for item in config.CORS_ORIGINS}
    if normalized_origin in configured:
        return True

    parsed = urlsplit(origin)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False
    if _is_loopback_host(parsed.hostname):
        return True

    host = websocket.headers.get("host", "").lower()
    return bool(host) and parsed.netloc.lower() == host


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    if not _origin_allowed(websocket):
        logger.warning("Rejected WebSocket connection from origin %s", websocket.headers.get("origin"))
        await websocket.close(code=1008)
        return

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
