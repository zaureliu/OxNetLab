# OxNetLab

Local-first **network observability lab** for Windows: real-time monitoring of your own machine plus user-configured network targets, built with FastAPI, React, TypeScript and SQLite.

> Every value shown is **real telemetry** — collected via psutil, `ping.exe`, the OS DNS resolver and httpx HTTP checks. Nothing is simulated.

## Features

- **System dashboard** — CPU (total/per-core/frequency), RAM, disks, uptime, process count.
- **ICMP target monitor** — configurable targets (default seeds: localhost, detected gateway, `1.1.1.1`, `8.8.8.8`) with current/min/max/avg latency, jitter (RFC 3550 simplified) and packet loss over a 30-probe window.
- **DNS checks** — periodic and on-demand resolution through the OS resolver, with configurable domain list.
- **HTTP monitor** — CRUD endpoints, on-demand and periodic GET checks (2xx/3xx = online); SSL verification always enabled.
- **Alert engine** — CPU/RAM/disk/target-offline/latency/packet-loss/HTTP-down rules with severity levels, deduplication per `(type, source)`, configurable cooldown, auto-resolution and acknowledge.
- **History & export** — windowed charts (15 min – 24 h) backed by SQLite; CSV/JSON export of metrics, ping, DNS, HTTP and alerts datasets.
- **Realtime UI** — WebSocket push (`/ws`) with exponential-backoff reconnection; dark responsive theme; 9 pages (Dashboard, System, Network, Targets, DNS, HTTP Monitor, Alerts, History, Settings).
- **Runtime-tunable settings** — collection interval, thresholds, retention hours, ping timeout, alert cooldown; validated and persisted in the database.

## Screenshots

```text
docs/screenshots/
```

`SCREENSHOTS: MANUAL CAPTURE REQUIRED` — placeholder directory prepared; drop PNG captures of the dashboard here and reference them below.

## Architecture

```
┌─────────────────────────────┐         ┌──────────────────────────────┐
│  Frontend (React+TS+Vite)   │  REST   │  Backend (FastAPI/Uvicorn)   │
│  Dashboard/System/Network/  │ ──────▶ │  /api/* routers              │
│  Targets/DNS/HTTP/Alerts/   │ ◀────── │  MonitorService (loop async) │
│  History/Settings           │   WS    │    ├─ SystemCollector(psutil)│
└─────────────────────────────┘         │    ├─ ping.exe parser PT/EN  │
        ▲ proxy /api,/ws                │    ├─ DNS getaddrinfo        │
        │                               │    ├─ HTTP checks (httpx)    │
   vite dev server                      │    └─ AlertEngine            │
                                        │  SQLAlchemy → SQLite         │
                                        │  WS broadcast (/ws)          │
                                        └──────────────────────────────┘
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full data-flow description (MonitorService, collectors, AlertEngine, retention).

## Requirements

- Windows 10/11 (ping parsing and gateway detection are Windows-oriented)
- Python 3.10+ on PATH
- Node.js LTS (18+) and npm on PATH

No cloud services, paid APIs or external secrets are required.

## Quick Start

```bat
git clone <repository-url>     :: use the URL of your published fork/repo
cd OxNetLab
setup_windows.bat              :: creates .venv, installs deps, creates backend\.env
run_dev.bat                    :: starts backend + frontend in separate windows
```

Then open:

| Service  | Default URL                                  |
| -------- | -------------------------------------------- |
| Frontend | http://127.0.0.1:5173                        |
| Backend  | http://127.0.0.1:8000 (`/docs` = Swagger UI) |

## Windows Setup

`setup_windows.bat` performs, in order:

1. Python/Node availability check;
2. `.venv` creation;
3. backend dependencies install (`backend/requirements.txt`);
4. frontend dependencies install (`npm install`);
5. `backend\.env` creation from `.env.example` when missing.

Each step reports a clear error and pauses on failure.

## Running

```bat
run_dev.bat          :: backend + frontend together
run_backend.bat      :: backend only
run_frontend.bat     :: frontend only
run_tests.bat        :: pytest + vitest + production build check
```

The backend binds to **127.0.0.1 only**. If port 8000 is already used by another application, change `OXNET_PORT` in `backend\.env` (e.g. `8010`) — the Vite dev proxy reads the same variable via `run_frontend.bat`, so both stay aligned. OxNetLab never kills foreign processes.

## Configuration

Environment variables (see [.env.example](.env.example)) — all optional:

| Variable | Default | Purpose |
| --- | --- | --- |
| `OXNET_HOST` | `127.0.0.1` | bind address (keep loopback unless you want LAN exposure) |
| `OXNET_PORT` | `8000` | backend port |
| `OXNET_DB_PATH` | `backend/data/oxnetlab.db` | SQLite location (created automatically) |
| `OXNET_COLLECT_INTERVAL_SECONDS` | `5` | collection cycle period |
| `OXNET_PING_TIMEOUT_MS` | `2000` | ICMP timeout |
| `OXNET_DNS_INTERVAL_SECONDS` | `120` | DNS check period |
| `OXNET_HTTP_CHECK_INTERVAL_SECONDS` | `60` | HTTP check period |
| `OXNET_RETENTION_HOURS` | `24` | history retention |
| `OXNET_RETENTION_SWEEP_SECONDS` | `600` | cleanup sweep period |
| `OXNET_LOG_LEVEL` | `INFO` | console log level |
| `OXNET_CORS_ORIGINS` | localhost dev origins | allowed browser origins |

Runtime-tunable parameters (thresholds, intervals, cooldown, monitored domains) live in the **Settings** page and are stored in the database.

## Testing

```bat
run_tests.bat                                       :: full suite
.venv\Scripts\python.exe -m pytest backend\tests -v :: backend only (65 tests)
cd frontend && npm run test                         :: frontend only (17 tests)
.venv\Scripts\python.exe scripts\smoke_test.py      :: E2E against a real running app
```

Backend tests are hermetic: they use a temporary database, disable the background monitor and only touch loopback resources. The smoke test spawns its own backend/frontend child processes on free ports and terminates only those children.

See [TEST_REPORT.md](TEST_REPORT.md) for latest execution evidence.

## API

Interactive documentation: `http://127.0.0.1:8000/docs` (Swagger UI, provided by FastAPI).

```
GET  /api/health                     app/database/collector state
GET  /api/system/current             fresh on-demand snapshot
GET  /api/system/latest              last persisted sample
GET  /api/network                    interfaces + live rates
GET  /api/targets                    targets + aggregated status
POST /api/targets                    create target (duplicate-safe)
PATCH/DELETE /api/targets/{id}       edit / remove
GET  /api/targets/{id}/history       latency series
GET  /api/metrics/history            downsampled CPU/RAM/traffic series
GET  /api/alerts                     filtered listing
POST /api/alerts/{id}/ack            acknowledge
GET  /api/dns/results                stored DNS results
POST /api/dns/check                  resolve now
GET/PUT /api/dns/domains             monitored domain list
GET/POST/PATCH/DELETE /api/http-monitor/endpoints[/{id}]
POST /api/http-monitor/endpoints/{id}/check   check now
GET  /api/http-monitor/results       stored HTTP results
GET/PUT /api/settings                runtime settings
GET  /api/export/{dataset}           csv|json download
```

## WebSocket

Connect to `/ws`. Server pushes typed JSON events:

```json
{ "type": "metrics",  "data": { "...": "SystemSnapshot" } }
{ "type": "targets",  "data": [ "...TargetStatus..." ] }
{ "type": "dns",      "data": [ "...DnsResult..." ] }
{ "type": "http",     "data": [ "...endpoint statuses..." ] }
{ "type": "alerts",   "data": { "created": [], "resolved": [] } }
```

Clients may send `"ping"` and receive `{"type":"pong"}`. Broken sockets are dropped silently without affecting the monitor loop; the frontend reconnects with exponential backoff.

## Data Storage

Single SQLite file at `backend/data/oxnetlab.db` (configurable). Schema is created automatically on first start; default targets/settings/endpoints are seeded idempotently. Historical tables (metrics, ping, DNS, HTTP results) are cleaned by a periodic retention sweep using the configured `retention_hours`.

## Security Model

- **Local-first**: binds to `127.0.0.1` by default; no authentication by design — do not expose it to untrusted networks.
- **CORS**: restricted to configured local origins (default: Vite dev server).
- **No TLS bypass**: HTTP checks always verify certificates; failures count as downtime.
- **Input hardening**: target addresses reject shell metacharacters and option-like tokens; URLs must be `http(s)://`; settings values are range-validated.
- **CSV export** neutralizes spreadsheet formula injection.
- **No telemetry**: OxNetLab sends nothing to third parties; all data stays in your local database.

Details and reporting policy: [SECURITY.md](SECURITY.md).

## Troubleshooting

| Problem | Likely cause | Solution |
| --- | --- | --- |
| `Backend exited with an error ... port already in use` | port 8000 owned by another app | change `OXNET_PORT` in `backend\.env` (e.g. 8010); restart `run_frontend.bat` so the proxy follows |
| Health shows `collector_running: false` | first cycle not finished yet | wait a few seconds after startup |
| All targets offline except localhost | firewall blocking ICMP or no internet | check connectivity; public targets require internet |
| Empty charts in the first seconds | history still empty | wait 2–3 collection cycles |
| `npm run dev` fails immediately | missing node_modules | rerun `setup_windows.bat` |

## Project Structure

```
OxNetLab/
├── backend/
│   ├── app/
│   │   ├── api/            REST routers + WebSocket endpoint
│   │   ├── collectors/     system_collector, ping_service, dns_service, http_check_service
│   │   ├── services/       monitor_service, alert_engine, settings_service,
│   │   │                   stats_service, target_status, export_service
│   │   ├── config.py       env-driven configuration
│   │   ├── database.py     SQLAlchemy engine + schema bootstrap
│   │   ├── models.py       ORM models (8 tables)
│   │   ├── schemas.py      Pydantic v2 API contracts
│   │   └── main.py         app factory, lifespan, seeds
│   ├── data/               runtime SQLite (gitignored)
│   └── tests/              pytest suite (hermetic)
├── frontend/src/
│   ├── api/client.ts       typed REST client
│   ├── components/         SVG LineChart, UI primitives
│   ├── hooks/              useWebSocket, usePolling
│   ├── lib/format.ts       data transformations
│   ├── pages/              9 dashboard pages
│   └── types/api.ts        types mirroring backend schemas
├── scripts/smoke_test.py   automated E2E smoke test
├── docs/                   architecture doc, screenshots
├── .github/                CI workflow, templates, dependabot
└── *.bat                   Windows setup/run/test scripts
```

## Known Limitations

- Ping replies reported as `time<1ms` are recorded as **0.5 ms** (documented midpoint convention).
- DNS uses only the OS resolver (`system-resolver`); direct queries to specific servers are not supported.
- No authentication/TLS: deliberately local scope (127.0.0.1).
- Jitter is the simplified RFC 3550 mean absolute difference.
- The production build expects to be served behind a `/api`+`/ws` proxy (vite preview configures this); no `file://` mode.
- Gateway detection parses numeric fields of `route print -4`; if it fails, seeding simply skips the gateway target (safe degradation).
- UI strings are Brazilian Portuguese while code/docs are English.

## Development

```bat
npm run lint        :: ESLint (frontend)
npm run build       :: tsc --noEmit + vite build (strict TS)
```

Python quality tooling is intentionally minimal (bounded dependency ranges, compileall in CI). See [CONTRIBUTING.md](CONTRIBUTING.md) before opening pull requests.

## Contributing

Issues and PRs welcome — please read [CONTRIBUTING.md](CONTRIBUTING.md) first. Security concerns: [SECURITY.md](SECURITY.md).

## License

No license has been selected yet. All rights reserved by the project owner until a LICENSE file is added.
