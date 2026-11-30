const DEFAULT_API_BASE_URL = "http://127.0.0.1:8010/api";

function normalizeBaseUrl(value: string): string {
  return value.trim().replace(/\/+$/, "");
}

/**
 * Shared backend API base URL.
 *
 * Set NEXT_PUBLIC_API_BASE_URL in frontend/.env.local to point at a
 * different backend. Public environment variables are inlined at build
 * time, so the value must be present when the frontend is built.
 */
export const API_BASE_URL = normalizeBaseUrl(
  process.env.NEXT_PUBLIC_API_BASE_URL?.trim() || DEFAULT_API_BASE_URL,
);

export function apiUrl(path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;

  return `${API_BASE_URL}${normalizedPath}`;
}
