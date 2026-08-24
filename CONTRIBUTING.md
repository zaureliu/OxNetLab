# Contributing to OxNetLab

Thanks for your interest! OxNetLab is a compact, local-first project — keep contributions small and focused.

## Setup

1. Windows 10/11, Python 3.10+, Node.js LTS.
2. `git clone <repository-url> && cd OxNetLab`
3. `setup_windows.bat`
4. `run_tests.bat` — everything must be green before and after your change.

## Branches

- `master` is the stable branch.
- Create short-lived feature branches: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`.

## Style

- **Backend**: Python 3.10+ type hints, docstrings on modules, SQLAlchemy 2.0 typed style, Pydantic v2 for API contracts. Keep routers thin; logic belongs in `app/services` or `app/collectors`.
- **Frontend**: TypeScript strict mode (do not disable), function components, no new heavy dependencies without prior discussion.
- Match the existing formatting; avoid cosmetic-only refactors.

## Tests

- Add/adjust pytest tests in `backend/tests` for any backend behavior change. Bug fixes must include a regression test when technically viable.
- Frontend changes with testable logic (formatters, client, components) should extend the vitest suite.
- The suite must stay hermetic: no internet access, no fixed ports, no shared state.

## Pull requests

A PR should:

- describe the motivation and the change;
- keep `pytest`, `vitest`, `npm run lint` and `npm run build` green;
- update documentation (README / docs/) when behavior or setup changes;
- not commit secrets, databases, logs or local environment files;
- pass CI (`.github/workflows/ci.yml`) on a clean runner.

## Reporting bugs

Open an issue using the bug report template. Include OxNetLab version, Windows version, steps to reproduce, expected vs observed behavior and redacted logs.

## Security

Do not open public issues for security vulnerabilities. See [SECURITY.md](SECURITY.md) for the private reporting path.
