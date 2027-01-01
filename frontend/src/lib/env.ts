/** Centralized public frontend configuration (non-secret values only). */

const defaultApiBaseUrl =
  process.env.NODE_ENV === "production" ? "/api/v1" : "http://localhost:8000/api/v1";

export const env = {
  appName: process.env.NEXT_PUBLIC_APP_NAME?.trim() || "Acadly",
  appUrl: process.env.NEXT_PUBLIC_APP_URL?.trim() || "http://localhost:3000",
  apiBaseUrl: (process.env.NEXT_PUBLIC_API_BASE_URL?.trim() || defaultApiBaseUrl).replace(
    /\/+$/,
    ""
  ),
} as const;
