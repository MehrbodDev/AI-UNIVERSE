"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { apiFetch } from "@/lib/api";
import type {
  AuthResponse,
  Preferences,
  RegistrationResponse,
  UserPublic,
} from "@/lib/types";

interface RegisterPayload {
  email: string;
  password: string;
  display_name?: string | null;
  date_of_birth: string;
  accept_terms: boolean;
  age_attestation: boolean;
}

interface AuthContextValue {
  user: UserPublic | null;
  loading: boolean;
  refresh: () => Promise<void>;
  login: (email: string, password: string) => Promise<UserPublic>;
  register: (payload: RegisterPayload) => Promise<RegistrationResponse>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserPublic | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);

    try {
      const current = await apiFetch<UserPublic>("/auth/me");
      setUser(current);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    const clearSession = () => setUser(null);

    window.addEventListener("aiu:unauthorized", clearSession);

    return () => {
      window.removeEventListener("aiu:unauthorized", clearSession);
    };
  }, []);

  useEffect(() => {
    if (!user) {
      return;
    }

    let cancelled = false;

    apiFetch<Preferences>("/account/preferences")
      .then((preferences) => {
        if (cancelled) {
          return;
        }

        const prefersDark = window.matchMedia(
          "(prefers-color-scheme: dark)",
        ).matches;
        document.documentElement.style.colorScheme =
          preferences.theme === "system"
            ? prefersDark
              ? "dark"
              : "light"
            : preferences.theme === "light"
              ? "light"
              : "dark";
        document.documentElement.style.scrollBehavior =
          preferences.reduce_motion ? "auto" : "smooth";
      })
      .catch(() => {
        // Preferences are non-critical for authentication.
      });

    return () => {
      cancelled = true;
    };
  }, [user]);

  const login = useCallback(
    async (email: string, password: string) => {
      const data = await apiFetch<AuthResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });

      setUser(data.user);
      return data.user;
    },
    [],
  );

  const register = useCallback(async (payload: RegisterPayload) => {
    const data = await apiFetch<RegistrationResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    // Registration intentionally does not create an authenticated session.
    return data;
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
      setUser(null);
    } catch {
      // Keep local auth state when the server did not confirm logout.
    }
  }, []);

  const value = useMemo(
    () => ({ user, loading, refresh, login, register, logout }),
    [user, loading, refresh, login, register, logout],
  );

  return (
    <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);

  if (context === null) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }

  return context;
}
