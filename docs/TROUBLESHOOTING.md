# Troubleshooting

## Backend starts but database tables are missing

For local development set `AUTO_CREATE_SCHEMA=true`. For production, leave it
false and run:

```bash
cd backend
alembic upgrade head
```

## Registration returns 403

`ALLOW_PUBLIC_REGISTRATION` is disabled. This is the default outside
`development`. Enable it only for local testing or after an approved access
policy exists.

## Registration returns 422 for the date of birth

The server enforces users aged 18 or older. The date must also not be in the
future.

## Login returns 429

Too many failed attempts for the same IP and email. Wait for the `Retry-After`
window, or restart the development process to clear the in-memory throttle.

## Chat returns 429

The user reached the per-minute or daily provider request quota. Check
`/api/v1/usage` and the configured limits.

## Chat returns 401

The session expired or was revoked. Sign in again.

## Chat returns 403 “CSRF validation failed”

The `aiu_csrf` cookie and `X-CSRF-Token` header must match and belong to the
current session. Clear cookies and sign in again.

## OpenAI never becomes available

Check `AI_UNIVERSE_OPENAI_ENABLED`, the API key, and the provider status
endpoint. Registration failures are logged at startup. The base URL must be
HTTPS (HTTP is only allowed for explicit localhost development).

## Provider spellcheck/response errors

Provider responses are validated. Invalid JSON, missing text, or identity
mismatches are reported as `provider_invalid_response`; internal details are
not returned to the browser.

## Frontend cannot reach the backend

Set `NEXT_PUBLIC_API_BASE_URL` before building the frontend. The value is
inlined at build time. Confirm CORS origins include the frontend origin. For
cookie-based sessions, use the same hostname for frontend and API during local
development (for example `127.0.0.1` for both); a `localhost` page calling a
`127.0.0.1` API is cross-site and will not send the `SameSite=Lax` session cookie.

## Redis is required in production

Set `REDIS_URL` and run a shared Redis instance. Production startup fails
without it; development and tests use an in-memory throttle. Redis timeouts
return a sanitized 503, and `/api/v1/system/ready` reports `redis: error` when the
shared throttle backend is unavailable.

## Login says email verification required

Complete the verification flow, then sign in. Tokens are single-use; requesting
a new token invalidates the previous unused token.

## Spending limit cannot be enforced

Configure `PROVIDER_PRICING_JSON` with `reserve_usd` for every external model,
or remove `MONTHLY_SPEND_LIMIT_USD`. Unknown historical external costs block
further external spend until the operator reviews the usage records.
