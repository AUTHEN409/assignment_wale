"use client";

import * as React from "react";

import { authApi, type UserSummary } from "@/lib/api/auth";
import { ApiClientError } from "@/lib/api/client";

interface AuthContextValue {
  user: UserSummary | null;
  loading: boolean;
  refreshUser: () => Promise<UserSummary | null>;
  setUser: (user: UserSummary | null) => void;
  logout: () => Promise<void>;
}

const AuthContext = React.createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<UserSummary | null>(null);
  const [loading, setLoading] = React.useState(true);

  const refreshUser = React.useCallback(async (): Promise<UserSummary | null> => {
    try {
      const profile = await authApi.me();
      setUser(profile);
      return profile;
    } catch (error) {
      if (error instanceof ApiClientError && error.status === 401) {
        // Attempt a single transparent refresh if refresh cookie is present.
        try {
          const refreshed = await authApi.refresh();
          setUser(refreshed.user);
          return refreshed.user;
        } catch {
          setUser(null);
          return null;
        }
      }
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const logout = React.useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      setUser(null);
    }
  }, []);

  const value = React.useMemo(
    () => ({ user, loading, refreshUser, setUser, logout }),
    [user, loading, refreshUser, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return ctx;
}
