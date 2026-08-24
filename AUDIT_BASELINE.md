# AUDIT_BASELINE

Baseline captured before any audit modifications. Uncommitted changes present in the working tree were **preserved** (port adaptation 8000 -> 8010 from a previous local session: `.env.example`, `run_dev.bat`, `run_frontend.bat`).

```text
DATE: 2026-08-24
BRANCH: master
HEAD: d3bbc575825e223038b02e6b08935b63e518cce6
WORKING TREE: DIRTY (3 modified files preserved, not discarded)
  - .env.example   (OXNET_PORT=8000 -> 8010)
  - run_dev.bat    (default port message 8000 -> 8010)
  - run_frontend.bat (fallback port 8000 -> 8010)
PYTHON VERSION: 3.11.9
NODE VERSION: v24.19.0
NPM VERSION: 11.17.0
OS: Windows (build 5.1.19041.3031, PowerShell 5.1)
```

## Notes

- `git reset --hard`, `git clean`, destructive checkout were NOT executed.
- The uncommitted port changes are treated as intentional local configuration; they will be reviewed at the end of the audit (see FULL_AUDIT_REPORT.md).
