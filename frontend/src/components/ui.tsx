import React from "react";
import { AlertCircle, CheckCircle2, Info, RefreshCw } from "lucide-react";

export function PageHeader({
  title,
  subtitle,
  icon,
  actions,
}: {
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  icon?: React.ReactNode;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200/80 pb-4 dark:border-slate-800">
      <div className="space-y-1">
        <h1 className="flex items-center gap-2.5 text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100 sm:text-[1.75rem]">
          {icon}
          <span>{title}</span>
        </h1>
        {subtitle && (
          <div className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">{subtitle}</div>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function StateNotice({
  tone,
  children,
  onRetry,
  retryLabel = "Retry",
}: {
  tone: "error" | "success" | "info";
  children: React.ReactNode;
  onRetry?: () => void;
  retryLabel?: string;
}) {
  const styles =
    tone === "error"
      ? "border-rose-200 bg-rose-50 text-rose-900 dark:border-rose-800/70 dark:bg-rose-950/40 dark:text-rose-100"
      : tone === "success"
        ? "border-brand-200 bg-brand-50 text-brand-900 dark:border-brand-800/70 dark:bg-brand-950/40 dark:text-brand-100"
        : "border-sky-200 bg-sky-50 text-sky-900 dark:border-sky-800/70 dark:bg-sky-950/40 dark:text-sky-100";

  const Icon = tone === "error" ? AlertCircle : tone === "success" ? CheckCircle2 : Info;

  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      aria-live={tone === "error" ? "assertive" : "polite"}
      className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3 text-sm ${styles}`}
    >
      <div className="flex items-start gap-2.5">
        <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div>{children}</div>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-current/25 bg-white/80 px-3 py-1 text-xs font-semibold hover:bg-white dark:bg-slate-900/70 dark:hover:bg-slate-900"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          {retryLabel}
        </button>
      )}
    </div>
  );
}

export function LoadingBlock({ label }: { label: string }) {
  return (
    <div role="status" aria-live="polite" className="dp-card space-y-3 p-6">
      <div className="flex items-center gap-2.5 text-sm font-medium text-slate-700 dark:text-slate-200">
        <RefreshCw className="h-4 w-4 animate-spin text-brand-600 dark:text-brand-400" aria-hidden="true" />
        <span>{label}</span>
      </div>
      <div className="grid gap-2 sm:grid-cols-3" aria-hidden="true">
        <div className="h-4 rounded bg-slate-100 dark:bg-slate-800" />
        <div className="h-4 rounded bg-slate-100 dark:bg-slate-800 sm:col-span-2" />
      </div>
    </div>
  );
}
