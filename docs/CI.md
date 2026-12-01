# CI Workflow

The complete GitHub Actions workflow is prepared at
[`docs/ci-workflow.yml`](./ci-workflow.yml). It includes backend checks,
migration verification, frontend checks, and Playwright E2E tests, with triggers
for pushes to `agent/complete-ai-universe`, pull requests targeting `main`, and
manual dispatch.

## Why it is not active

The access token available during implementation does not have the GitHub
`workflow` scope. GitHub rejected the push that created
`.github/workflows/ci.yml`:

```text
refusing to allow a Personal Access Token to create or update workflow
`.github/workflows/ci.yml` without `workflow` scope
```

No bypass was attempted. CI must not be claimed as active until a real workflow
run exists.

## Activation

A maintainer with the `workflow` scope should push the local audit tip
(which already includes the workflow commit), or recreate the file from
`docs/ci-workflow.yml`:

```bash
git push origin agent/complete-ai-universe
# or, on a checkout without the workflow commit:
mkdir -p .github/workflows
cp docs/ci-workflow.yml .github/workflows/ci.yml
git add .github/workflows/ci.yml
git commit -m "chore(ci): activate GitHub Actions workflow"
git push origin agent/complete-ai-universe
```

Alternatively, GitHub’s web UI can add the same file.

The workflow pins GitHub-owned actions to reviewed immutable commit SHAs
(`checkout`, `setup-python`, `setup-node`) to satisfy the repository setting that
requires SHA pinning.

## Locally executed evidence

All workflow commands were executed locally:

- 544 backend tests passed, 1 upstream deprecation warning.
- `pip check` equivalent passed (`uv pip check`).
- Frontend typecheck, lint, and production build passed.
- 6 Playwright Chromium tests passed.
- Alembic upgrade, downgrade, and re-upgrade passed on SQLite.
- Local commit `96bb562` adds `.github/workflows/ci.yml`; it is not on the
  remote branch because the available token only has `repo` scope.
