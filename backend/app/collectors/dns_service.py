"""DNS checks executed through the operating system resolver (getaddrinfo).

This avoids fragile parsing entirely: ``socket.getaddrinfo`` performs a real
recursive lookup through whatever resolver the OS is configured to use, and we
report that resolver explicitly as "system-resolver".
"""
import asyncio
import logging
import socket
import time

logger = logging.getLogger(__name__)


async def check_domain(domain: str, timeout_seconds: float = 5.0) -> tuple[bool, list[str], str | None, str]:
    """Resolve ``domain`` and return ``(success, ips, error, resolver)``."""
    loop = asyncio.get_running_loop()

    async def _resolve() -> list[str]:
        infos = await loop.getaddrinfo(domain, None, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM)
        ordered: list[str] = []
        for info in infos:
            address = info[4][0]
            if address not in ordered:
                ordered.append(address)
        return ordered

    start = time.perf_counter()
    try:
        ips = await asyncio.wait_for(_resolve(), timeout=timeout_seconds)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        return True, ips, None, "system-resolver"
    except socket.gaierror as exc:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.debug("DNS failure for %s: %s", domain, exc)
        return False, [], f"DNS resolution failed: {exc}", "system-resolver"
    except asyncio.TimeoutError:
        return False, [], f"DNS timeout after {timeout_seconds:.0f}s", "system-resolver"


async def measure_domain(domain: str, timeout_seconds: float = 5.0) -> dict:
    """Convenience wrapper returning all fields needed by DnsCheckResult."""
    started = time.time()
    success, ips, error, resolver = await check_domain(domain, timeout_seconds)
    duration_ms: float | None = None
    if success:
        duration_ms = round((time.time() - started) * 1000, 2)
    return {
        "domain": domain,
        "resolver": resolver,
        "success": success,
        "ips": ips,
        "duration_ms": duration_ms,
        "error": error,
        "ts": started,
    }
