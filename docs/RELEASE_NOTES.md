# AI UNIVERSE v0.1.0-alpha — Developer Preview Notes

**Status:** preparation only; not tagged and not published as a GitHub Release.

**Release classification:** internal testing / controlled engineering
validation. This is not a public beta or production release.

## Why this is not published yet

The repository is ready for internal evaluation, but the following release
blockers remain open:

1. Real SMTP delivery, bounces, and sender authentication have not been
   validated against a live mail provider.
2. Adult eligibility is self-declared. There is no independent age-assurance
   service or legal review.
3. External provider adapters have mocked HTTP tests only. No authorized live
   provider call has been made.
4. Production PostgreSQL, Redis, TLS, secrets management, backups, monitoring,
   and alerting are not deployed or drilled.
5. Terms of Service, Privacy Policy, provider-policy review, and software
   license selection remain owner/legal decisions.

Creating a tag or GitHub Release while these items are unresolved would
overstate readiness. No tag or release is created by this repository state.

## What is included

- Persistent multi-provider conversations with bounded, owner-scoped,
  provider-specific context and retry handling.
- Mock provider registered by default. OpenAI, Gemini, Claude, DeepSeek, Grok,
  Qwen, Kimi, Mistral, GLM, and Perplexity adapters exist but require explicit
  configuration and are mock-tested only.
- Verified-email accounts, Argon2id passwords, opaque sessions, CSRF
  protection, Redis-backed throttling and quotas, password reset, and
  invitation-based onboarding.
- Admin user, invitation, and usage management.
- Knowledge upload/search/grounded-answer workflows with retrieved source
  excerpts.
- Controlled, tool-free agents.
- Conservative spend reservations and unknown-cost blocking. These are
  application budgets, not provider-enforced billing caps.
- Docker Compose for local evaluation with loopback-only published ports.
- Backend, frontend, browser, PostgreSQL, Redis, and Docker Compose CI jobs.

## What is experimental

- Every external provider adapter.
- SMTP delivery (fake-server tested only).
- Knowledge keyword retrieval and citation excerpts.
- Agent workflows and provider-side cost estimation.
- Docker Compose as a local evaluation stack; it is not a production topology.

## What is not available

- Copilot integration. No supported official API integration is implemented.
- Image, audio, or video generation.
- Server-side code execution or shell/tool access for agents.
- MFA, WAF, edge rate limiting, and independent penetration testing.
- Localization. A language preference is stored but no translations ship.
- Production deployment automation, backup/restore drills, and monitoring.

## Installation

Follow `README.md` and `docs/DEPLOYMENT.md`. The shortest local path is:

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

```bash
cd frontend
npm ci
cp .env.example .env.local
npm run dev
```

Use `127.0.0.1` consistently for the frontend and API so `SameSite=Lax`
cookies work in local development.

## Validation summary

- Backend: **604 passed, 1 skipped** locally. The skip is the real-Redis test
  because no local Redis server is available.
- Frontend: typecheck, ESLint, and production build pass.
- Browser: **9 Playwright Chromium journeys** cover public pages, private-route
  gating, mobile viewport, registration, conversation persistence and context,
  account deletion, knowledge, agents, invitations, Arena, and settings.
- CI: the six jobs run on the branch and on the draft pull request. Check the
  current commit's checks before relying on a result.
- PostgreSQL, Redis, and Docker Compose are CI-verified. They are not evidence
  of a production deployment.

## Reporting issues

Report repository-level defects through the project issue tracker. Do not
include credentials, tokens, personal data, or private provider responses.
Security reports should follow `docs/SECURITY.md`.

## License

No software license has been selected. The repository owner must make that
decision before external distribution. Until then, no license is granted.
