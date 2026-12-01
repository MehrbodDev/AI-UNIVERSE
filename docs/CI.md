# CI Workflow

The executable workflow is `.github/workflows/ci.yml`. `docs/ci-workflow.yml`
is kept as a documented template.

It runs on:

- pushes to `agent/complete-ai-universe`;
- pull requests targeting `main`;
- manual `workflow_dispatch`.

Jobs:

- **Backend**: install dependencies, `pip check`, full pytest, and Alembic
  upgrade → downgrade → re-upgrade on a fresh SQLite database.
- **Frontend**: `npm ci`, typecheck, ESLint, and production build.
- **End-to-end**: install Playwright Chromium, start the backend with a test
  database and the frontend, then run all browser journeys.

Permissions are limited to `contents: read`; concurrency cancels superseded runs.
GitHub-owned actions are pinned to reviewed immutable commit SHAs to satisfy the
repository’s SHA-pinning requirement.

## Actual run status

Workflow activation succeeded after the `workflow` scope was granted.

**Run:** [46727825482](https://github.com/MehrbodDev/AI-UNIVERSE/actions/runs/46727825482)

**Status:** completed **success**

| Job | Result |
| --- | --- |
| Backend tests | success |
| Frontend checks | success |
| Browser end-to-end | success |

The run executed on commit `0b3dc1a`.

## Local evidence

- 544 backend tests passed, 1 upstream deprecation warning.
- `uv pip check`: 70 packages compatible.
- Frontend typecheck, lint, production build passed.
- 6 Playwright Chromium tests passed.
- Alembic upgrade, downgrade, and re-upgrade passed on SQLite.
