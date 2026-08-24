# FULL_AUDIT_REPORT — OxNetLab

Audit date: 2026-08-24 · Auditor scope: full system audit + GitHub release readiness · Baseline: `d3bbc57` (see [AUDIT_BASELINE.md](AUDIT_BASELINE.md))

## EXECUTIVE SUMMARY

OxNetLab proved **structurally sound**. The architecture (FastAPI lifespan-driven MonitorService, isolated collectors, reconciling AlertEngine, SQLite persistence, WS fan-out, React/TS dashboard) is coherent, tested and hermetic. Six real issues were found and fixed (three of them with security or data-integrity impact), each covered by regression tests where technically viable. The repository was hardened for publication: `.gitignore` tightened, professional documentation written, CI pipeline configured for a clean GitHub runner, community templates added, secret/personal-path scans performed (clean), and reproducibility proven end-to-end through a clean-copy setup, full test suite, E2E smoke test and port-conflict validation.

No push, remote, tag or release was created. License and visibility remain owner decisions.

## ARCHITECTURE

Two-process local design; dev proxy keeps `/api`+`/ws` aligned with the configurable backend port. MonitorService runs one asyncio task inside FastAPI's lifespan with per-cycle failure isolation (`except Exception → log → retry next tick`) and clean cancellation on shutdown. Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Status: **OK**.

## BACKEND

- Routers thin, contracts typed by Pydantic v2 schemas; query limits sane (`minutes`, `limit` bounded everywhere).
- Sessions closed deterministically (`get_db` dependency + explicit `close()` in monitor loop).
- Seeds idempotent (settings, targets incl. gateway detection, HTTP endpoint).
- Export service renders only persisted data; filenames are server-generated.
- Findings fixed here: option-like target addresses reaching `ping.exe`; hardcoded `process_count=0` on `/api/system/latest`.

## FRONTEND

Strict TypeScript kept enabled; no `any`, no non-null assertions found; unused imports none (lint clean). Hooks reviewed: WebSocket hook has exponential backoff with cap and disposes correctly; polling hooks had overlapping-request races — fixed with in-flight guards. No `dangerouslySetInnerHTML`, no external link rendering from API data. UI layout preserved (no redesign, per instructions).

## DATABASE

SQLite auto-initializes on first start (proven again in clean environment). Timezone-aware UTC datetimes for alerts; epoch floats for series. FKs with `ondelete=CASCADE` plus explicit child cleanup on delete endpoints. Runtime DBs are gitignored and were never tracked. Schema migration caveat: `create_all` does not alter existing tables (no schema change was introduced by this audit, so no impact).

## NETWORKING

- Ping: locale-tolerant parser (PT-BR/EN-US), `<1ms → 0.5 ms` convention, argument-list subprocess (no shell), timeout+kill guard. Hardened against option-like addresses this audit.
- Network metrics: delta-based rates with elapsed-time division guarded (`max(0.001)`), loopback excluded from aggregates, IPv4/IPv6/MAC collected.
- DNS: OS resolver via `getaddrinfo`, timeout handled, multi-IP dedup, serialized safely.
- HTTP checks: httpx with redirects, SSL verification always on (no bypass), classification 2xx/3xx online.

## WEBSOCKET

Broadcast iterates a copy under lock; stale clients dropped individually; one dead socket cannot break the loop or other clients (verified by unit tests and live smoke). Frontend reconnects with capped exponential backoff. Status: **OK**.

## ALERT ENGINE

Reconciliation model guarantees a persistent condition updates a single row (dedup by `(type, source)`), cooldown suppresses flap storms after resolution, auto-resolution clears stale alerts, acknowledge preserved. Packet-loss rule avoids double-alerting fully-offline targets. Alert-storm risk: **not present** (tests cover dedup/cooldown/reopen).

## SECURITY

- Secret scan (tracked files + working tree): **clean** (only false positives: base64 integrity hash, docstring text).
- Git history scan (single commit): **clean** — `HISTORY SECRET DETECTED`: none.
- Personal path scan (`C:\Users\`, drive letters, usernames): **clean** in versionable content.
- Bind default `127.0.0.1`; CORS restricted to localhost dev origins (configurable); no TLS bypass anywhere; no debug/backdoor endpoints found; subprocess uses argument lists only (`ping.exe`, `route print`), both validated/hardened; CSV formula injection mitigated; SSRF surface limited to explicitly configured URLs (local-first trust model documented in README/SECURITY.md).
- Placeholder/debug scan: HTML `placeholder` attributes and test mocks only (legitimate); zero `console.log`/`debugger`; zero empty tracked files.

## DEPENDENCIES

- Python: 9 direct deps, all used, bounded ranges, no duplicates. `pytest` ships in runtime requirements (dev/runtime split considered unnecessary for this project size — documented decision). No arbitrary major upgrades performed.
- npm: dependencies/devDependencies all referenced; lockfile committed and `npm ci` verified twice (original + clean copy).
- Ruff: **not added** — existing quality gates (strict TS build, pytest suite, hermetic tests) are adequate; adding a linter now would generate large cosmetic churn, contrary to audit principles.

## TESTS

Baseline before changes: backend 61/61, frontend 17/17, lint clean, build clean (executed during this audit). After fixes: backend **65/65** (+4 regression tests), frontend 17/17, lint clean, build clean, `compileall` clean, E2E smoke **15/15**, port-conflict **3/3**. Test quality audited: asserts are behavioral, mocks confined to frontend client tests, critical paths (monitor cycle, retention, alert reconciliation, parser locales) covered. Evidence appended to [TEST_REPORT.md](TEST_REPORT.md).

## DOCUMENTATION

README rewritten for GitHub (features, architecture, quick start without invented clone URL, configuration table, testing, API list, WebSocket contract, data storage, security model, troubleshooting, limitations, license honesty). Added: `docs/ARCHITECTURE.md` (with Mermaid diagrams), `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `docs/screenshots/` placeholder (`SCREENSHOTS: MANUAL CAPTURE REQUIRED`). CHANGELOG gained an Unreleased section describing this audit. Versioning single-sourced: `1.0.0` in `backend/app/config.py` + `frontend/package.json` (consistent; documented in release plan).

## GIT HYGIENE

`.gitignore` extended (`.env.*` with `!.env.example`, `logs/`, `.ruff_cache/`, `.vite/`, SQLite variants). Verified excluded/not staged: `backend/.env`, runtime DBs, logs, node_modules, `.venv`, caches, dist. Uncommitted baseline changes (port 8010 adaptations) were analyzed, resolved as a real inconsistency (fix F1) rather than discarded blindly — final content matches HEAD defaults with local override preserved in the gitignored `backend/.env`.

## GITHUB READINESS

CI (`.github/workflows/ci.yml`): backend job on `windows-latest` (ping.exe/route-print dependent suite) with pip cache, compileall and pytest; frontend job on `ubuntu-latest` with `npm ci`, lint, vitest, strict-TS build. No deploy steps; no secrets; no external services; hermetic tests make a clean runner sufficient. Dependabot configured (npm/pip/actions, weekly/monthly, no automerge). Issue templates (bug/feature), PR template checklist, release plan with description/topics/badges prepared. Repository name suggestion `oxnetlab`; visibility and license intentionally left to the owner.

## FINDINGS

| # | Severity | Area | Finding | Status |
| --- | --- | --- | --- | --- |
| F1 | MEDIUM | Config hygiene | Versioned default port diverged from code defaults (uncommitted 8010 adaptation in `.env.example`/bat scripts vs 8000 in `config.py`/`vite.config.ts`/`run_backend.bat`) — risked proxy mismatch on clones without `backend\.env` | FIXED |
| F2 | MEDIUM | Security | Option-like addresses (`-n`, `/w`) accepted as targets and forwarded as potential `ping.exe` flags (argument injection) | FIXED |
| F3 | MEDIUM | Data integrity | `GET /api/system/latest` hardcoded `process_count=0` (UI showed misleading "Processos: 0" before first WS event) | FIXED |
| F4 | LOW | Security | CSV export allowed spreadsheet formula injection via user-controlled cells | FIXED |
| F5 | LOW | Race condition | Polling requests could overlap when responses exceeded the interval (stale overwrite risk) in `usePolling` and Dashboard loader | FIXED |
| F6 | LOW | Git hygiene | `.gitignore` missing `.env.*` variants, `logs/`, Ruff/Vite caches, `*.sqlite` | FIXED |
| F7 | INFO | Licensing | No LICENSE file exists | OWNER DECISION REQUIRED |
| F8 | INFO | Docs | No UI screenshots available for README | MANUAL CAPTURE REQUIRED |
| F9 | INFO | Release | Visibility/tag/remote undefined by design | OWNER DECISION REQUIRED |

Severity totals: CRITICAL 0 · HIGH 0 · MEDIUM 3 · LOW 3 · INFO 3.

## FIXES APPLIED

- `backend/app/collectors/ping_service.py`: reject addresses starting with `-`/`/`.
- `backend/app/api/targets.py`: same rejection at the API boundary.
- `backend/app/api/system.py` + `system_collector.live_process_count()`: real process count on `/latest`.
- `backend/app/services/export_service.py`: `_csv_safe()` neutralizes formula-leading cells (CSV path only).
- `frontend/src/hooks/usePolling.ts`, `frontend/src/pages/DashboardPage.tsx`: in-flight guards.
- `.gitignore`: expanded coverage; `.env.example` still tracked (verified with `git check-ignore`).
- `.env.example`, `run_frontend.bat`, `run_dev.bat`: restored consistent 8000 default (F1).
- Regression tests added: `test_ping_rejects_option_like_addresses`, `test_option_like_addresses_rejected`, `test_system_latest_reports_real_process_count`, `test_export_csv_neutralizes_formula_injection`.

## UNRESOLVED ITEMS

1. LICENSE choice (none exists; README states all rights reserved meanwhile).
2. Screenshots require manual capture on a machine with the dashboard running.
3. `pytest` lives in runtime requirements (deliberate, low impact — revisit if packaging changes).

## OWNER DECISIONS REQUIRED

- **LICENSE**: choose and add a LICENSE file (e.g., MIT/Apache-2.0) before publishing as open source.
- **GITHUB VISIBILITY**: public or private.
- **Repository name**: suggested `oxnetlab`.
- **Tag/release v1.0.0**: structure ready, NOT created.

## FINAL VERDICT

**PASS.** OxNetLab is structurally solid, fully validated (unit, integration, E2E, reproducibility, port-conflict), free of secrets/local artifacts in publishable content, and prepared with professional documentation and CI. Publication readiness: **READY FOR GITHUB** pending the owner decisions above.
