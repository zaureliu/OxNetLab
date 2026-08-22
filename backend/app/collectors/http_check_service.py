"""HTTP endpoint checks performed with httpx.

SSL verification is always enabled; certificate errors are reported as
failures instead of being silently ignored.
"""
import logging
import time

import httpx

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT = httpx.Timeout(10.0, connect=5.0)

_client: httpx.AsyncClient | None = None


def get_http_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(follow_redirects=True, timeout=_DEFAULT_TIMEOUT, verify=True)
    return _client


async def close_http_client() -> None:
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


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
        response = await get_http_client().get(url)
        status_code = response.status_code
        online = 200 <= response.status_code < 400
        if not online:
            error = f"HTTP {response.status_code}"
    except httpx.TimeoutException:
        error = "request timeout"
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
