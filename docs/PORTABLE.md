# OxNetLab portable Windows build

Version **1.2.2**. End users should download the ZIP from
[GitHub Releases](https://github.com/zaureliu/OxNetLab/releases) — not a lone `.exe`.
The layout is PyInstaller **onedir**: `OxNetLab.exe` plus `_internal\`.

Developers can also produce `release/OxNetLab-Portable/` locally; that folder is gitignored.

## How to start

1. Download `OxNetLab-Portable-v1.2.2-win-x64.zip`.
2. Extract the archive.
3. Double-click `OxNetLab.exe`. Wait a few seconds. The Monitor Mode dashboard opens.

No Python, Node, npm, pip or installer is required on the target machine.

## Build (developers)

From a development checkout with `.venv` already created by `setup_windows.bat`:

```bat
package_windows.bat
```

This builds the frontend, installs PyInstaller/pywebview into the venv, produces an onedir bundle, and copies it to `release/OxNetLab-Portable/`.

## Monitor Mode

The portable app starts **read-only**. The backend rejects `POST`/`PUT`/`PATCH`/`DELETE` with HTTP 403 (`code: MONITOR_MODE`). Collection, WebSocket and GET endpoints keep running.

Lab / configuration mode (not the default for the exe):

```text
OxNetLab.exe --lab
```

## Fullscreen

- Button **Tela cheia**
- Shortcut **F11**
- `OxNetLab.exe --start-fullscreen`

## Lifecycle

Start: mutex → pick free loopback port (default 17300) → uvicorn on `127.0.0.1` → wait `/api/health` → WebView2 window on `/monitor`.

Close: save window position → stop uvicorn (FastAPI lifespan stops the collector and HTTP client) → release mutex → exit. A second instance shows a message and exits.

## Data locations

Writable files go to `%LOCALAPPDATA%\OxNetLab\` (SQLite, rotating logs ≤ ~8 MB, window.json). The program directory stays unmodified.

## Digital signature

The executable is **not** Authenticode-signed. SmartScreen may warn on first run.

## Limitations

- Requires Microsoft Edge WebView2 Runtime.
- Binds to loopback only.
- Metrics that need elevation are reported as `UNAVAILABLE` / `REQUIRES_ELEVATION`; the app never prompts UAC.
