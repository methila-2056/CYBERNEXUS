import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { api, getAccessToken, setAccessToken } from "@/lib/api";
import type { AuthState } from "@/types";

interface AuthContextValue {
  state: AuthState;
  login: (identifier: string, password: string) => Promise<void>;
  logout: () => void;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: "loading" });

  const refreshProfile = useCallback(async () => {
    if (!getAccessToken()) {
      setState({ status: "anonymous" });
      return;
    }
    try {
      const user = await api.me();
      setState({ status: "authenticated", user });
    } catch {
      // Expired or invalid token: clear it and treat as signed out.
      setAccessToken(null);
      setState({ status: "anonymous" });
    }
  }, []);

  useEffect(() => {
    void refreshProfile();
  }, [refreshProfile]);

  const login = useCallback(
    async (identifier: string, password: string) => {
      const token = await api.login({ identifier, password });
      setAccessToken(token.access_token);
      await refreshProfile();
    },
    [refreshProfile],
  );

  const logout = useCallback(() => {
    setAccessToken(null);
    setState({ status: "anonymous" });
  }, []);

  const value = useMemo(
    () => ({ state, login, logout, refreshProfile }),
    [state, login, logout, refreshProfile],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within an AuthProvider");
  return ctx;
}