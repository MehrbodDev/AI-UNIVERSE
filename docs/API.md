# API

Application version: `0.1.0-alpha`.

Interactive documentation is available at `/docs` and the OpenAPI schema at
`/openapi.json`. Legacy `/api` endpoints remain for backward compatibility but
are disabled outside development and rejected in production.

## Versioned API (`/api/v1`)

### System

| Method | Path | Auth |
| --- | --- | --- |
| GET | `/system/info` | Public |
| GET | `/system/health` | Public |
| GET | `/system/ready` | Public |

### Authentication

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/auth/register` | 18+; returns verification requirement, no session |
| POST | `/auth/login` | Requires verified email; sets session + CSRF cookies |
| POST | `/auth/logout` | CSRF required |
| GET | `/auth/me` | Session required |
| POST | `/auth/password/forgot` | Generic 202; rate-limited; dev token only if enabled |
| POST | `/auth/password/reset` | Single-use, expiring token; revokes sessions |
| POST | `/auth/email/verify` | Single-use, expiring token |
| POST | `/auth/email/resend` | Public, generic 202, rate-limited; invalidates old token |
| POST | `/auth/accept-invite` | Public, single-use expiring invitation token |

### Conversations

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/conversations` | `module`, `search`, `limit`, `offset` |
| POST | `/conversations` | CSRF |
| GET | `/conversations/{id}` | Owner only |
| PATCH | `/conversations/{id}` | Title, providers, archive |
| DELETE | `/conversations/{id}` | Owner only |
| POST | `/conversations/{id}/messages` | 1–5 registered ready providers; Chat/Arena require 2+ when two are ready. Model overrides must match the configured model. |
| POST | `/conversations/{id}/messages/{message_id}/retry` | Re-runs a user message with context before it |

### Providers and usage

| Method | Path |
| --- | --- |
| GET | `/providers` |
| GET | `/providers/{id}` |
| GET | `/usage` |
| GET | `/usage/records` |

Provider records separate `implemented`, `configured`, `registered`,
`available`, `mock_tested`, and `live_verified`. No external provider is
currently marked `live_verified`; adapters have mocked HTTP tests only.

### Knowledge base

| Method | Path |
| --- | --- |
| GET | `/knowledge/documents` |
| POST | `/knowledge/documents` (multipart, CSRF) |
| DELETE | `/knowledge/documents/{id}` |
| POST | `/knowledge/ask` |

### Agents

| Method | Path |
| --- | --- |
| GET/POST | `/agents` |
| GET/PATCH/DELETE | `/agents/{id}` |
| POST | `/agents/{id}/run` |

### Account

| Method | Path |
| --- | --- |
| GET/PATCH | `/account` |
| POST | `/account/password` |
| GET/PATCH | `/account/preferences` |
| GET | `/account/sessions` |
| DELETE | `/account/sessions/{id}` |
| POST | `/account/sessions/revoke-others` |
| GET | `/account/export` |
| DELETE | `/account` |

### Administration

| Method | Path |
| --- | --- |
| GET | `/admin/users` |
| PATCH | `/admin/users/{id}` |
| GET | `/admin/invitations` |
| POST | `/admin/invitations` |
| DELETE | `/admin/invitations/{id}` |
| GET | `/admin/usage` |

All errors include a safe `detail` value. Validation errors are sanitized and
include a `request_id` header on responses.
