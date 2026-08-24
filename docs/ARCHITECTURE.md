# Architecture

OxNetLab is a two-process local application: a **FastAPI backend** that owns telemetry collection, persistence and alerting, and a **React/TypeScript frontend** that renders it. The dev server proxies `/api` and `/ws` to the backend; the backend binds to `127.0.0.1`.

## High-level data flow

```mermaid
flowchart LR
    subgraph Backend["FastAPI backend (127.0.0.1)"]
        MS[MonitorService loop]
        SC[SystemCollector psutil]
        PG[PingService ping.exe]
        DS[DnsService getaddrinfo]
        HC[HttpCheckService httpx]
        AE[AlertEngine]
        DB[(SQLite via SQLAlchemy)]
        WS[WsManager broadcast /ws]
        API[REST routers /api/*]
    end
    MS --> SC & PG & DS & HC
    SC & PG & DS & HC --> DB
    MS --> AE --> DB
    MS --> WS
    API --> DB
    FE[React frontend] -->|HTTP polling| API
    FE <-->|WebSocket| WS
```

## Backend components

### MonitorService (`app/services/monitor_service.py`)

Single asyncio task started in the FastAPI lifespan (disable with `OXNET_DISABLE_BACKGROUND=1`, used by tests). Each cycle:

1. collects one system snapshot and persists a `MetricSample`;
2. pings every enabled target concurrently (`asyncio.gather`);
3. runs DNS checks when `dns_check_interval_seconds` elapsed;
4. runs HTTP checks when `http_check_interval_seconds` elapsed;
5. evaluates alert conditions and reconciles them with stored alerts;
6. sweeps retention when the sweep period elapsed;
7. broadcasts `metrics` / `targets` / `dns` / `http` / `alerts` events over WebSocket.

Failure isolation: any exception in a cycle is logged and retried next tick; individual probe failures return error values instead of raising; a broken WebSocket client is dropped without affecting others. Shutdown cancels the task and closes the shared httpx client.

### Collectors (`app/collectors/`)

- **SystemCollector** — psutil CPU/RAM/disks/uptime/processes plus per-interface counters. Upload/download rates are deltas between consecutive samples divided by elapsed time (first sample yields 0). Loopback is excluded from aggregate host rates.
- **PingService** — `ping.exe -n 1 -w <timeout>` as an argument list (no shell), output parser tolerant to EN-US and PT-BR wording; `time<1ms` recorded as 0.5 ms. Addresses containing shell metacharacters or starting with `-`/`/` are rejected before spawning.
- **DnsService** — `socket.getaddrinfo` through the running event loop with timeout; resolver reported as `system-resolver`.
- **HttpCheckService** — shared `httpx.AsyncClient(follow_redirects=True, verify=True)`; online = status 2xx/3xx; timeouts/connection/TLS failures recorded as errors.

### AlertEngine (`app/services/alert_engine.py`)

Rules produce transient `AlertCondition`s each cycle: `cpu_high`, `ram_high`, `disk_low_free`, `target_offline` (needs ≥3 failed probes), `latency_high`, `packet_loss_high` (suppressed when fully offline to avoid double-alerting) and `http_endpoint_down`. `sync_alerts` then reconciles:

- active alert for the same `(type, source)` → update `last_seen_at`/`occurrence_count` (dedup, no flooding);
- same key resolved within `alert_cooldown_seconds` → re-open suppressed;
- active alerts whose condition disappeared → auto-resolved.

### Persistence (`app/database.py`, `app/models.py`)

SQLite file at `backend/data/oxnetlab.db` (configurable). Eight tables: `settings`, `metric_samples`, `targets`, `ping_results`, `dns_check_results`, `http_endpoints`, `http_check_results`, `alerts`. Schema created automatically (`Base.metadata.create_all`). Timestamps are timezone-aware UTC datetimes for alert rows and epoch floats for sample rows. Retention deletes rows older than `retention_hours` from all four history tables.

### REST + WS surface

Routers live in `app/api/`; Pydantic schemas in `app/schemas.py` define request/response contracts. `app/ws_manager.py` keeps a set of connected sockets, fans out JSON under a lock and discards stale clients.

## Frontend structure

- `api/client.ts` — typed fetch wrapper (relative paths, proxy-friendly), `ApiError` with parsed backend details.
- `hooks/usePolling.ts` — interval polling with cancellation and overlap guard.
- `hooks/useWebSocket.ts` — reconnect with exponential backoff (cap 15 s); exposes connection status.
- `pages/*` — nine pages; Dashboard merges initial REST loads with WS pushes; Settings edits validated server-side; History downsamples series client-side via `lib/format.ts#toSeries`.
- `components/LineChart.tsx` — dependency-free SVG time-series chart.

## Port strategy

Default backend port 8000 (`OXNET_PORT`). When occupied, users set another value in `backend/.env`; `run_frontend.bat` forwards the same value to Vite so the proxy targets match. Nothing ever kills the process holding a busy port.

```mermaid
sequenceDiagram
    participant U as User
    participant B as run_backend.bat
    participant F as run_frontend.bat
    U->>B: start
    B->>B: read OXNET_HOST/PORT from backend\.env
    B->>B: uvicorn bind 127.0.0.1:8000
    U->>F: start
    F->>F: export OXNET_PORT from backend\.env
    F->>F: vite proxy /api,/ws -> 127.0.0.1:8000
```
