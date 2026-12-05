const DEFAULT_API_BASE_URL = "http://127.0.0.1:8010/api/v1";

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

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;
  requestId: string | null;

  constructor(
    message: string,
    status: number,
    code = "request_failed",
    details: unknown = null,
    requestId: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

function readCookie(name: string): string | null {
  if (typeof document === "undefined") {
    return null;
  }

  const prefix = `${name}=`;
  const entry = document.cookie
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith(prefix));

  return entry ? decodeURIComponent(entry.slice(prefix.length)) : null;
}

function readCsrfCookie(): string | null {
  return readCookie("aiu_csrf") ?? readCookie("__Host-aiu_csrf");
}

function parseErrorPayload(
  payload: unknown,
): { message: string; code: string; details: unknown } {
  if (typeof payload === "object" && payload !== null) {
    const record = payload as Record<string, unknown>;

    if (typeof record.error === "object" && record.error !== null) {
      const error = record.error as Record<string, unknown>;

      return {
        message:
          typeof error.message === "string"
            ? error.message
            : "Request failed.",
        code:
          typeof error.code === "string"
            ? error.code
            : "request_failed",
        details: error.details ?? record.detail ?? null,
      };
    }

    if (Array.isArray(record.detail)) {
      const messages = record.detail
        .map((item) => {
          if (typeof item !== "object" || item === null) {
            return null;
          }

          const entry = item as Record<string, unknown>;
          const location = Array.isArray(entry.loc)
            ? entry.loc
                .filter((part) => typeof part === "string")
                .join(".")
            : "";
          const message =
            typeof entry.msg === "string" ? entry.msg : "Invalid value";

          return location ? `${location}: ${message}` : message;
        })
        .filter((message): message is string => Boolean(message));

      if (messages.length > 0) {
        return {
          message: messages.join("; "),
          code: "validation_failed",
          details: record.detail,
        };
      }
    }

    if (typeof record.detail === "string") {
      return {
        message: record.detail,
        code: "request_failed",
        details: null,
      };
    }
  }

  return {
    message: "Request failed.",
    code: "request_failed",
    details: payload,
  };
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  const isFormData =
    typeof FormData !== "undefined" && init.body instanceof FormData;

  if (init.body !== undefined && !isFormData && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrfToken = readCsrfCookie();

    if (csrfToken) {
      headers.set("X-CSRF-Token", csrfToken);
    }
  }

  const response = await fetch(apiUrl(path), {
    ...init,
    method,
    headers,
    credentials: "include",
    cache: "no-store",
  });

  const requestId = response.headers.get("x-request-id");

  if (
    response.status === 401 &&
    typeof window !== "undefined" &&
    !path.startsWith("/auth/login")
  ) {
    window.dispatchEvent(new Event("aiu:unauthorized"));
  }

  if (!response.ok) {
    let payload: unknown = null;

    try {
      payload = await response.json();
    } catch {
      // Non-JSON error responses are handled below.
    }

    const parsed = parseErrorPayload(payload);

    throw new ApiError(
      parsed.message,
      response.status,
      parsed.code,
      parsed.details,
      requestId,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function apiDownload(
  path: string,
  filename: string,
): Promise<void> {
  const csrfToken = readCsrfCookie();
  const headers = new Headers();

  if (csrfToken) {
    headers.set("X-CSRF-Token", csrfToken);
  }

  const response = await fetch(apiUrl(path), {
    headers,
    credentials: "include",
    cache: "no-store",
  });

  if (!response.ok) {
    throw new ApiError("Download failed.", response.status);
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
