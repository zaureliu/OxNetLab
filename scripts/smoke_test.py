"""OxNetLab automated end-to-end smoke test entry point.

Boots a real backend (uvicorn) and frontend (vite dev server) as child
processes, then verifies the full chain:

    backend startup -> health -> database -> system metrics -> target CRUD
    persisted history -> realtime WebSocket -> real alert firing -> frontend
    served -> frontend-to-backend proxy.

Uses a dedicated SQLite file so repeated runs are deterministic. Only child
processes started here are terminated at the end; ports occupied by other
applications are never touched (the test moves itself to free ports).
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

PROJECT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_DIR / "backend"
FRONTEND_DIR = PROJECT_DIR / "frontend"
PYTHON = PROJECT_DIR / ".venv" / "Scripts" / "python.exe"

SMOKE_DB = BACKEND_DIR / "data" / "oxnetlab_smoke.db"
HEALTH_TIMEOUT = 90.0
CYCLE_WAIT_SECONDS = 8.0


def find_free_port(preferred: int) -> int:
    """Return ``preferred`` when bindable, otherwise scan upward (never kills owners)."""
    for candidate in range(preferred, preferred + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", candidate))
                return candidate
            except OSError:
                continue
    raise RuntimeError("no free port found in range")


class Service:
    """A child process owned by this test, always cleaned up via taskkill /T."""

    def __init__(self, name: str, args: list[str], cwd: Path, env_extra: dict[str, str] | None = None) -> None:
        self.name = name
        env = os.environ.copy()
        if env_extra:
            env.update(env_extra)
        self.process = subprocess.Popen(  # noqa: S603 - fixed argv built above
            args,
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def alive(self) -> bool:
        return self.process.poll() is None

    def stop(self) -> None:
        if self.process.poll() is None:
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(self.process.pid)],
                capture_output=True,
                timeout=15,
                check=False,
            )
        try:
            self.process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            return


def spawn_backend(port: int) -> Service:
    return Service(
        "backend",
        [str(PYTHON), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        BACKEND_DIR,
        {"OXNET_DB_PATH": str(SMOKE_DB)},
    )


def probe_health(client: httpx.Client, base: str) -> dict | None:
    try:
        response = client.get(f"{base}/api/health", timeout=3.0)
        body = response.json() if response.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        return None
    if body and body.get("database_ok") and body.get("collector_running"):
        return body
    return None


def start_backend(client: httpx.Client) -> tuple[Service | None, int, dict | None]:
    """Start uvicorn on the first port where it becomes fully healthy."""
    deadline = time.time() + HEALTH_TIMEOUT
    port = find_free_port(8010)
    while time.time() < deadline:
        service = spawn_backend(port)
        base = f"http://127.0.0.1:{port}"
        probe_deadline = min(deadline, time.time() + 20.0)
        while time.time() < probe_deadline:
            if not service.alive():
                break  # exited early (bind race or crash): try next port
            health = probe_health(client, base)
            if health is not None:
                return service, port, health
            time.sleep(0.5)
        service.stop()
        port = find_free_port(port + 1)
    return None, port, None


def check_websocket(port: int) -> tuple[bool, str]:
    import asyncio

    import websockets

    async def _receive() -> dict:
        async with websockets.connect(f"ws://127.0.0.1:{port}/ws", open_timeout=10) as ws:
            raw = await asyncio.wait_for(ws.recv(), timeout=20)
            return json.loads(raw)

    try:
        payload = asyncio.run(_receive())
        return "type" in payload, f"received event type={payload.get('type')}"
    except Exception as exc:  # noqa: BLE001 - report any ws failure as text
        return False, f"{type(exc).__name__}: {exc}"


def main() -> int:
    results: list[tuple[str, bool, str]] = []

    def record(label: str, ok: bool, detail: str = "") -> bool:
        results.append((label, ok, detail))
        print(f"{'PASS' if ok else 'FAIL'} | {label}" + (f" | {detail}" if detail else ""))
        return ok

    for stale in (SMOKE_DB, SMOKE_DB.with_suffix(".db-journal")):
        stale.unlink(missing_ok=True)

    frontend_port = find_free_port(5173)
    frontend: Service | None = None
    backend: Service | None = None

    try:
        with httpx.Client() as client:
            backend, backend_port, health = start_backend(client)
        base = f"http://127.0.0.1:{backend_port}"
        if not record("BACKEND STARTUP", backend is not None and health is not None, base):
            return finish(results)
        assert health is not None  # narrowed by record() above
        record(
            "HEALTH CHECK",
            health["database_ok"] and health["collector_running"],
            f"status={health['status']} version={health['version']}",
        )
        record("DATABASE", health["database_ok"])

        with httpx.Client(base_url=base) as client:
            snapshot = client.get("/api/system/current").json()
            record(
                "SYSTEM METRICS",
                0 <= snapshot["cpu_total"] <= 100
                and snapshot["ram_percent"] > 0
                and len(snapshot["disks"]) >= 1
                and snapshot["uptime_seconds"] > 0,
                f"cpu={snapshot['cpu_total']}% ram={snapshot['ram_percent']}%",
            )

            network = client.get("/api/network").json()
            record("NETWORK INTERFACES", len(network["interfaces"]) >= 1, f"{len(network['interfaces'])} ifaces")

            created = client.post(
                "/api/targets", json={"name": "Smoke localhost", "address": "localhost"}
            )
            listed = client.get("/api/targets").json()
            record(
                "TARGET ENDPOINT",
                created.status_code == 201 and any(t["address"] == "localhost" for t in listed),
                f"total_targets={len(listed)}",
            )

            # Speed up collection so several cycles fit inside the wait window.
            client.put("/api/settings", json={"values": {"collect_interval_seconds": "2"}})
            time.sleep(CYCLE_WAIT_SECONDS)

            history = client.get("/api/metrics/history?minutes=10").json()
            statuses = client.get("/api/targets").json()
            smoke_target = next((t for t in statuses if t["name"] == "Smoke localhost"), {})
            record(
                "METRICS PERSISTED",
                history["count"] >= 2 and smoke_target.get("samples_in_window", 0) >= 1,
                f"samples={history['count']} smoke_ping={smoke_target.get('online')}",
            )

            dns_results = client.get("/api/dns/results?minutes=10").json()
            record("DNS CHECKS RAN", len(dns_results) >= 1, f"entries={len(dns_results)}")

            http_results = client.get("/api/http-monitor/results?minutes=10").json()
            record("HTTP CHECKS RAN", len(http_results) >= 1, f"entries={len(http_results)}")

            # Real alert mechanism: lower the CPU threshold to 1% so the live
            # engine must fire cpu_high on genuine telemetry, then restore it.
            client.put("/api/settings", json={"values": {"cpu_threshold_percent": "1"}})
            time.sleep(3.5)
            alerts_body = client.get("/api/alerts?status=active").json()
            fired = any(a["type"] == "cpu_high" for a in alerts_body)
            client.put("/api/settings", json={"values": {"cpu_threshold_percent": "90"}})
            record("ALERT ENGINE FIRED", fired, f"active_alerts={len(alerts_body)}")

            all_alerts = client.get("/api/alerts").json()
            record("ALERTS API", isinstance(all_alerts, list))

            ws_ok, ws_detail = check_websocket(backend_port)
            record("WEBSOCKET", ws_ok, ws_detail)

        dist_index = FRONTEND_DIR / "dist" / "index.html"
        record("FRONTEND BUILD EXISTS", dist_index.exists(), str(dist_index.name))

        # OXNET_PORT keeps the dev proxy pointed at whichever port the backend
        # actually bound (8000 may belong to another application).
        frontend = Service(
            "frontend",
            ["cmd", "/c", "npm", "run", "dev", "--", "--port", str(frontend_port), "--strictPort"],
            FRONTEND_DIR,
            {"OXNET_PORT": str(backend_port)},
        )
        frontend_up = False
        page_deadline = time.time() + 75
        with httpx.Client(timeout=4.0) as fe_client:
            while time.time() < page_deadline:
                try:
                    page = fe_client.get(f"http://127.0.0.1:{frontend_port}/")
                    if page.status_code == 200 and 'id="root"' in page.text:
                        frontend_up = True
                        break
                except httpx.HTTPError:
                    time.sleep(1.0)
        record("FRONTEND SERVED", frontend_up, f"http://127.0.0.1:{frontend_port}")

        proxied = False
        proxy_detail = ""
        if frontend_up:
            try:
                proxied_health = httpx.get(f"http://127.0.0.1:{frontend_port}/api/health", timeout=8)
                proxied = proxied_health.status_code == 200 and proxied_health.json().get("app") == "OxNetLab"
                proxy_detail = f"status={proxied_health.status_code} body={proxied_health.text[:180]}"
            except Exception as exc:  # noqa: BLE001 - report any proxy failure as text
                proxied = False
                proxy_detail = f"{type(exc).__name__}: {exc}"
        record("FRONTEND -> BACKEND PROXY", proxied, proxy_detail)
    finally:
        if frontend is not None:
            frontend.stop()
        if backend is not None:
            backend.stop()

    return finish(results)


def finish(results: list[tuple[str, bool, str]]) -> int:
    failed = [label for label, ok, _ in results if not ok]
    print("")
    overall = "PASS" if not failed else "FAIL"
    print(f"SMOKE TEST: {overall}")
    if failed:
        print("Failed checks:", ", ".join(failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
