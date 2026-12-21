import { AlertCircle, CheckCircle2, Info, Scale } from "lucide-react";
import type { AssessmentResult, ResultTier } from "../types/api";
import { formatResultTierBadge } from "../utils/labels";

const TIER_STYLES: Record<ResultTier, { bg: string; border: string; badge: string; text: string }> = {
  below_research_operating_points: {
    bg: "bg-slate-50 dark:bg-slate-900/90",
    border: "border-slate-300 dark:border-slate-700",
    badge: "bg-slate-200 text-slate-800 dark:bg-slate-800 dark:text-slate-200",
    text: "text-slate-900 dark:text-slate-100",
  },
  research_screening_band: {
    bg: "bg-amber-50/70 dark:bg-amber-950/35",
    border: "border-amber-300 dark:border-amber-700/70",
    badge: "bg-amber-200 text-amber-950 dark:bg-amber-900/70 dark:text-amber-100",
    text: "text-amber-950 dark:text-amber-100",
  },
  research_balanced_band: {
    bg: "bg-rose-50/70 dark:bg-rose-950/35",
    border: "border-rose-300 dark:border-rose-700/70",
    badge: "bg-rose-200 text-rose-950 dark:bg-rose-900/70 dark:text-rose-100",
    text: "text-rose-950 dark:text-rose-100",
  },
};

export function ResultCard({ result }: { result: AssessmentResult }) {
  const style = TIER_STYLES[result.result_tier];
  const allShap = [
    ...(result.shap_explanation?.top_positive_factors ?? []),
    ...(result.shap_explanation?.top_negative_factors ?? []),
  ];
  const maxAbsShap = Math.max(0.05, ...allShap.map((s) => Math.abs(s.shap_value)));

  return (
    <div className="space-y-6">
      <section className={`rounded-2xl border p-6 shadow-sm ${style.bg} ${style.border}`}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold ${style.badge}`}>
            {formatResultTierBadge(result.result_tier)}
          </span>
          <span className="tabular-nums text-xs font-medium text-slate-600 dark:text-slate-300">
            {result.model_family} / {result.config_id} &bull; Experiment {result.experiment_id}
          </span>
        </div>

        <h2 className={`mt-3 text-2xl font-bold tracking-tight ${style.text}`}>
          {result.result_tier_label}
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-700 dark:text-slate-200">{result.disclaimer}</p>

        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-200/80 bg-white p-3.5 dark:border-slate-700 dark:bg-slate-950/60">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                Screening Operating Point (&tau;_screen = {result.research_operating_points.tau_screen})
              </span>
              {result.meets_screening_operating_point ? (
                <AlertCircle className="h-4 w-4 text-amber-600 dark:text-amber-400" aria-hidden="true" />
              ) : (
                <CheckCircle2 className="h-4 w-4 text-slate-500 dark:text-slate-400" aria-hidden="true" />
              )}
            </div>
            <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-slate-100">
              {result.meets_screening_operating_point ? "Meets / Exceeds Screening Band" : "Below Screening Band"}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200/80 bg-white p-3.5 dark:border-slate-700 dark:bg-slate-950/60">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                Balanced F1 Operating Point (&tau;_F1 = {result.research_operating_points.tau_f1})
              </span>
              <Scale className="h-4 w-4 text-slate-500 dark:text-slate-400" aria-hidden="true" />
            </div>
            <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-slate-100">
              {result.meets_f1_operating_point ? "Meets / Exceeds F1 Band" : "Below F1 Band"}
            </p>
          </div>
        </div>
      </section>

      {/* Scientific Disclosures (`U3`) */}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="dp-card p-4">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            Combined Target Meaning
          </h3>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
            {result.combined_class_explanation}
          </p>
        </div>

        <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4 dark:border-amber-700/70 dark:bg-amber-950/40">
          <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amber-900 dark:text-amber-200">
            <Info className="h-3.5 w-3.5" aria-hidden="true" /> Non-Reassurance Notice
          </h3>
          <p className="mt-1.5 text-sm leading-relaxed text-amber-950 dark:text-amber-100">
            {result.non_reassurance_notice}
          </p>
        </div>

        <div className="dp-card p-4">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            Calibration &amp; Precision Context
          </h3>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
            {result.calibration_and_uncertainty_note}
          </p>
        </div>
      </div>

      {/* Interventional Log-Odds SHAP Drivers */}
      {result.shap_explanation && (
        <section className="dp-card p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                Top Local Survey Feature Contributions (SHAP)
              </h3>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                Scale: <code>{result.shap_explanation.output_scale}</code> &bull; Phase 3 baseline expected log-odds:{" "}
                <span className="tabular-nums font-medium">{result.shap_explanation.base_value.toFixed(4)}</span>
              </p>
            </div>
          </div>

          <div className="mt-5 grid gap-6 md:grid-cols-2">
            <div>
              <h4 className="mb-2.5 text-xs font-semibold uppercase tracking-wide text-rose-700 dark:text-rose-300">
                Factors Pushing Model Output Upward
              </h4>
              {result.shap_explanation.top_positive_factors.length === 0 ? (
                <p className="text-xs text-slate-500 dark:text-slate-400">No positive contributors recorded.</p>
              ) : (
                <ul className="space-y-3">
                  {result.shap_explanation.top_positive_factors.map((f) => {
                    const widthPct = Math.min(100, (Math.abs(f.shap_value) / maxAbsShap) * 100);
                    return (
                      <li key={f.feature} className="space-y-1">
                        <div className="flex items-center justify-between text-xs font-medium text-slate-800 dark:text-slate-200">
                          <span>
                            {f.feature}{" "}
                            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                              Domain {f.domain_group}
                            </span>
                          </span>
                          <span className="tabular-nums text-rose-700 dark:text-rose-300">+{f.shap_value.toFixed(4)}</span>
                        </div>
                        <div
                          role="img"
                          aria-label={`${f.feature} (Domain ${f.domain_group}) contributed +${f.shap_value.toFixed(4)} log-odds`}
                          className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800"
                        >
                          <div className="h-full rounded-full bg-rose-500 dark:bg-rose-400" style={{ width: `${widthPct}%` }} />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>

            <div>
              <h4 className="mb-2.5 text-xs font-semibold uppercase tracking-wide text-brand-700 dark:text-brand-300">
                Factors Pushing Model Output Downward
              </h4>
              {result.shap_explanation.top_negative_factors.length === 0 ? (
                <p className="text-xs text-slate-500 dark:text-slate-400">No negative contributors recorded.</p>
              ) : (
                <ul className="space-y-3">
                  {result.shap_explanation.top_negative_factors.map((f) => {
                    const widthPct = Math.min(100, (Math.abs(f.shap_value) / maxAbsShap) * 100);
                    return (
                      <li key={f.feature} className="space-y-1">
                        <div className="flex items-center justify-between text-xs font-medium text-slate-800 dark:text-slate-200">
                          <span>
                            {f.feature}{" "}
                            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                              Domain {f.domain_group}
                            </span>
                          </span>
                          <span className="tabular-nums text-brand-700 dark:text-brand-300">{f.shap_value.toFixed(4)}</span>
                        </div>
                        <div
                          role="img"
                          aria-label={`${f.feature} (Domain ${f.domain_group}) contributed ${f.shap_value.toFixed(4)} log-odds`}
                          className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800"
                        >
                          <div className="h-full rounded-full bg-brand-600 dark:bg-brand-400" style={{ width: `${widthPct}%` }} />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </div>

          <p className="mt-4 border-t border-slate-100 pt-3 text-xs leading-relaxed text-slate-600 dark:border-slate-800 dark:text-slate-300">
            {result.shap_explanation.caveat}
          </p>
        </section>
      )}
    </div>
  );
}
