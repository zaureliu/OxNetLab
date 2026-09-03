# PROJECT_STATUS — OxNetLab v1.2.2

Updated: 2026-09-03

## Product

Local-first Windows network observability dashboard. Portable onedir build (`PyInstaller` + `pywebview`) starts in Monitor Mode (read-only). Source checkout can run a Vite + FastAPI lab for configuration.

## Version

**1.2.2** — tagged `v1.2.2`. Portable artifact is published as a GitHub Release ZIP, not in git.

## What ships

| Area | Status |
| --- | --- |
| FastAPI + Uvicorn loopback backend | complete |
| React + TypeScript Monitor Mode NOC dashboard | complete |
| System / disk / process / NIC telemetry (psutil) | complete |
| ICMP / DNS / HTTP collectors | complete |
| Deterministic health + alerts + event feed | complete |
| Single shared WebSocket | complete |
| Monitor Mode 403 on mutations | complete |
| Portable PyInstaller onedir + WebView2 | complete |
| MIT License | complete |

## Tests (source, last local validation)

| Suite | Result |
| --- | --- |
| Backend pytest | 107 passed |
| Frontend vitest | 32 passed |
| Frontend lint | PASS |
| Frontend production build | PASS |
| Smoke (`scripts/smoke_test.py`) | 15/15 PASS |

CI: `.github/workflows/ci.yml` on `main` (backend on `windows-latest`, frontend on Ubuntu).

## Out of scope

No installer, auto-updater, Npcap, remote access, authentication, TLS, or product analytics.
