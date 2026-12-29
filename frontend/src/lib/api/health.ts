import { apiRequest } from "@/lib/api/client";
import { env } from "@/lib/env";

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  database_configured: boolean;
  database_status: "not_configured" | "configured_not_checked";
}

export async function fetchBackendHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", {
    baseUrl: env.apiBaseUrl,
    signal,
    timeoutMs: 5000,
  });
}
