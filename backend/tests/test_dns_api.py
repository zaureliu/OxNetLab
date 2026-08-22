"""DNS check API: on-demand real resolution and stored results."""
from app.database import SessionLocal
from app.models import DnsCheckResult


def test_run_check_resolves_localhost(client):
    response = client.post("/api/dns/check", json={"domain": "localhost"})
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert len(body["ips"]) >= 1
    assert body["resolver"]
    assert body["duration_ms"] is not None


def test_run_check_rejects_bad_input(client):
    assert client.post("/api/dns/check", json={"domain": ""}).status_code == 422


def test_results_listing_and_history(client):
    db = SessionLocal()
    try:
        db.add(
            DnsCheckResult(
                domain="example.test", resolver="system-resolver",
                success=False, ips_json="[]", duration_ms=None,
                error="DNS resolution failed", ts=__import__("time").time(),
            )
        )
        db.commit()
    finally:
        db.close()

    listed = client.get("/api/dns/results").json()
    assert any(item["domain"] == "example.test" for item in listed)
    assert any(item["error"] for item in listed)


def test_domains_config_roundtrip(client):
    put = client.put("/api/dns/domains", json={"domains": ["a.example.com", "b.example.com"]})
    assert put.status_code == 200
    assert client.get("/api/dns/domains").json()["domains"] == ["a.example.com", "b.example.com"]

    invalid = client.put("/api/dns/domains", json={"domains": ["bad domain!!"]})
    assert invalid.status_code in {400, 422}
