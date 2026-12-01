# Deployment

## Prerequisites

- Python 3.12+
- Node.js 22+
- PostgreSQL 15+ for production
- TLS termination at a trusted reverse proxy

## Backend

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env, then:
alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

Production settings:

```dotenv
APP_ENV=production
AUTO_CREATE_SCHEMA=false
DATABASE_URL=postgresql+asyncpg://...
ALLOW_PUBLIC_REGISTRATION=false
SESSION_COOKIE_SECURE=true
EXPOSE_DEV_TOKENS=false
REDIS_URL=redis://your-redis:6379/0
CORS_ORIGINS=https://your-frontend.example
APP_BASE_URL=https://your-frontend.example
EMAIL_BACKEND=smtp
EMAIL_FROM=no-reply@your-domain.example
SMTP_HOST=smtp.your-provider.example
SMTP_PORT=587
SMTP_USERNAME=...
SMTP_PASSWORD=...
SMTP_STARTTLS=true
SMTP_SSL=false
SMTP_TIMEOUT=10
EMAIL_MAX_RETRIES=2
```

Production startup validates these settings and refuses to run with insecure
cookies, dev tokens, public registration, debug mode, missing Redis, missing
SMTP, auto-created schema, or non-HTTPS app/CORS origins.

Email verification is mandatory before login. Email delivery supports
`EMAIL_BACKEND=smtp` with configurable SMTP host/port/TLS/credentials and retry
policy; tests use a fake SMTP server. Real SMTP delivery still requires a
verified provider account and must be validated in staging. Development may use
`EXPOSE_DEV_TOKENS=true` for tokens. Registration and invitation creation return
503 if configured SMTP delivery fails; generic reset/resend responses remain
202 to avoid account enumeration.

When public registration is disabled, administrators invite controlled-beta
users from `/admin`. Invitation tokens are hashed, expire after 72 hours, are
single-use, and are revoked when reissued. The invitee accepts at `/invite`,
sets a password and date of birth, and receives an already-verified account.

For spend limits, set `MONTHLY_SPEND_LIMIT_USD` and provide
`PROVIDER_PRICING_JSON` entries with `input_per_million`, `output_per_million`,
and `reserve_usd` for every external model. Requests without pricing metadata are
rejected; unknown costs block further external spend.

Create the first administrator with the `BOOTSTRAP_ADMIN_*` variables on the
first run, then remove the password from the environment and rotate it. The
bootstrap date is validated against the same 18+ policy.

## Frontend

```bash
cd frontend
npm ci
NEXT_PUBLIC_API_BASE_URL=https://api.example.com/api/v1 npm run build
npm run start
```

`NEXT_PUBLIC_API_BASE_URL` is inlined at build time.

## Docker Compose

`docker-compose.yml` and Dockerfiles are validated in CI: both images build and
the full Compose stack starts with backend, frontend, and Redis; health,
readiness, and frontend availability are checked before teardown. The local
environment used for this audit had no Docker/Podman runtime.

The compose file uses SQLite on a named volume, a Redis service for shared
throttling, and runs migrations at container start; for production use
PostgreSQL and a separate migration job.

## Operational checklist

- Terminate TLS and forward only HTTPS.
- Keep provider keys and database credentials in a secret manager.
- Run migrations before deploying new application versions.
- Back up the database and test restores.
- Monitor `/api/v1/system/ready`, error rates, and provider failure rates.
- Configure edge rate limiting in addition to application quotas.
- Review privacy, terms, age assurance, and provider policies before public use.
