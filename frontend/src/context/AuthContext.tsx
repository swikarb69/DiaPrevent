import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { apiRequest, ApiRequestError } from "../api/client";
import type { AuthResponse, CareStatus, ConsentType, ProfileResponse, UserSummary } from "../types/api";

export interface RegisterInput {
  email: string;
  password: string;
  display_name?: string | null;
  is_adult_attested: boolean;
  diabetes_care_status: CareStatus;
  consents: Array<{
    consent_type: ConsentType;
    policy_version: string;
    accepted: boolean;
  }>;
}

interface AuthContextValue {
  accessToken: string | null;
  user: UserSummary | null;
  profile: ProfileResponse | null;
  initializing: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: RegisterInput) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<ProfileResponse | null>;
  authorizedRequest: <T>(
    path: string,
    opts?: { method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE"; body?: unknown }
  ) => Promise<T>;
  clearSession: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  // Store access token strictly in memory — never in localStorage or sessionStorage.
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserSummary | null>(null);
  const [profile, setProfile] = useState<ProfileResponse | null>(null);
  const [initializing, setInitializing] = useState(true);
  const refreshInFlight = useRef<Promise<string | null> | null>(null);

  const clearSession = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    setProfile(null);
  }, []);

  const refreshAccessToken = useCallback(async (): Promise<string | null> => {
    if (refreshInFlight.current) {
      return refreshInFlight.current;
    }
    const promise = (async () => {
      try {
        const res = await apiRequest<AuthResponse>("/auth/refresh", {
          method: "POST",
          retryOn401: false,
        });
        setAccessToken(res.access_token);
        setUser(res.user);
        return res.access_token;
      } catch {
        clearSession();
        return null;
      } finally {
        refreshInFlight.current = null;
      }
    })();
    refreshInFlight.current = promise;
    return promise;
  }, [clearSession]);

  const loadProfileWithToken = useCallback(
    async (tok: string): Promise<ProfileResponse | null> => {
      try {
        const p = await apiRequest<ProfileResponse>("/profile", {
          token: tok,
          onRefreshToken: refreshAccessToken,
        });
        setProfile(p);
        setUser({
          id: p.user_id,
          email: p.email,
          is_adult: p.is_adult,
          diabetes_care_status: p.diabetes_care_status,
          pathway: p.pathway,
        });
        return p;
      } catch (err) {
        if (err instanceof ApiRequestError && err.status === 401) {
          clearSession();
        }
        return null;
      }
    },
    [clearSession, refreshAccessToken]
  );

  useEffect(() => {
    let active = true;
    (async () => {
      const tok = await refreshAccessToken();
      if (active && tok) {
        await loadProfileWithToken(tok);
      }
      if (active) {
        setInitializing(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [loadProfileWithToken, refreshAccessToken]);

  const authorizedRequest = useCallback(
    async <T,>(
      path: string,
      opts: { method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE"; body?: unknown } = {}
    ): Promise<T> => {
      const tokenToUse = accessToken ?? (await refreshAccessToken());
      if (!tokenToUse) {
        throw new ApiRequestError(401, "UNAUTHORIZED", "Session has expired. Please sign in.");
      }
      return apiRequest<T>(path, {
        ...opts,
        token: tokenToUse,
        onRefreshToken: refreshAccessToken,
      });
    },
    [accessToken, refreshAccessToken]
  );

  const refreshProfile = useCallback(async (): Promise<ProfileResponse | null> => {
    const tokenToUse = accessToken ?? (await refreshAccessToken());
    if (!tokenToUse) {
      return null;
    }
    return loadProfileWithToken(tokenToUse);
  }, [accessToken, loadProfileWithToken, refreshAccessToken]);

  const login = useCallback(
    async (email: string, password: string): Promise<void> => {
      const res = await apiRequest<AuthResponse>("/auth/login", {
        method: "POST",
        body: { email, password },
        retryOn401: false,
      });
      setAccessToken(res.access_token);
      setUser(res.user);
      await loadProfileWithToken(res.access_token);
    },
    [loadProfileWithToken]
  );

  const register = useCallback(
    async (payload: RegisterInput): Promise<void> => {
      const res = await apiRequest<AuthResponse>("/auth/register", {
        method: "POST",
        body: payload,
        retryOn401: false,
      });
      setAccessToken(res.access_token);
      setUser(res.user);
      await loadProfileWithToken(res.access_token);
    },
    [loadProfileWithToken]
  );

  const logout = useCallback(async (): Promise<void> => {
    try {
      await apiRequest<void>("/auth/logout", {
        method: "POST",
        token: accessToken,
        retryOn401: false,
      });
    } catch {
      // Idempotent logout: always clear client memory state.
    } finally {
      clearSession();
    }
  }, [accessToken, clearSession]);

  return (
    <AuthContext.Provider
      value={{
        accessToken,
        user,
        profile,
        initializing,
        login,
        register,
        logout,
        refreshProfile,
        authorizedRequest,
        clearSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
