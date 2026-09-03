# Contributing to OxNetLab

Thanks for your interest. OxNetLab is a compact, local-first project — keep contributions small and focused.

## Setup

1. Windows 10/11, Python 3.10+, Node.js LTS.
2. `git clone https://github.com/zaureliu/OxNetLab.git && cd OxNetLab`
3. `setup_windows.bat`
4. `run_tests.bat` — the suite must be green before and after your change.

## Branches

- `main` is the default branch.
- Create short-lived feature branches: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`.

## Style

- **Backend**: Python 3.10+ type hints, SQLAlchemy 2.0, Pydantic v2. Keep routers thin; logic belongs in `app/services` or `app/collectors`.
- **Frontend**: TypeScript strict mode, function components, no new heavy dependencies without discussion.
- Match existing formatting; avoid cosmetic-only refactors.

## Tests

- Add pytest coverage in `backend/tests` for backend behavior changes. Bug fixes should include a regression test when viable.
- Frontend logic (formatters, client, components) should extend the vitest suite.
- Keep the suite hermetic: no required internet, no fixed ports, no shared global state.

## Pull requests

A PR should:

- describe the motivation and the change;
- keep `pytest`, `vitest`, `npm run lint` and `npm run build` green;
- update documentation when behavior or setup changes;
- not commit secrets, databases, logs, `release/`, or local environment files;
- pass CI (`.github/workflows/ci.yml`).

Do not add installers, auto-updaters, cloud telemetry, packet capture or LAN servers without an explicit design discussion.

## Reporting bugs

Open an issue using the bug report template. Include OxNetLab version, Windows version, steps to reproduce, expected vs observed behavior and redacted logs.

## Security

Do not open public issues for security vulnerabilities. See [SECURITY.md](SECURITY.md).
