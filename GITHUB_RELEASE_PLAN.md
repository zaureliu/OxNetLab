# GITHUB_RELEASE_PLAN — OxNetLab

Prepared by the local audit on 2026-08-24. Nothing in this plan was executed against any remote. **No push, no remote creation, no tag, no release.**

```text
REPOSITORY NAME: oxnetlab (suggestion; final choice is the owner's)
DESCRIPTION: Local-first Windows network observability dashboard built with FastAPI, React, TypeScript and SQLite.
SUGGESTED TOPICS: network-monitoring, observability, fastapi, react, typescript,
                  windows, sqlite, websocket, psutil, dashboard, monitoring
GITHUB VISIBILITY: PUBLIC
LICENSE: MIT (see LICENSE file; copyright 2026 Anderson A. Justino)
GITHUB READINESS: READY
DEFAULT BRANCH: main
FIRST TAG: v1.0.0 (NOT CREATED)
README STATUS: READY
CI STATUS: READY (.github/workflows/ci.yml — backend windows-latest + frontend ubuntu-latest; no deploy)
SECURITY POLICY: READY (SECURITY.md)
CONTRIBUTING: READY (CONTRIBUTING.md)
ISSUE TEMPLATES: READY (bug_report.yml, feature_request.yml)
PR TEMPLATE: READY (.github/pull_request_template.md)
CLEAN CLONE TEST: see FULL_AUDIT_REPORT.md for the executed result
BLOCKERS: none (LICENSE = MIT and VISIBILITY = PUBLIC resolved by the owner)
READY TO PUBLISH: YES — publication authorized
```

## Post-publication steps (owner)

1. Create the repository with the chosen name/visibility (do **not** initialize with a README).
2. `git remote add origin <url>` then `git push -u origin main`.
3. Optionally create tag `v1.0.0` and a GitHub Release from it.
4. Add repository description/topics from this document.
5. Enable branch protection on `main` if desired.

## Suggested badges (add to README only AFTER publication)

```markdown
[![CI](https://github.com/<owner>/oxnetlab/actions/workflows/ci.yml/badge.svg)](https://github.com/<owner>/oxnetlab/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Node](https://img.shields.io/badge/node-LTS-green)
![Platform](https://img.shields.io/badge/platform-windows-lightgrey)
```

## Dependency inventory (SBOM-equivalent)

Full inventories are already versioned and lockfile-pinned:

- Backend: `backend/requirements.txt` (9 direct deps, bounded ranges).
- Frontend: `frontend/package-lock.json` (`npm ci` verified reproducible).

No heavy SBOM tooling was added deliberately.
