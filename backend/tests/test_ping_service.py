"""Locale-tolerant ping.exe output parser plus a real loopback ping."""
import asyncio

from app.collectors.ping_service import parse_ping_output, ping_host

ENGLISH_REPLY = (
    "\r\nPinging 1.1.1.1 with 32 bytes of data:\r\n"
    "Reply from 1.1.1.1: bytes=32 time=14ms TTL=57\r\n"
    "\r\nPing statistics for 1.1.1.1:\r\n"
    "    Packets: Sent = 1, Received = 1, Lost = 0 (0% loss),\r\n"
)
PORTUGUESE_REPLY = (
    "\r\nDisparando 1.1.1.1 com 32 bytes de dados:\r\n"
    "Resposta de 1.1.1.1: bytes=32 tempo=21ms TTL=55\r\n"
    "\r\nEstatísticas do Ping para 1.1.1.1:\r\n"
    "    Pacotes: Enviados = 1, Recebidos = 1, Perdidos = 0 (0% de perda),\r\n"
)
ENGLISH_SUB_MS = "Reply from 127.0.0.1: bytes=32 time<1ms TTL=128"
ENGLISH_TIMEOUT = "Request timed out.\r\nPackets: Sent = 1, Received = 0, Lost = 1 (100% loss)"
PORTUGUESE_TIMEOUT = "Esgotado o tempo limite do pedido.\r\nPacotes: Enviados = 1, Recebidos = 0, Perdidos = 1 (100% de perda)"
PORTUGUESE_UNREACHABLE = "Resposta de 10.255.255.1: Host de destino inacessível."
ENGLISH_NO_HOST = 'Ping request could not find host naoexiste.invalid. Please check the name and try again.'


def test_parse_english_success():
    ok, latency, error = parse_ping_output(ENGLISH_REPLY)
    assert ok is True
    assert latency == 14.0
    assert error is None


def test_parse_portuguese_success():
    ok, latency, error = parse_ping_output(PORTUGUESE_REPLY)
    assert ok is True
    assert latency == 21.0
    assert error is None


def test_parse_sub_millisecond_reply():
    ok, latency, error = parse_ping_output(ENGLISH_SUB_MS)
    assert ok is True
    assert latency == 0.5
    assert error is None


def test_parse_timeouts_both_locales():
    assert parse_ping_output(ENGLISH_TIMEOUT)[0] is False
    assert parse_ping_output(ENGLISH_TIMEOUT)[2] == "request timed out"
    assert parse_ping_output(PORTUGUESE_TIMEOUT)[0] is False
    assert "esgotado" in str(parse_ping_output(PORTUGUESE_TIMEOUT)[2])


def test_parse_unreachable_and_no_host():
    ok, latency, error = parse_ping_output(PORTUGUESE_UNREACHABLE)
    assert ok is False and latency is None and "inacess" in error
    ok, _, error = parse_ping_output(ENGLISH_NO_HOST)
    assert ok is False and error == "could not find host"


def test_parse_garbage_fails_gracefully():
    ok, latency, error = parse_ping_output("completely unexpected output")
    assert ok is False and latency is None and error


def test_real_loopback_ping_succeeds():
    async def run():
        return await ping_host("127.0.0.1", timeout_ms=2000)

    success, latency, error = asyncio.run(run())
    assert success is True, f"loopback ping failed: {error}"
    assert latency is not None and latency >= 0.0
    assert error is None


def test_ping_rejects_injection_style_address():
    success, latency, error = asyncio.run(ping_host("127.0.0.1 & echo pwned"))
    assert success is False
    assert latency is None


def test_ping_rejects_option_like_addresses():
    """Regression: option-like addresses must not be forwarded as ping.exe flags."""
    for address in ("-n", "-l", "/w", ""):
        success, latency, error = asyncio.run(ping_host(address))
        assert success is False
        assert latency is None
        assert error == "invalid target address"
