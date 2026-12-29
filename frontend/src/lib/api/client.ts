export type ApiErrorKind =
  | "network"
  | "timeout"
  | "http"
  | "parse";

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

/**
 * Centralized typed HTTP client for communicating with the FastAPI backend.
 * Normalizes network errors, timeouts, and backend error envelopes.
 */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const baseUrl = (options.baseUrl ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1").replace(
    /\/+$/,
    ""
  );
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${baseUrl}${normalizedPath}`;

  const controller = new AbortController();
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      headers: {
        Accept: "application/json",
        ...options.headers,
      },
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
