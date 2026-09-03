"""ICMP ping via Windows ping.exe with a locale-tolerant output parser.

The parser understands both English ("time=12ms TTL=57") and Brazilian
Portuguese ("tempo=12ms TTL=57") output, plus the common failure phrases of
both locales. Numeric fields are ASCII in every code page, which keeps the
parsing robust across regional settings.
"""
import asyncio
import logging
import re
import subprocess

logger = logging.getLogger(__name__)

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Matches: time=12ms / time<1ms / tempo=12ms / tempo<1ms
_LATENCY_RE = re.compile(r"(?:time|tempo)\s*[=<]\s*(\d+)\s*ms", re.IGNORECASE)
_REPLY_RE = re.compile(r"(?:bytes|bytes=)\s*=\s*\d+|resposta de|reply from", re.IGNORECASE)

_FAILURE_MARKERS = (
    # EN-US
    "request timed out",
    "could not find host",
    "destination host unreachable",
    "general failure",
    "transmit failed",
    "unreachable",
    "timed out",
    "cannot resolve",
    # PT-BR
    "esgotado o tempo limite",
    "não foi possível encontrar o host",
    "nao foi possivel encontrar o host",
    "host de destino inacessível",
    "host de destino inacessivel",
    "falha geral",
    "falha na transmissão",
    "falha na transmissao",
    "inacessível",
    "inacessivel",
)


def parse_ping_output(output_text: str) -> tuple[bool, float | None, str | None]:
    """Parse one ping.exe reply.

    Returns ``(success, latency_ms, error)``. ``<1ms`` replies are recorded as
    ``0.5 ms`` — the documented midpoint convention for sub-millisecond RTTs.
    """
    lowered = output_text.lower()
    latency_match = _LATENCY_RE.search(output_text)
    if latency_match is not None:
        latency = float(latency_match.group(1))
        if "<" in latency_match.group(0) and latency <= 1:
            latency = 0.5
        return True, latency, None

    for marker in _FAILURE_MARKERS:
        if marker in lowered:
            return False, None, marker

    if _REPLY_RE.search(output_text):
        return False, None, "reply without timing information"

    return False, None, "no reply parsed from ping output"


async def ping_host(address: str, timeout_ms: int = 2000) -> tuple[bool, float | None, str | None]:
    """Run a single ICMP echo request against ``address``.

    A failure of one target never raises; errors are returned as values so the
    monitoring loop keeps running even when every destination is down.
    """
    # Reject empty values, shell metacharacters and option-like tokens so the
    # address can never be parsed as an extra ping.exe flag.
    if (
        not address
        or address[0] in "-/"
        or any(ch in address for ch in " \t;&|<>")
    ):
        return False, None, "invalid target address"

    process = await asyncio.create_subprocess_exec(
        "ping",
        "-n", "1",
        "-w", str(timeout_ms),
        address,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        creationflags=_CREATE_NO_WINDOW,
    )
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=timeout_ms / 1000 + 5.0)
    except asyncio.CancelledError:
        await _kill_ping(process)
        raise
    except asyncio.TimeoutError:
        await _kill_ping(process)
        return False, None, f"ping timed out after {timeout_ms} ms"

    decoded = stdout.decode("utf-8", errors="replace")
    success, latency, error = parse_ping_output(decoded)
    if not success and process.returncode != 0 and error == "no reply parsed from ping output":
        first_line = decoded.strip().splitlines()[0] if decoded.strip() else "empty ping output"
        return False, None, first_line[:255]
    return success, latency, error


async def _kill_ping(process: asyncio.subprocess.Process) -> None:
    """Ensure a ping.exe child does not survive cancellation or timeout."""
    try:
        if process.returncode is None:
            process.kill()
            await process.wait()
    except Exception:  # noqa: BLE001 - best-effort cleanup
        logger.debug("ping subprocess cleanup failed", exc_info=True)
