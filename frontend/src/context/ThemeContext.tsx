import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

export type ThemePreference = "light" | "dark" | "system";
export type ResolvedTheme = "light" | "dark";

export const THEME_STORAGE_KEY = "diaprevent-theme";

interface ThemeContextValue {
  theme: ThemePreference;
  resolvedTheme: ResolvedTheme;
  setTheme: (next: ThemePreference) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function isValidThemePreference(value: unknown): value is ThemePreference {
  return value === "light" || value === "dark" || value === "system";
}

export function getStoredThemePreference(): ThemePreference {
  if (typeof window === "undefined") {
    return "system";
  }
  try {
    const raw = window.localStorage.getItem(THEME_STORAGE_KEY);
    return isValidThemePreference(raw) ? raw : "system";
  } catch {
    return "system";
  }
}

export function getSystemResolvedTheme(): ResolvedTheme {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return "light";
  }
  try {
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  } catch {
    return "light";
  }
}

export function resolveTheme(preference: ThemePreference, systemTheme: ResolvedTheme): ResolvedTheme {
  return preference === "system" ? systemTheme : preference;
}

export function applyDocumentTheme(preference: ThemePreference, resolved: ResolvedTheme): void {
  if (typeof document === "undefined") {
    return;
  }
  const root = document.documentElement;
  if (resolved === "dark") {
    root.classList.add("dark");
  } else {
    root.classList.remove("dark");
  }
  root.dataset.theme = resolved;
  root.dataset.themePreference = preference;
  root.style.colorScheme = resolved;
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<ThemePreference>(() => getStoredThemePreference());
  const [systemTheme, setSystemTheme] = useState<ResolvedTheme>(() => getSystemResolvedTheme());

  const resolvedTheme = resolveTheme(theme, systemTheme);

  // Sync root document class/attributes whenever resolved preference changes.
  useEffect(() => {
    applyDocumentTheme(theme, resolvedTheme);
  }, [theme, resolvedTheme]);

  // React cleanly to live OS prefers-color-scheme changes and cross-tab localStorage updates.
  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }

    const cleanups: Array<() => void> = [];

    if (typeof window.matchMedia === "function") {
      const mql = window.matchMedia("(prefers-color-scheme: dark)");
      setSystemTheme(mql.matches ? "dark" : "light");

      const handleMediaChange = (event: MediaQueryListEvent) => {
        setSystemTheme(event.matches ? "dark" : "light");
      };

      if (typeof mql.addEventListener === "function") {
        mql.addEventListener("change", handleMediaChange);
        cleanups.push(() => mql.removeEventListener("change", handleMediaChange));
      } else if (typeof mql.addListener === "function") {
        mql.addListener(handleMediaChange);
        cleanups.push(() => mql.removeListener(handleMediaChange));
      }
    }

    const handleStorage = (event: StorageEvent) => {
      if (event.key === THEME_STORAGE_KEY) {
        setThemeState(isValidThemePreference(event.newValue) ? event.newValue : "system");
      }
    };
    window.addEventListener("storage", handleStorage);
    cleanups.push(() => window.removeEventListener("storage", handleStorage));

    return () => {
      cleanups.forEach((fn) => fn());
    };
  }, []);

  const setTheme = useCallback((next: ThemePreference) => {
    setThemeState(next);
    const currentSys = getSystemResolvedTheme();
    setSystemTheme(currentSys);
    const nextResolved = resolveTheme(next, currentSys);
    applyDocumentTheme(next, nextResolved);
    if (typeof window !== "undefined") {
      try {
        window.localStorage.setItem(THEME_STORAGE_KEY, next);
      } catch {
        // Ignore storage quota / privacy mode restrictions cleanly.
      }
    }
  }, []);

  const value = useMemo<ThemeContextValue>(
    () => ({
      theme,
      resolvedTheme,
      setTheme,
    }),
    [theme, resolvedTheme, setTheme]
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext);
  const [fallbackTheme, setFallbackTheme] = useState<ThemePreference>(() => getStoredThemePreference());

  if (ctx) {
    return ctx;
  }

  // Graceful standalone fallback for isolated component tests rendered outside <ThemeProvider>.
  const systemTheme = getSystemResolvedTheme();
  const resolved = resolveTheme(fallbackTheme, systemTheme);
  return {
    theme: fallbackTheme,
    resolvedTheme: resolved,
    setTheme: (next: ThemePreference) => {
      setFallbackTheme(next);
      const nextResolved = resolveTheme(next, getSystemResolvedTheme());
      applyDocumentTheme(next, nextResolved);
      if (typeof window !== "undefined") {
        try {
          window.localStorage.setItem(THEME_STORAGE_KEY, next);
        } catch {
          // Ignore storage restrictions cleanly.
        }
      }
    },
  };
}
