"""Monitor Mode: backend-enforced read-only surface.

Mutating HTTP methods are rejected while Monitor Mode is on. The background
collector is unaffected because it never goes through these endpoints.
"""
from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.paths import monitor_mode_enabled

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class MonitorModeMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method in _SAFE_METHODS:
            return await call_next(request)
        # WebSocket upgrade is GET; this branch is HTTP only.
        if not monitor_mode_enabled():
            return await call_next(request)
        path = request.url.path
        if path == "/ws" or path.startswith("/ws/"):
            return await call_next(request)
        return JSONResponse(
            status_code=403,
            content={
                "detail": "Monitor Mode is read-only. Mutation endpoints are disabled.",
                "code": "MONITOR_MODE",
            },
        )
