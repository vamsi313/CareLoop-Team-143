import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, clearTokens, getAccessToken, setTokens } from "@/api/client";

export interface AuthUser {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: "student" | "mentor" | "counsellor" | "financial_aid" | "hostel_warden" | "admin";
  hostel_scope: string | null;
  department_scope: string | null;
  is_counsellor_lead: boolean;
  student_id: number | null;
  student_code: string | null;
  consent_active: boolean | null;
  onboarding_completed: boolean | null;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const refreshUser = useCallback(async () => {
    if (!getAccessToken()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiFetch<AuthUser>("/auth/me");
      setUser(me);
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const login = async (username: string, password: string): Promise<AuthUser> => {
    const res = await apiFetch<{
      access_token: string;
      refresh_token: string;
      user: AuthUser;
    }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    setTokens(res.access_token, res.refresh_token);
    setUser(res.user);
    return res.user;
  };

  const logout = async () => {
    try {
      if (getAccessToken()) {
        await apiFetch("/auth/logout", { method: "POST" });
      }
    } catch {
      // ignore errors on logout
    }
    clearTokens();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
