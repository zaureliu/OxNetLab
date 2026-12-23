"""Targets CRUD + validation + history API tests."""
from app.database import SessionLocal
from app.models import PingResult, Target
from app.services.target_status import compute_all_target_statuses


def _create(client, name="Router", address="192.168.0.1"):
    return client.post("/api/targets", json={"name": name, "address": address})


def test_create_list_update_delete_cycle(client):
    response = _create(client)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0 and body["online"] is None and body["samples_in_window"] == 0

    # Lifespan seeding also creates default targets; ours must be present.
    listed = client.get("/api/targets").json()
    assert any(item["address"] == "192.168.0.1" for item in listed)

    updated = client.patch(f"/api/targets/{body['id']}", json={"enabled": False})
    assert updated.status_code == 200
    assert updated.json()["enabled"] is False

    deleted = client.delete(f"/api/targets/{body['id']}")
    assert deleted.status_code == 204
    remaining = client.get("/api/targets").json()
    assert all(item["address"] != "192.168.0.1" for item in remaining)


def test_duplicate_name_and_address_rejected(client):
    assert _create(client).status_code == 201
    assert _create(client, name="Other", address="192.168.0.1").status_code == 409
    assert _create(client, name="Router", address="10.0.0.9").status_code == 409


def test_invalid_addresses_rejected(client):
    for bad in ("", "bad; rm -rf", "a b c", "x" * 300):
        response = client.post("/api/targets", json={"name": f"t-{abs(hash(bad))}", "address": bad})
        assert response.status_code in {422}, f"expected 422 for {bad!r}, got {response.status_code}"


def test_option_like_addresses_rejected(client):
    """Regression: option-like addresses would be parsed as ping.exe flags."""
    for index, address in enumerate(("-n", "/w", "-")):
        response = client.post("/api/targets", json={"name": f"opt-{index}", "address": address})
        assert response.status_code == 422, f"expected 422 for {address!r}"


def test_patch_unknown_target_returns_404(client):
    response = client.patch("/api/targets/99999", json={"enabled": True})
    assert response.status_code == 404


def test_history_endpoint_uses_real_rows(client):
    created = _create(client).json()
    db = SessionLocal()
    try:
        db.add(PingResult(target_id=created["id"], ts=__import__("time").time(), success=True, latency_ms=12.5))
        db.commit()
    finally:
        db.close()

    response = client.get(f"/api/targets/{created['id']}/history")
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 1
    assert payload["points"][0]["latency_ms"] == 12.5

    assert client.get("/api/targets/99999/history").status_code == 404


def test_history_downsampling_spans_window_and_includes_latest(client):
    created = _create(client, name="History", address="192.168.0.2").json()
    base_ts = __import__("time").time() - 1000
    db = SessionLocal()
    try:
        for i in range(25):
            db.add(PingResult(target_id=created["id"], ts=base_ts + i, success=True, latency_ms=float(i)))
        db.commit()
    finally:
        db.close()

    payload = client.get(f"/api/targets/{created['id']}/history?minutes=60&limit=10").json()
    assert payload["count"] == 10
    assert payload["points"][0]["ts"] == base_ts
    assert payload["points"][-1]["ts"] == base_ts + 24
    assert payload["points"][-1]["latency_ms"] == 24.0


def test_status_summary_reflects_stored_results(client):
    created = _create(client).json()
    db = SessionLocal()
    try:
        target = db.get(Target, created["id"])
        target.enabled = True
        base_ts = __import__("time").time()
        rows = [(base_ts - 30, True, 10.0), (base_ts - 20, True, 20.0), (base_ts - 10, False, None)]
        for ts, ok, latency in rows:
            db.add(PingResult(target_id=target.id, ts=ts, success=ok, latency_ms=latency))
        db.commit()
        statuses = compute_all_target_statuses(db)
    finally:
        db.close()

    mine = next(status for status in statuses if status["id"] == created["id"])
    assert mine["online"] is False
    assert mine["packet_loss_pct"] == 33.33
    assert mine["latency_avg_ms"] == 15.0


def test_patch_name_is_normalized_before_duplicate_check(client):
    """Regression: renaming to " Foo " used to slip past the clash check and 500."""
    assert _create(client, name="Foo", address="192.168.0.10").status_code == 201
    other = _create(client, name="Bar", address="192.168.0.11").json()

    clash = client.patch(f"/api/targets/{other['id']}", json={"name": " Foo "})
    assert clash.status_code == 409

    renamed = client.patch(f"/api/targets/{other['id']}", json={"name": "  Baz  "})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Baz"

    blank = client.patch(f"/api/targets/{other['id']}", json={"name": "   "})
    assert blank.status_code == 422
