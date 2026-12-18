import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiRequest, setAccessToken } from "../api/client";

export type RoleCode =
  | "ADMIN"
  | "TENDER_MANAGER"
  | "TECH_REVIEWER"
  | "DELIVERY_PM"
  | "COMMERCIAL_REVIEWER"
  | "MGMT_APPROVER";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  roles: RoleCode[];
  permissions: string[];
  is_active: boolean;
  last_login_at: string | null;
}

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  hasRole: (...roles: RoleCode[]) => boolean;
  hasPermission: (permission: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);

  const loadCurrentUser = useCallback(async () => {
    try {
      const refreshResp = await fetch("/api/v1/auth/refresh", {
        method: "POST",
        credentials: "include",
      });
      if (!refreshResp.ok) {
        setUser(null);
        return;
      }
      const tokenData = (await refreshResp.json()) as { access_token: string };
      setAccessToken(tokenData.access_token);
      const profile = await apiRequest<UserProfile>("/auth/me");
      setUser(profile);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCurrentUser();
  }, [loadCurrentUser]);

  const login = async (email: string, password: string): Promise<void> => {
    const tokenData = await apiRequest<{ access_token: string }>(
      "/auth/login",
      {
        method: "POST",
        body: JSON.stringify({ email, password }),
      },
      false
    );
    setAccessToken(tokenData.access_token);
    const profile = await apiRequest<UserProfile>("/auth/me");
    setUser(profile);
  };

  const logout = async (): Promise<void> => {
    try {
      await apiRequest("/auth/logout", { method: "POST" }, false);
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  };

  const hasRole = (...roles: RoleCode[]): boolean => {
    if (!user) return false;
    return roles.some((r) => user.roles.includes(r));
  };

  const hasPermission = (permission: string): boolean => {
    if (!user) return false;
    return user.permissions.includes(permission);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, hasRole, hasPermission }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
