# Contributing

## Setup

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt

cd ../frontend
npm ci
```

## Before opening a pull request

```bash
cd backend
python -m pytest
python -m pip check

cd ../frontend
npm run typecheck
npm run lint
npm run build
```

## Rules

- Never commit `.env`, credentials, tokens, databases, or
  `provider_security_review.txt`.
- Keep provider API keys server-side.
- Add tests for behavior changes.
- Do not weaken the secure transport, CSRF, authorization, or quota checks.
- Keep provider status honest; do not mark a planned integration as working.
- Use migrations for schema changes.
- Preserve backward compatibility unless a breaking change is documented.
- Do not claim a provider is live-verified, an email was delivered, or age was
  independently verified without evidence.
- Do not add a software license file; license selection is an owner decision.
- Keep `VERSION`, the backend version, and the frontend package version in sync.

## Branches and commits

Work on a feature branch. Use clear commit messages describing the behavior
change. Do not force-push shared branches.
