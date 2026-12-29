export type ApiErrorKind = "network" | "timeout" | "http" | "parse";

export interface ApiErrorPayload {
  error_code?: string;
  message?: string;
  request_id?: string;
}

export class ApiClientError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly code: string;
  readonly requestId?: string;

  constructor(options: {
    message: string;
    kind: ApiErrorKind;
    status?: number | null;
    code?: string;
    requestId?: string;
  }) {
    super(options.message);
    this.name = "ApiClientError";
    this.kind = options.kind;
    this.status = options.status ?? null;
    this.code = options.code ?? options.kind.toUpperCase();
    this.requestId = options.requestId;
  }
}

export interface RequestOptions extends Omit<RequestInit, "headers"> {
  baseUrl?: string;
  timeoutMs?: number;
  headers?: Record<string, string>;
}

const DEFAULT_TIMEOUT_MS = 6000;
const CSRF_COOKIE_NAME = "acadly_csrf_token";
const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

/** Read a non-HttpOnly cookie safely on the client (used strictly for CSRF double-submit). */
export function getCookieValue(name: string): string | null {
  if (typeof document === "undefined") return null;
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = document.cookie.match(new RegExp(`(?:^|;\\s*)${escaped}=([^;]*)`));
  return match?.[1] ? decodeURIComponent(match[1]) : null;
}

/**
 * Centralized typed HTTP client for communicating with the FastAPI backend.
 * Uses HttpOnly cookie credentials (never localStorage) and attaches X-CSRF-Token on mutations.
 */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const baseUrl = (
    options.baseUrl ??
    process.env.NEXT_PUBLIC_API_BASE_URL ??
    "http://localhost:8000/api/v1"
  ).replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${baseUrl}${normalizedPath}`;

  const method = (options.method ?? "GET").toUpperCase();
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...options.headers,
  };

  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers["Content-Type"]
  ) {
    headers["Content-Type"] = "application/json";
  }

  if (UNSAFE_METHODS.has(method) && !headers["X-CSRF-Token"]) {
    const csrf = getCookieValue(CSRF_COOKIE_NAME);
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }
  }

  const controller = new AbortController();
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      method,
      headers,
      credentials: options.credentials ?? "include",
      signal: options.signal ?? controller.signal,
      cache: options.cache ?? "no-store",
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiClientError({
        kind: "timeout",
        code: "REQUEST_TIMEOUT",
        message: "The backend did not respond in time.",
      });
    }
    throw new ApiClientError({
      kind: "network",
      code: "BACKEND_UNAVAILABLE",
      message: "Unable to reach the backend API. Confirm the server is running and CORS is allowed.",
    });
  } finally {
    clearTimeout(timeoutId);
  }

  if (!response.ok) {
    let payload: ApiErrorPayload | null = null;
    try {
      payload = (await response.json()) as ApiErrorPayload;
    } catch {
      payload = null;
    }

    throw new ApiClientError({
      kind: "http",
      status: response.status,
      code: payload?.error_code ?? `HTTP_${response.status}`,
      message: payload?.message ?? `Request failed with status ${response.status}.`,
      requestId: payload?.request_id,
    });
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiClientError({
      kind: "parse",
      status: response.status,
      code: "INVALID_JSON",
      message: "Received an invalid JSON response from the backend API.",
    });
  }
}
