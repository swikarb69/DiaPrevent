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

const PATHWAY_BADGE: Record<Pathway, { label: string; tone: string }> = {
  adult_assessment: {
    label: "Adult Assessment Pathway",
    tone: "bg-brand-100 text-brand-800 border-brand-200",
  },
  status_clarification_educational: {
    label: "Status Clarification Pathway",
    tone: "bg-amber-100 text-amber-900 border-amber-200",
  },
  prediabetes_support: {
    label: "Prediabetes Support Pathway",
    tone: "bg-sky-100 text-sky-900 border-sky-200",
  },
  diagnosed_support: {
    label: "Diagnosed Care Support Pathway",
    tone: "bg-indigo-100 text-indigo-900 border-indigo-200",
  },
  pediatric_blocked: {
    label: "Youth (<18) Educational Pathway",
    tone: "bg-rose-100 text-rose-900 border-rose-200",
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
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <NavLink to="/dashboard" className="flex items-center gap-2.5 font-semibold tracking-tight text-slate-900">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white shadow-sm">
                D
              </span>
              <div>
                <span className="text-lg font-bold text-slate-900">DiaPrevent</span>
                <span className="hidden sm:block text-[11px] font-medium text-slate-500">
                  Preventive Health &amp; Research Literacy
                </span>
              </div>
            </NavLink>
            {pathwayInfo && (
              <span
                className={`hidden md:inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${pathwayInfo.tone}`}
              >
                {pathwayInfo.label}
              </span>
            )}
          </div>

          <nav className="flex items-center gap-1 sm:gap-2" aria-label="Primary Navigation">
            {navItems.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                aria-label={label}
                title={label}
                className={({ isActive }) =>
                  `inline-flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-sm font-medium transition ${
                    isActive
                      ? "bg-brand-50 text-brand-700"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`
                }
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                <span className="hidden sm:inline">{label}</span>
              </NavLink>
            ))}
            <button
              type="button"
              onClick={handleLogout}
              aria-label="Sign Out"
              className="ml-1 inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
              title={profile?.email ?? "Sign out"}
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span className="hidden md:inline">Sign Out</span>
            </button>
          </nav>
        </div>

        <div className="border-t border-amber-200/80 bg-amber-50/90 px-4 py-1.5 text-xs text-amber-950">
          <div className="mx-auto flex max-w-6xl items-center gap-2">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-amber-700" aria-hidden="true" />
            <span>
              <strong>Research &amp; Education Notice:</strong> Experimental adult CDC BRFSS 2014 survey software only — not a medical diagnosis, personal percentage risk score, or future-onset forecast.
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6">{children}</main>

      <footer className="border-t border-slate-200 bg-white px-4 py-4 text-xs text-slate-500">
        <div className="mx-auto flex max-w-6xl flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
          <span>DiaPrevent Core MVP &bull; Experimental Model: XGBoost Primary C (BRFSS 2014 Adults)</span>
          <span>For urgent symptoms or diagnosis, consult a qualified healthcare professional or emergency services.</span>
        </div>
      </footer>
    </div>
  );
}
