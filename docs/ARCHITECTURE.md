# Architecture

OxNetLab is a local application: a **FastAPI backend** owns telemetry collection, persistence and alerting; a **React/TypeScript frontend** renders it. In development, Vite proxies `/api` and `/ws`. In the portable Windows build, `desktop.py` starts Uvicorn on loopback, serves the built frontend, and opens a **pywebview** (Edge WebView2) window on `/monitor`.

The portable edition starts in **Monitor Mode**: middleware rejects `POST`/`PUT`/`PATCH`/`DELETE`. A single WebSocket (`/ws`) carries live snapshots.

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
6. classifies operational health (`HEALTHY` / `WARNING` / `CRITICAL`) from existing telemetry — no extra probes;
7. sweeps retention when the sweep period elapsed;
8. broadcasts `metrics` / `targets` / `dns` / `http` / `alerts` / `health` events over WebSocket.

Failure isolation: any exception in a cycle is logged and retried next tick; individual probe failures return error values instead of raising; a broken WebSocket client is dropped without affecting others. Shutdown cancels the task and closes the shared httpx client.

### Collectors (`app/collectors/`)

- **SystemCollector** — psutil CPU/RAM/disks/uptime/processes plus per-interface counters. Upload/download rates are deltas between consecutive samples divided by elapsed time (first sample yields 0). Loopback is excluded from aggregate host rates. Each snapshot also includes hostname, OS label and the selected active interface (UP, non-loopback, highest RX+TX, IPv4 preferred). Hostname/OS/active interface are live fields, not persisted columns.
- **PingService** — `ping.exe -n 1 -w <timeout>` as an argument list (no shell), output parser tolerant to EN-US and PT-BR wording; `time<1ms` recorded as 0.5 ms. Addresses containing shell metacharacters or starting with `-`/`/` are rejected before spawning.
- **DnsService** — `socket.getaddrinfo` through the running event loop with timeout; resolver reported as `system-resolver`.
- **HttpCheckService** — shared `httpx.AsyncClient(follow_redirects=True, verify=True)`; online = status 2xx/3xx; timeouts/connection/TLS failures recorded as errors.

### AlertEngine (`app/services/alert_engine.py`)

Rules produce transient `AlertCondition`s each cycle: `cpu_high`, `ram_high`, `disk_low_free`, `target_offline` (needs ≥3 consecutive failed probes), `latency_high`, `packet_loss_high` (suppressed when fully offline to avoid double-alerting) and `http_endpoint_down`. CPU and RAM require `alert_persistence_samples` consecutive readings above threshold (default 3) so isolated spikes do not open alerts. Disk is evaluated on the current snapshot only. `sync_alerts` then reconciles:

- active alert for the same `(type, source)` → update `last_seen_at`/`occurrence_count` (dedup, no flooding);
- same key resolved within `alert_cooldown_seconds` → re-open suppressed;
- active alerts whose condition disappeared → auto-resolved.

### Persistence (`app/database.py`, `app/models.py`)

SQLite file at `backend/data/oxnetlab.db` (configurable). Eight tables: `settings`, `metric_samples`, `targets`, `ping_results`, `dns_check_results`, `http_endpoints`, `http_check_results`, `alerts`. Schema created automatically (`Base.metadata.create_all`). Timestamps are timezone-aware UTC datetimes for alert rows and epoch floats for sample rows. Retention deletes rows older than `retention_hours` from all four history tables.

### Operational health (`app/services/health_service.py`)

Deterministic classifier. Never opens sockets. Inputs are the latest snapshot, cached interfaces, target ping windows, latest DNS result per domain and active alerts. Checks:

| Check | HEALTHY | WARNING | CRITICAL |
| --- | --- | --- | --- |
| `app` | DB + collector running | — | DB down or collector stopped |
| `local_interface` | ≥1 non-loopback interface UP | no interface data yet | none UP |
| `gateway` | named/private gateway reachable | fewer than 3 consecutive failures / no samples | ≥3 consecutive failed probes |
| `internet` | all enabled public targets reachable | partial outage or high loss/latency | all public targets offline (mature window) |
| `dns` | all latest domain checks succeeded | some failed | all failed |

Overall status is the worst of the checks, plus CPU/RAM/disk vs configured thresholds and active HIGH/CRITICAL alerts. Gateway / internet / DNS checks are omitted when the corresponding targets or results do not exist.

`GET /api/health` keeps the original `status` (`ok`/`degraded` for app/db/collector) and adds `overall`, `checks`, `reasons`, `active_alert_count`. When the monitor loop is running, the endpoint serves the last cycle's overview from memory so it does not contend with the collector's SQLite session.

### REST + WS surface

Routers live in `app/api/`; Pydantic schemas in `app/schemas.py` define request/response contracts. `app/ws_manager.py` keeps a set of connected sockets, fans out JSON under a lock and discards stale clients.

## Frontend structure

- `api/client.ts` — typed fetch wrapper (relative paths, proxy-friendly), `ApiError` with parsed backend details.
- `hooks/usePolling.ts` — interval polling with cancellation and overlap guard.
- `hooks/useWebSocket.ts` — single shared connection (`WsProvider`) with exponential backoff (cap 15 s).
- `context/TelemetryContext.tsx` — owns live snapshot, targets, alerts, bounded history (90 metric points, 60 ping points), health and network; initial REST load + WS merge; fallback poll only when the socket is offline; light network/health refresh every 20 s when online.
- `pages/*` — Dashboard, Monitor Mode (`/monitor`), System, Network, Targets, DNS, HTTP, Alerts, History, Settings. Monitor Mode is a full-viewport layout for a dedicated 16:9 display (clock, uptime, health, sparklines, connectivity, targets, recent alerts).
- `components/LineChart.tsx` — SVG time-series; `Sparkline.tsx` — compact SVG sparkline for cards.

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
