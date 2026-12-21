import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  ClipboardList,
  LogOut,
  MessageSquareHeart,
  Settings,
  ShieldAlert,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import type { Pathway } from "../types/api";
import { ThemeToggle } from "./ThemeToggle";

const PATHWAY_BADGE: Record<Pathway, { label: string; tone: string }> = {
  adult_assessment: {
    label: "Adult Assessment Pathway",
    tone: "bg-brand-100 text-brand-800 border-brand-200 dark:bg-brand-950/70 dark:text-brand-200 dark:border-brand-800/80",
  },
  status_clarification_educational: {
    label: "Status Clarification Pathway",
    tone: "bg-amber-100 text-amber-900 border-amber-200 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-800/80",
  },
  prediabetes_support: {
    label: "Prediabetes Support Pathway",
    tone: "bg-sky-100 text-sky-900 border-sky-200 dark:bg-sky-950/60 dark:text-sky-200 dark:border-sky-800/80",
  },
  diagnosed_support: {
    label: "Diagnosed Care Support Pathway",
    tone: "bg-indigo-100 text-indigo-900 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-200 dark:border-indigo-800/80",
  },
  pediatric_blocked: {
    label: "Youth (<18) Educational Pathway",
    tone: "bg-rose-100 text-rose-900 border-rose-200 dark:bg-rose-950/60 dark:text-rose-200 dark:border-rose-800/80",
  },
};

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, profile, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/auth");
  };

  const pathwayInfo = user ? PATHWAY_BADGE[user.pathway] : null;
  const navItems = [
    { to: "/dashboard", label: "Dashboard", icon: Activity },
    { to: "/assessment/new", label: "Research Check", icon: ClipboardList },
    { to: "/coach", label: "AI Health Coach", icon: MessageSquareHeart },
    { to: "/settings", label: "Profile & Privacy", icon: Settings },
  ];

  return (
    <div className="dp-canvas min-h-screen flex flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-brand-700 focus:px-3.5 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-md"
      >
        Skip to main content
      </a>

      <header className="dp-header sticky top-0 z-30 border-b backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-3 gap-y-2 px-3 py-2.5 sm:flex-nowrap sm:gap-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-2.5">
            <NavLink
              to="/dashboard"
              className="flex shrink-0 items-center gap-2 font-semibold tracking-tight text-slate-900 dark:text-slate-100"
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand-600 text-sm font-bold text-white shadow-sm sm:h-9 sm:w-9">
                D
              </span>
              <div className="min-w-0">
                <span className="block truncate text-sm font-bold text-slate-900 dark:text-slate-100 sm:text-lg">
                  DiaPrevent
                </span>
                <span className="hidden sm:block text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  Preventive Health &amp; Research Literacy
                </span>
              </div>
            </NavLink>
            {pathwayInfo && (
              <span
                className={`hidden lg:inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${pathwayInfo.tone}`}
              >
                {pathwayInfo.label}
              </span>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-1.5 sm:order-3">
            <ThemeToggle variant="compact" />
            <button
              type="button"
              onClick={handleLogout}
              aria-label="Sign Out"
              className="inline-flex min-h-[36px] min-w-[36px] items-center justify-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-sm font-medium text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800 sm:min-h-[40px] sm:min-w-[40px] sm:py-2"
              title={profile?.email ? `Sign out (${profile.email})` : "Sign out"}
            >
              <LogOut className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="hidden xl:inline">Sign Out</span>
            </button>
          </div>

          <nav
            className="order-3 flex w-full items-center justify-between gap-1 border-t border-slate-200/80 pt-2 dark:border-slate-800 sm:order-2 sm:w-auto sm:justify-start sm:gap-1.5 sm:border-t-0 sm:pt-0"
            aria-label="Primary Navigation"
          >
            {navItems.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                aria-label={label}
                title={label}
                className={({ isActive }) =>
                  `inline-flex min-h-[40px] min-w-[40px] items-center justify-center gap-1.5 rounded-lg px-2.5 py-2 text-sm font-medium transition ${
                    isActive
                      ? "bg-brand-50 text-brand-800 ring-1 ring-inset ring-brand-200 dark:bg-brand-950/60 dark:text-brand-200 dark:ring-brand-800"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="hidden lg:inline">{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="border-t border-amber-200/80 bg-amber-50/90 px-3 py-1.5 text-xs text-amber-950 dark:border-amber-800/70 dark:bg-amber-950/40 dark:text-amber-100 sm:px-6">
          <div className="mx-auto flex max-w-6xl items-start gap-2 sm:items-center">
            <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700 dark:text-amber-300 sm:mt-0" aria-hidden="true" />
            <span>
              <strong>Research &amp; Education Notice:</strong> Experimental adult CDC BRFSS 2014 survey software only — not a medical diagnosis, personal percentage risk score, or future-onset forecast.
            </span>
          </div>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 outline-none sm:px-6">
        {children}
      </main>

      <footer className="border-t border-slate-200 bg-white px-4 py-4 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 sm:px-6">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <span>DiaPrevent &bull; Research Model: XGBoost Primary C (BRFSS 2014 Adults)</span>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <NavLink to="/dashboard" className="font-medium text-brand-700 hover:underline dark:text-brand-300">
              Dashboard
            </NavLink>
            <NavLink to="/settings" className="font-medium text-brand-700 hover:underline dark:text-brand-300">
              Consents &amp; Privacy
            </NavLink>
            <span className="text-slate-500 dark:text-slate-400">
              For diagnosis or urgent symptoms, consult a qualified healthcare professional.
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}
