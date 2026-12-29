/** Centralized public frontend configuration (non-secret values only). */

export const env = {
  appName: process.env.NEXT_PUBLIC_APP_NAME?.trim() || "Acadly",
  appUrl: process.env.NEXT_PUBLIC_APP_URL?.trim() || "http://localhost:3000",
  apiBaseUrl: (
    process.env.NEXT_PUBLIC_API_BASE_URL?.trim() || "http://localhost:8000/api/v1"
  ).replace(/\/+$/, ""),
} as const;
