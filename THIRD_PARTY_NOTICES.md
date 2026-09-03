# Third-party notices

OxNetLab is MIT-licensed. The portable Windows ZIP redistributes third-party libraries via PyInstaller. This file lists **runtime** packages we ship or depend on. License texts live in each project's upstream repository and, in the onedir tree, under `_internal/<package>-*.dist-info/`.

Do not treat this list as legal advice. SPDX identifiers below are the commonly published licenses for these projects as of the 1.2.2 packaging.

## Python (portable runtime)

| Package | Role | SPDX (upstream) |
| --- | --- | --- |
| FastAPI | HTTP API | MIT |
| Starlette | ASGI | BSD-3-Clause |
| Uvicorn | ASGI server | BSD-3-Clause |
| Pydantic / pydantic-core | validation | MIT |
| SQLAlchemy | SQLite ORM | MIT |
| psutil | host telemetry | BSD-3-Clause |
| httpx | HTTP checks | BSD-3-Clause |
| websockets | WebSocket | BSD-3-Clause |
| python-dotenv | `.env` loading | BSD-3-Clause |
| pywebview | native WebView window | BSD-3-Clause |
| anyio | async helpers | MIT |
| click | CLI (uvicorn) | BSD-3-Clause |
| certifi | CA bundle | MPL-2.0 |
| greenlet | SQLAlchemy | MIT |
| httptools | HTTP parser | MIT |
| watchfiles | reload helper | MIT |
| pythonnet / clr_loader | Windows WebView interop | MIT |

Python itself is distributed under the [PSF License](https://docs.python.org/3/license.html). PyInstaller is used at **build time** (GPL-compatible exception for frozen apps; see the PyInstaller license).

## Frontend (bundled into `frontend/dist`)

| Package | Role | SPDX (upstream) |
| --- | --- | --- |
| React / react-dom | UI | MIT |
| react-router-dom | routing | MIT |

Dev-only tools (Vite, TypeScript, ESLint, Vitest, Testing Library) are **not** required to run the portable ZIP.

## Operating system

ICMP uses Windows `ping.exe`. The UI requires Microsoft Edge WebView2 Runtime, which is a Microsoft component installed on the machine — not copied into the ZIP.
