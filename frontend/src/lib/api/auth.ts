import { apiRequest } from "@/lib/api/client";
import { env } from "@/lib/env";

export type UserRole = "CLIENT" | "VENDOR" | "ADMIN";
export type PublicRole = "CLIENT" | "VENDOR";

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  roles: UserRole[];
  is_active: boolean;
  is_email_verified: boolean;
  onboarding_completed: boolean;
  created_at: string;
}

export interface AuthSuccessResponse {
  message: string;
  user: UserSummary;
  requires_onboarding: boolean;
}

export interface AuthMessageResponse {
  message: string;
}

export interface RolePortalResponse {
  portal: UserRole;
  message: string;
  user: UserSummary;
}

export const authApi = {
  register(payload: { full_name: string; email: string; password: string; role: PublicRole }) {
    return apiRequest<AuthSuccessResponse>("/auth/register", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  login(payload: { email: string; password: string }) {
    return apiRequest<AuthSuccessResponse>("/auth/login", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  logout() {
    return apiRequest<AuthMessageResponse>("/auth/logout", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
    });
  },
  refresh() {
    return apiRequest<AuthSuccessResponse>("/auth/refresh", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
    });
  },
  me() {
    return apiRequest<UserSummary>("/auth/me", {
      baseUrl: env.apiBaseUrl,
    });
  },
  verifyEmail(token: string) {
    return apiRequest<AuthMessageResponse>("/auth/verify-email", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify({ token }),
    });
  },
  resendVerification(email: string) {
    return apiRequest<AuthMessageResponse>("/auth/resend-verification", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },
  forgotPassword(email: string) {
    return apiRequest<AuthMessageResponse>("/auth/forgot-password", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },
  resetPassword(token: string, newPassword: string) {
    return apiRequest<AuthMessageResponse>("/auth/reset-password", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify({ token, new_password: newPassword }),
    });
  },
  startGoogleOAuth() {
    return apiRequest<{ authorization_url: string }>("/auth/oauth/google/start", {
      baseUrl: env.apiBaseUrl,
    });
  },
  completeGoogleCallback(code: string, state: string) {
    return apiRequest<AuthSuccessResponse>("/auth/oauth/google/callback", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify({ code, state }),
    });
  },
  completeOAuthOnboarding(role: PublicRole) {
    return apiRequest<AuthSuccessResponse>("/auth/oauth/onboarding", {
      baseUrl: env.apiBaseUrl,
      method: "POST",
      body: JSON.stringify({ role }),
    });
  },
  checkPortalAccess(portal: "client" | "vendor" | "admin") {
    return apiRequest<RolePortalResponse>(`/${portal}/me`, {
      baseUrl: env.apiBaseUrl,
    });
  },
};

export function getHomePathForRoles(roles: UserRole[]): string {
  if (roles.includes("ADMIN")) return "/admin";
  if (roles.includes("VENDOR")) return "/vendor";
  if (roles.includes("CLIENT")) return "/client";
  return "/auth/callback?onboarding=1";
}
