# STRUCTURE_AUDIT — OxNetLab

Audit date: 2026-08-24 · Baseline HEAD: `d3bbc57`

## Technical inventory

```text
OxNetLab/
├── .env.example              environment template (no secrets)          OK
├── .gitignore                local artifacts excluded                   OK (improved in audit)
├── AUDIT_BASELINE.md         git baseline captured before edits         OK
├── CHANGELOG.md              keep-a-changelog style                     OK
├── CONTRIBUTING.md           created by audit                           NEW
├── CODE_OF_CONDUCT.md        created by audit                           NEW
├── SECURITY.md               created by audit                           NEW
├── GITHUB_RELEASE_PLAN.md    created by audit                           NEW
├── FULL_AUDIT_REPORT.md      created by audit                           NEW
├── PROJECT_STATUS.md         status snapshot                            OK (updated)
├── README.md                 project documentation                      OK (updated)
├── TEST_REPORT.md            test evidence                              OK (updated)
├── STRUCTURE_AUDIT.md        this inventory                             NEW
├── setup_windows.bat         venv + deps + backend\.env bootstrap       OK
├── run_backend.bat           uvicorn with host/port from .env           OK
├── run_frontend.bat          vite dev with proxy port from backend\.env OK
├── run_dev.bat               starts both windows                        OK
├── run_tests.bat             pytest + vitest + build                    OK
├── .vscode/                  portable tasks/settings/extensions         OK
├── backend/
│   ├── .env                  LOCAL ONLY (gitignored, OXNET_PORT=8010)   IGNORED
│   ├── pytest.ini            testpaths=tests, pythonpath=.              OK
│   ├── requirements.txt      9 deps, all used, bounded ranges           OK
│   ├── data/                 runtime SQLite files                       IGNORED
│   ├── app/
│   │   ├── api/              9 REST routers + /ws endpoint              OK
│   │   ├── collectors/       system/ping/dns/http collectors            OK
│   │   ├── services/         monitor/alerts/settings/stats/export       OK
│   │   ├── config.py         env-driven config                          OK
│   │   ├── database.py       SQLAlchemy engine + init_db                OK
│   │   ├── models.py         8 ORM models                               OK
│   │   ├── schemas.py        Pydantic v2 contracts                      OK
│   │   ├── ws_manager.py     WebSocket fan-out                          OK
│   │   └── main.py           app factory + lifespan seeds               OK
│   └── tests/                65 tests (hermetic, localhost-only)        OK
├── frontend/
│   ├── package.json          scripts: dev/build/test/lint present       OK
│   ├── package-lock.json     committed, npm ci verified                 OK
│   ├── vite.config.ts        proxy aligned via OXNET_PORT               OK
│   ├── tsconfig.json         strict mode                                OK
│   └── src/                  9 pages, api client, hooks, charts         OK
├── scripts/
│   └── smoke_test.py         E2E (15 checks, own child procs only)      OK
└── docs/
    ├── ARCHITECTURE.md       created by audit                           NEW
    └── screenshots/          created by audit (manual capture required) NEW
```

## Directory assessment

| DIRECTORY | PURPOSE | STATUS | ISSUES | ACTION |
| --- | --- | --- | --- | --- |
| `backend/app/api` | REST + WS routers | OK | none | none |
| `backend/app/collectors` | telemetry collection | OK | ping accepted option-like addresses | FIXED (argument-injection guard) |
| `backend/app/services` | orchestration/business rules | OK | CSV export allowed formula injection | FIXED (`_csv_safe`) |
| `backend/tests` | pytest suite | OK | 3 gaps around fixed bugs | FIXED (+4 regression tests) |
| `backend/data` | runtime SQLite | OK | none (gitignored) | none |
| `frontend/src/api` | typed REST client | OK | none | none |
| `frontend/src/hooks` | polling/websocket hooks | OK | overlapping requests possible | FIXED (in-flight guard) |
| `frontend/src/pages` | 9 dashboard pages | OK | Dashboard polling could overlap | FIXED |
| `frontend/src/components` | chart + UI primitives | OK | none | none |
| `.vscode` | portable editor config | OK | none (uses `${workspaceFolder}`) | kept |
| `scripts` | E2E smoke test | OK | kills only its own children | kept |
| root `.bat` scripts | Windows workflow | INCONSISTENT | uncommitted port change diverged from code defaults | FIXED (reverted to 8000; local override stays in gitignored `backend/.env`) |
| `docs/` | project documentation | MISSING | no architecture doc / screenshots structure | CREATED |

## Findings summary (structure)

1. **No orphan files.** Every file is referenced by runtime, tests, scripts or docs.
2. **No empty tracked files** (all `__init__.py` carry docstrings).
3. **No build artifacts or caches tracked** (`dist/`, `.venv/`, `node_modules/`, `*.db`, caches all ignored).
4. **No duplicated responsibilities**: REST routers thin, services own logic, collectors isolated.
5. **Frontend/backend separation clean** (proxy contract `/api` + `/ws`).
6. Largest tracked file: `frontend/package-lock.json` (~190 KB) — legitimate lockfile.
