# AI UNIVERSE — Frontend

Next.js 16 App Router application for the AI UNIVERSE multi-provider workspace.

## Requirements

- Node.js 22+
- npm

## Setup

```bash
npm ci
cp .env.example .env.local
npm run dev
```

Open `http://127.0.0.1:3000`.

## Backend connection

All requests use one configurable base URL:

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8010/api/v1
```

The value is inlined at build time, so set it before `npm run build`. The
backend must allow the frontend origin in `CORS_ORIGINS`.

## Routes

| Route | Purpose |
| --- | --- |
| `/` | Live dashboard and workspace navigation |
| `/chat` | Persistent multi-provider conversations |
| `/arena` | Side-by-side provider comparison |
| `/research` | Research sessions with source honesty prompts |
| `/classroom` | Tutoring and study sessions |
| `/code-studio` | Code explanation and review (no execution) |
| `/knowledge` | Text document upload, search, and grounded questions |
| `/creative` | Text-based creative sessions |
| `/agents` | Controlled agent configuration and runs |
| `/settings` | Preferences, retention, privacy, limits |
| `/account` | Profile, sessions, password, export, deletion |
| `/login`, `/register` | Authentication |
| `/forgot-password`, `/verify-email` | Token flows |
| `/invite` | Controlled-beta invitation acceptance |
| `/admin` | Admin invitations, users, and usage |

## Scripts

| Command | Purpose |
| --- | --- |
| `npm run dev` | Development server |
| `npm run lint` | ESLint |
| `npm run typecheck` | Generate route types and run `tsc --noEmit` |
| `npm run build` | Production build |
| `npm run start` | Production server |
| `npm run test:e2e` | Playwright Chromium journeys |

## Implementation notes

- `src/components/AuthProvider.tsx` restores the session from `/api/v1/auth/me`.
- `src/lib/api.ts` adds the CSRF header from the `aiu_csrf` cookie for
  state-changing requests and sanitizes API errors.
- `src/components/AppShell.tsx` gates protected routes and provides responsive
  navigation.
- `src/components/ConversationWorkspace.tsx` powers Chat, Arena, Research,
  Classroom, Code Studio, and Creative Studio.
- Agent execution and document uploads are functional but intentionally
  tool-free; the frontend never claims server code execution.
- Provider status is shown honestly from the backend. Only registered,
  available, lifecycle-ready providers can be selected; unavailable and planned
  providers remain visible but disabled with their reason.

## Verification

```bash
npm run typecheck
npm run lint
npm run build
npx playwright install --with-deps chromium
E2E_BACKEND_PYTHON=python npm run test:e2e
```
