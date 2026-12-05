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
TRUSTED_HOSTS=app.example.com,api.example.com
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

`APP_ENV` must be exactly `development`, `testing`, `staging`, or `production`
(after trimming and case normalization). Staging and production receive the same
fail-closed checks. Production also requires PostgreSQL, distinct `__Host-`
cookies, non-empty non-wildcard trusted hosts, TLS-enabled SMTP, no public
registration, no dev tokens, no debug mode, and migrations instead of schema
auto-creation.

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

`docker-compose.yml` and Dockerfiles are validated in CI: the resolved Compose
configuration is checked, both images build, and the full stack starts with
backend, frontend, and Redis; health, readiness, and frontend availability are
checked before teardown. The local environment used for this audit has no
Docker/Podman runtime.

Compose publishes the frontend and API only on `127.0.0.1`, not on every host
interface. The frontend runtime image installs production dependencies only and
has its own health check. This is a local evaluation topology, not a production
deployment.

The backend image entrypoint runs `alembic upgrade head` unless
`RUN_MIGRATIONS=false`. Compose therefore starts against the current schema. For
multi-replica production deployments, disable automatic migrations and run them
as a separate release job. Uvicorn trust for proxy headers is controlled with
`FORWARDED_ALLOW_IPS`; set it to the reverse proxy address, not a broad public
range.

The compose file uses SQLite on a named volume and a Redis service for shared
throttling. For production use PostgreSQL, TLS termination, a separate migration
job, and the required `TRUSTED_HOSTS` allowlist.

## Operational checklist

- Terminate TLS and forward only HTTPS.
- Keep provider keys and database credentials in a secret manager.
- Run migrations before deploying new application versions.
- Back up the database and test restores.
- Monitor `/api/v1/system/ready`, error rates, and provider failure rates.
- Configure edge rate limiting in addition to application quotas.
- Review privacy, terms, age assurance, and provider policies before public use.
