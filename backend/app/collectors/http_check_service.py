"""HTTP endpoint checks performed with httpx.

SSL verification is always enabled; certificate errors are reported as
failures instead of being silently ignored.

Checks measure the endpoint directly: proxy variables from the process
environment are ignored (``trust_env=False``), the response body is read
only up to a small cap, and the whole exchange has a total deadline so a
slow-drip endpoint cannot stall the monitor cycle.
"""
import asyncio
import logging
import time

import httpx

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT = httpx.Timeout(10.0, connect=5.0)
_TOTAL_TIMEOUT_SECONDS = 10.0
_MAX_BODY_BYTES = 64 * 1024

_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            follow_redirects=True,
            timeout=_DEFAULT_TIMEOUT,
            verify=True,
            trust_env=False,
        )
    return _client


async def close_http_client() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


async def _fetch_status_code(url: str) -> int:
    """GET ``url`` and return the status code, reading only a body prefix."""
    async with get_http_client().stream("GET", url) as response:
        received = 0
        async for chunk in response.aiter_bytes():
            received += len(chunk)
            if received >= _MAX_BODY_BYTES:
                break
        return response.status_code


async def check_url(url: str) -> dict:
    """Perform one GET request and classify the outcome.

    ``online`` is True when an HTTP response was received with status < 400.
    Connection errors, timeouts, SSL failures and >=400 statuses are offline.
    """
    started = time.time()
    status_code: int | None = None
    error: str | None = None
    online = False

    try:
        async with asyncio.timeout(_TOTAL_TIMEOUT_SECONDS):
            status_code = await _fetch_status_code(url)
        online = classify_status(status_code)
        if not online:
            error = f"HTTP {status_code}"
    except (TimeoutError, httpx.TimeoutException):
        error = "request timeout"
    except httpx.InvalidURL as exc:
        error = f"invalid URL: {exc}"[:255]
    except httpx.ConnectError as exc:
        error = f"connection failed: {exc}"[:255]
    except httpx.HTTPError as exc:
        error = f"{type(exc).__name__}: {exc}"[:255]
    except OSError as exc:
        error = f"network error: {exc}"[:255]

    duration_ms = round((time.time() - started) * 1000, 2)
    result = {
        "url": url,
        "status_code": status_code,
        "online": online,
        "duration_ms": duration_ms,
        "error": error,
        "ts": started,
    }
    logger.debug("HTTP check %s -> online=%s status=%s %.1fms", url, online, status_code, duration_ms)
    return result


def classify_status(status_code: int | None) -> bool:
    """Shared classification rule used by API and monitor paths."""
    return status_code is not None and 200 <= status_code < 400
