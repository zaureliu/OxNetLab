"""HTTP monitor API: CRUD plus a real negative check against a closed local port."""
import asyncio

import httpx

from app.collectors import http_check_service
from app.collectors.http_check_service import check_url, classify_status


def test_endpoint_crud_cycle(client):
    created = client.post(
        "/api/http-monitor/endpoints",
        json={"name": "Example", "url": "https://example.com"},
    )
    assert created.status_code == 201
    endpoint_id = created.json()["id"]
    assert created.json()["online"] is None

    dup_name = client.post("/api/http-monitor/endpoints", json={"name": "Example", "url": "https://other.com"})
    assert dup_name.status_code == 409

    bad_url = client.post("/api/http-monitor/endpoints", json={"name": "NoScheme", "url": "ftp://files.com"})
    assert bad_url.status_code == 422

    patched = client.patch(f"/api/http-monitor/endpoints/{endpoint_id}", json={"enabled": False})
    assert patched.status_code == 200 and patched.json()["enabled"] is False

    deleted = client.delete(f"/api/http-monitor/endpoints/{endpoint_id}")
    assert deleted.status_code == 204
    assert client.delete(f"/api/http-monitor/endpoints/{endpoint_id}").status_code == 404


def test_real_check_against_closed_port_records_failure(client):
    created = client.post(
        "/api/http-monitor/endpoints",
        json={"name": "ClosedPort", "url": "http://127.0.0.1:9/"},
    )
    endpoint_id = created.json()["id"]

    checked = client.post(f"/api/http-monitor/endpoints/{endpoint_id}/check")
    assert checked.status_code == 201
    body = checked.json()
    assert body["online"] is False
    assert body["status_code"] is None
    assert body["error"], "connection failure must be recorded"
    assert body["duration_ms"] is not None

    listed = client.get("/api/http-monitor/results?endpoint_id={}".format(endpoint_id)).json()
    assert len(listed) == 1

    endpoints = client.get("/api/http-monitor/endpoints").json()
    mine = next(item for item in endpoints if item["id"] == endpoint_id)
    assert mine["online"] is False
    assert mine["last_error"]


def test_classify_status_rule():
    assert classify_status(200) is True
    assert classify_status(302) is True
    assert classify_status(404) is False
    assert classify_status(500) is False
    assert classify_status(None) is False


def _install_mock_client(monkeypatch, handler):
    transport = httpx.MockTransport(handler)
    mock_client = httpx.AsyncClient(transport=transport, follow_redirects=True, trust_env=False)
    monkeypatch.setattr(http_check_service, "_client", mock_client)
    return mock_client


def test_check_url_reads_only_a_capped_body_prefix(monkeypatch):
    consumed = 0

    class CountingStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            nonlocal consumed
            for _ in range(100):
                chunk = b"x" * 16384
                consumed += len(chunk)
                yield chunk

    def handler(request):
        return httpx.Response(200, stream=CountingStream())

    mock_client = _install_mock_client(monkeypatch, handler)
    try:
        result = asyncio.run(check_url("http://example.test/big"))
    finally:
        asyncio.run(mock_client.aclose())
    assert result["online"] is True
    assert result["status_code"] == 200
    assert consumed <= http_check_service._MAX_BODY_BYTES + 16384


def test_check_url_total_deadline_stops_slow_drip(monkeypatch):
    class SlowStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            for _ in range(10):
                await asyncio.sleep(0.2)
                yield b"x"

    def handler(request):
        return httpx.Response(200, stream=SlowStream())

    monkeypatch.setattr(http_check_service, "_TOTAL_TIMEOUT_SECONDS", 0.3)
    mock_client = _install_mock_client(monkeypatch, handler)
    try:
        result = asyncio.run(check_url("http://example.test/slow"))
    finally:
        asyncio.run(mock_client.aclose())
    assert result["online"] is False
    assert result["error"] == "request timeout"
    assert result["duration_ms"] < 1500


def test_check_url_invalid_url_is_recorded_not_raised():
    result = asyncio.run(check_url("http://[::1"))
    assert result["online"] is False
    assert result["status_code"] is None
    assert result["error"]


def test_http_client_ignores_proxy_environment(monkeypatch):
    # A malformed NO_PROXY used to make client creation raise InvalidURL.
    monkeypatch.setenv("NO_PROXY", "http://[::1")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    asyncio.run(http_check_service.close_http_client())
    try:
        client = http_check_service.get_http_client()
        assert client is not None
    finally:
        asyncio.run(http_check_service.close_http_client())


def test_patch_endpoint_validates_like_create(client):
    """Regression: PATCH accepted file:// URLs that create rejects with 422."""
    created = client.post(
        "/api/http-monitor/endpoints",
        json={"name": "PatchMe", "url": "https://patch.example.com"},
    ).json()
    other = client.post(
        "/api/http-monitor/endpoints",
        json={"name": "Other", "url": "https://other.example.com"},
    ).json()

    bad_scheme = client.patch(
        f"/api/http-monitor/endpoints/{created['id']}",
        json={"url": "file:///etc/passwd"},
    )
    assert bad_scheme.status_code == 422

    dup_name = client.patch(
        f"/api/http-monitor/endpoints/{created['id']}",
        json={"name": " Other "},
    )
    assert dup_name.status_code == 409

    dup_url = client.patch(
        f"/api/http-monitor/endpoints/{created['id']}",
        json={"url": "https://other.example.com"},
    )
    assert dup_url.status_code == 409
    assert other["id"] != created["id"]
