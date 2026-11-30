# AI UNIVERSE — Frontend

The AI UNIVERSE frontend is a Next.js application that provides the platform dashboard and the starting point for its AI workspace modules.

## Requirements

- Node.js LTS
- npm

## Install dependencies

```powershell
npm ci
```

## Development server

```powershell
npm run dev
```

Open `http://localhost:3000`.

## Backend connection

The dashboard and the `/chat` workspace share one configurable API base URL.
Copy `.env.example` to `.env.local` and adjust it if the backend runs elsewhere:

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8010/api
```

The default is `http://127.0.0.1:8010/api`. Values prefixed with `NEXT_PUBLIC_`
are inlined at build time, so set them before running `npm run build`.

Start the backend separately from the `backend` directory. If the backend is
not running, the dashboard reports the connection as offline.

## Available scripts

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the local development server |
| `npm run lint` | Run ESLint |
| `npm run typecheck` | Generate route types and run TypeScript checks |
| `npm run build` | Create a production build |
| `npm run start` | Start the production server |

## Current scope

The dashboard links to the `/chat` workspace, which compares responses from the
selected providers and displays live provider lifecycle status. Most other
workspace modules remain interface placeholders. The backend currently exposes a
mock provider; no real cloud AI provider is connected.

Provider integrations must be reviewed for official API access, terms, age and regional requirements before being enabled.

## Technology

- Next.js App Router
- React
- TypeScript
- Tailwind CSS