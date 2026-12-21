import { AlertTriangle, BookOpenCheck, CheckCircle2, Info, ShieldBan } from "lucide-react";
import { Link } from "react-router-dom";
import type { EligibilityStatus } from "../types/api";

export function PathwayBanner({ eligibility }: { eligibility: EligibilityStatus }) {
  if (eligibility.pathway === "adult_assessment" && eligibility.eligible_for_research_ml) {
    return (
      <div className="rounded-xl border border-brand-200 bg-brand-50/70 p-4 text-sm text-brand-950 dark:border-brand-800/70 dark:bg-brand-950/40 dark:text-brand-100">
        <div className="flex items-start gap-3">
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-brand-700 dark:text-brand-300" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-semibold">Adult Experimental Assessment Active</p>
            <p className="text-brand-900/90 dark:text-brand-200">{eligibility.pathway_guidance}</p>
          </div>
        </div>
      </div>
    );
  }

  if (eligibility.pathway === "adult_assessment" && !eligibility.eligible_for_research_ml) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950 dark:border-amber-700/70 dark:bg-amber-950/40 dark:text-amber-100">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700 dark:text-amber-300" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-semibold">Research ML Consent Needed Before Assessment</p>
              <p>{eligibility.block_message}</p>
            </div>
          </div>
          <Link
            to="/settings"
            className="shrink-0 rounded-lg bg-amber-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-800 dark:bg-amber-500 dark:text-slate-950 dark:hover:bg-amber-400"
          >
            Review Consents
          </Link>
        </div>
      </div>
    );
  }

  if (eligibility.pathway === "pediatric_blocked") {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-950 dark:border-rose-800/70 dark:bg-rose-950/40 dark:text-rose-100">
        <div className="flex items-start gap-3">
          <ShieldBan className="mt-0.5 h-5 w-5 shrink-0 text-rose-700 dark:text-rose-300" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-semibold">Youth &amp; Guardian Educational Pathway (Adult ML Disabled)</p>
            <p>{eligibility.pathway_guidance}</p>
            <p className="text-xs text-rose-800 dark:text-rose-200">
              Code: <code>{eligibility.block_reason_code}</code>
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-sky-200 bg-sky-50 p-4 text-sm text-sky-950 dark:border-sky-800/70 dark:bg-sky-950/40 dark:text-sky-100">
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          {eligibility.pathway === "status_clarification_educational" ? (
            <Info className="mt-0.5 h-5 w-5 shrink-0 text-sky-700 dark:text-sky-300" aria-hidden="true" />
          ) : (
            <BookOpenCheck className="mt-0.5 h-5 w-5 shrink-0 text-sky-700 dark:text-sky-300" aria-hidden="true" />
          )}
          <div className="space-y-1">
            <p className="font-semibold">
              {eligibility.pathway === "status_clarification_educational"
                ? "Status Clarification Pathway (Experimental Screening Disabled)"
                : eligibility.pathway === "prediabetes_support"
                  ? "Known Prediabetes Support Pathway (Experimental Screening Disabled)"
                  : "Diagnosed Care Support Pathway (Experimental Screening Disabled)"}
            </p>
            <p>{eligibility.pathway_guidance}</p>
          </div>
        </div>
        <Link
          to="/coach"
          className="shrink-0 rounded-lg bg-sky-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-800 dark:bg-sky-500 dark:text-slate-950 dark:hover:bg-sky-400"
        >
          Open Coach
        </Link>
      </div>
    </div>
  );
}
