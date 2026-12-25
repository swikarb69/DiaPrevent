import {
  AlertCircle,
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  FlaskConical,
  Info,
  Scale,
  SlidersHorizontal,
} from "lucide-react";
import type { AssessmentResult, FeatureSchemaItem, ResultTier } from "../types/api";
import {
  getDomainLabel,
  getFeatureLabel,
  getThresholdSummaryContent,
} from "../utils/brfssMetadata";
import { formatResultTierBadge } from "../utils/labels";
import { NextStepsGuidance } from "./NextStepsGuidance";
import { SubmittedHealthSummary } from "./SubmittedHealthSummary";

const TIER_STYLES: Record<
  ResultTier,
  {
    bg: string;
    border: string;
    badge: string;
    text: string;
    activeSegment: string;
  }
> = {
  below_research_operating_points: {
    bg: "bg-slate-50 dark:bg-slate-900/90",
    border: "border-slate-300 dark:border-slate-700",
    badge: "bg-slate-200 text-slate-800 dark:bg-slate-800 dark:text-slate-200",
    text: "text-slate-900 dark:text-slate-100",
    activeSegment:
      "border-slate-500 bg-slate-200/80 text-slate-900 dark:border-slate-400 dark:bg-slate-800 dark:text-slate-100",
  },
  research_screening_band: {
    bg: "bg-amber-50/75 dark:bg-amber-950/35",
    border: "border-amber-300 dark:border-amber-700/70",
    badge: "bg-amber-200 text-amber-950 dark:bg-amber-900/70 dark:text-amber-100",
    text: "text-amber-950 dark:text-amber-100",
    activeSegment:
      "border-amber-500 bg-amber-100 text-amber-950 dark:border-amber-400 dark:bg-amber-950/70 dark:text-amber-100",
  },
  research_balanced_band: {
    bg: "bg-rose-50/75 dark:bg-rose-950/35",
    border: "border-rose-300 dark:border-rose-700/70",
    badge: "bg-rose-200 text-rose-950 dark:bg-rose-900/70 dark:text-rose-100",
    text: "text-rose-950 dark:text-rose-100",
    activeSegment:
      "border-rose-500 bg-rose-100 text-rose-950 dark:border-rose-400 dark:bg-rose-950/70 dark:text-rose-100",
  },
};

export interface ResultCardProps {
  result: AssessmentResult;
  submittedInputs?: Record<string, number> | null;
  schemaFeatures?: FeatureSchemaItem[];
  submissionMeta?: {
    assessmentId?: string;
    createdAt?: string;
    heightCm?: number | null;
    weightKg?: number | null;
    bmiUsed?: number | null;
  };
}

export function ResultCard({
  result,
  submittedInputs,
  schemaFeatures,
  submissionMeta,
}: ResultCardProps) {
  const style = TIER_STYLES[result.result_tier];
  const summary = getThresholdSummaryContent(result);
  const modelOutput = result.research_model_output;
  const clampedPct = Math.min(100, Math.max(0, modelOutput * 100));
  const tauScreen = result.research_operating_points.tau_screen;
  const tauF1 = result.research_operating_points.tau_f1;
  const screenPct = Math.min(100, Math.max(0, tauScreen * 100));
  const f1Pct = Math.min(100, Math.max(0, tauF1 * 100));
  const diffFromScreen = modelOutput - tauScreen;
  const diffFromF1 = modelOutput - tauF1;

  const positiveFactors = (result.shap_explanation?.top_positive_factors ?? []).slice(0, 5);
  const negativeFactors = (result.shap_explanation?.top_negative_factors ?? []).slice(0, 5);
  const allShap = [...positiveFactors, ...negativeFactors];
  const maxAbsShap = Math.max(0.05, ...allShap.map((s) => Math.abs(s.shap_value)));

  return (
    <div className="space-y-6">
      {/* 1. Your Assessment Summary */}
      <section
        aria-labelledby="assessment-summary-heading"
        className={`rounded-2xl border p-6 shadow-sm ${style.bg} ${style.border}`}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
              Your Assessment Summary
            </span>
            <span className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold ${style.badge}`}>
              {formatResultTierBadge(result.result_tier)}
            </span>
          </div>
          <span className="tabular-nums text-xs font-medium text-slate-600 dark:text-slate-300">
            Experiment {result.experiment_id} &bull; {result.model_family}
          </span>
        </div>

        <h2
          id="assessment-summary-heading"
          className={`mt-3 text-2xl font-bold tracking-tight sm:text-[1.75rem] ${style.text}`}
        >
          {summary.heading}
        </h2>
        <p className="mt-2 text-base leading-relaxed text-slate-800 dark:text-slate-100">
          {summary.explanation}
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-slate-700 dark:text-slate-200">
          <span className="font-semibold">Official Research Category:</span>
          <span className="rounded-md bg-white/80 px-2.5 py-1 font-semibold text-slate-900 dark:bg-slate-950/70 dark:text-slate-100">
            {result.result_tier_label}
          </span>
        </div>

        <p className="mt-4 rounded-xl border border-slate-200/90 bg-white/85 px-4 py-3 text-xs leading-relaxed text-slate-700 dark:border-slate-700 dark:bg-slate-950/70 dark:text-slate-200">
          <strong>Important Notice:</strong> {result.disclaimer}
        </p>
      </section>

      {/* 2. Actual Model Output & Research Threshold Comparison */}
      <section aria-labelledby="threshold-comparison-heading" className="dp-card space-y-5 p-6">
        <div className="border-b border-slate-200/80 pb-4 dark:border-slate-800">
          <h3
            id="threshold-comparison-heading"
            className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-slate-100"
          >
            <SlidersHorizontal className="h-5 w-5 text-brand-600 dark:text-brand-400" aria-hidden="true" />
            Actual Model Output and Research Threshold Comparison
          </h3>
          <p className="mt-1 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
            This is the model&apos;s estimated probability of the combined self-reported diabetes/prediabetes classification label in its research dataset. It is not a clinical diagnosis, a validated personal risk estimate, or a prediction of future diabetes.
          </p>
        </div>

        {/* Actual Numerical Output Card (0–1 scale) */}
        <div className="dp-surface-subtle rounded-2xl border p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <div>
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                Research Model Output (0–1 Scale)
              </span>
              <div className="mt-1 flex flex-wrap items-baseline gap-3">
                <span
                  data-testid="research-model-output-primary"
                  className="tabular-nums text-3xl font-extrabold tracking-tight text-slate-900 dark:text-slate-100"
                >
                  {modelOutput.toFixed(4)}
                </span>
                <span className="rounded-full bg-brand-100 px-2.5 py-0.5 text-xs font-semibold text-brand-900 dark:bg-brand-950/70 dark:text-brand-200">
                  0–1 Research Scale
                </span>
              </div>
            </div>
            <div className="text-xs text-slate-600 dark:text-slate-300">
              <span className="font-semibold">Exact stored output:</span>{" "}
              <code data-testid="research-model-output-exact" className="tabular-nums font-semibold text-slate-900 dark:text-slate-100">
                {String(modelOutput)}
              </code>
            </div>
          </div>

          {/* 0–1 Position Marker Meter */}
          <div className="mt-5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-medium text-slate-600 dark:text-slate-300">
              <span>0.00</span>
              <span className="tabular-nums">
                Screening cutoff: <strong className="text-amber-700 dark:text-amber-300">{tauScreen}</strong> &bull; Balanced F1 cutoff:{" "}
                <strong className="text-rose-700 dark:text-rose-300">{tauF1}</strong>
              </span>
              <span>1.00</span>
            </div>
            <div
              role="img"
              aria-label={`Model output ${modelOutput.toFixed(4)} on a 0 to 1 scale, compared against screening threshold ${tauScreen} and balanced F1 threshold ${tauF1}.`}
              className="relative h-5 w-full overflow-hidden rounded-full border border-slate-200 bg-slate-100 dark:border-slate-700 dark:bg-slate-800"
            >
              {/* Threshold shading zones */}
              <div
                className="absolute inset-y-0 left-0 bg-amber-300/25 dark:bg-amber-500/20"
                style={{ left: `${screenPct}%`, width: `${Math.max(0, f1Pct - screenPct)}%` }}
              />
              <div
                className="absolute inset-y-0 right-0 bg-rose-300/25 dark:bg-rose-500/20"
                style={{ left: `${f1Pct}%` }}
              />
              {/* Threshold markers */}
              <div
                className="absolute inset-y-0 w-0.5 bg-amber-600 dark:bg-amber-400"
                style={{ left: `${screenPct}%` }}
                title={`Screening threshold ${tauScreen}`}
              />
              <div
                className="absolute inset-y-0 w-0.5 bg-rose-600 dark:bg-rose-400"
                style={{ left: `${f1Pct}%` }}
                title={`F1 threshold ${tauF1}`}
              />
              {/* Model output indicator bar & marker */}
              <div
                className="absolute inset-y-0 left-0 rounded-l-full bg-brand-600/35 dark:bg-brand-400/35"
                style={{ width: `${clampedPct}%` }}
              />
              <div
                className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-brand-700 shadow dark:border-slate-950 dark:bg-brand-300"
                style={{ left: `${clampedPct}%` }}
              />
            </div>
          </div>
        </div>

        {/* 3-Band Visual Threshold Scale */}
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300">
            <span>Research Decision Band Comparison</span>
            <span className="tabular-nums">
              Cutoffs: &tau;_screen = {tauScreen} &bull; &tau;_F1 = {tauF1}
            </span>
          </div>
          <div
            role="img"
            aria-label={`Research threshold comparison scale: ${summary.shortStatus}. Screening threshold is ${tauScreen} and balanced F1 threshold is ${tauF1}.`}
            className="grid gap-2 sm:grid-cols-3"
          >
            <div
              className={`rounded-xl border p-3.5 transition ${
                summary.tierKey === "below_both"
                  ? `${style.activeSegment} ring-2 ring-brand-500/30`
                  : "dp-surface-subtle opacity-75"
              }`}
            >
              <div className="flex items-center justify-between gap-2 text-xs font-bold">
                <span>Band 1: Below Both</span>
                {summary.tierKey === "below_both" && (
                  <span className="rounded-full bg-brand-600 px-2 py-0.5 text-[10px] font-semibold text-white dark:bg-brand-400 dark:text-slate-950">
                    Your Result
                  </span>
                )}
              </div>
              <p className="mt-1 tabular-nums text-xs font-medium">
                Output &lt; {tauScreen}
              </p>
            </div>

            <div
              className={`rounded-xl border p-3.5 transition ${
                summary.tierKey === "screening_only"
                  ? `${style.activeSegment} ring-2 ring-amber-500/35`
                  : "dp-surface-subtle opacity-75"
              }`}
            >
              <div className="flex items-center justify-between gap-2 text-xs font-bold">
                <span>Band 2: Screening Band</span>
                {summary.tierKey === "screening_only" && (
                  <span className="rounded-full bg-amber-600 px-2 py-0.5 text-[10px] font-semibold text-white dark:bg-amber-400 dark:text-slate-950">
                    Your Result
                  </span>
                )}
              </div>
              <p className="mt-1 tabular-nums text-xs font-medium">
                {tauScreen} &le; Output &lt; {tauF1}
              </p>
            </div>

            <div
              className={`rounded-xl border p-3.5 transition ${
                summary.tierKey === "above_both"
                  ? `${style.activeSegment} ring-2 ring-rose-500/35`
                  : "dp-surface-subtle opacity-75"
              }`}
            >
              <div className="flex items-center justify-between gap-2 text-xs font-bold">
                <span>Band 3: Above Both</span>
                {summary.tierKey === "above_both" && (
                  <span className="rounded-full bg-rose-600 px-2 py-0.5 text-[10px] font-semibold text-white dark:bg-rose-400 dark:text-slate-950">
                    Your Result
                  </span>
                )}
              </div>
              <p className="mt-1 tabular-nums text-xs font-medium">
                Output &ge; {tauF1}
              </p>
            </div>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="dp-surface-subtle rounded-xl border p-4">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                Screening Threshold (&tau;_screen = {tauScreen})
              </span>
              {result.meets_screening_operating_point ? (
                <AlertCircle className="h-4 w-4 text-amber-600 dark:text-amber-400" aria-hidden="true" />
              ) : (
                <CheckCircle2 className="h-4 w-4 text-slate-500 dark:text-slate-400" aria-hidden="true" />
              )}
            </div>
            <p className="mt-1.5 text-sm font-bold text-slate-900 dark:text-slate-100">
              {result.meets_screening_operating_point
                ? "Crossed (Meets / Exceeds Screening Band)"
                : "Not Crossed (Below Screening Band)"}
            </p>
            <p className="mt-1 tabular-nums text-xs text-slate-600 dark:text-slate-300">
              {modelOutput.toFixed(4)} vs {tauScreen} ({diffFromScreen >= 0 ? "+" : ""}
              {diffFromScreen.toFixed(4)}) &bull; Condition: output &ge; {tauScreen}.
            </p>
          </div>

          <div className="dp-surface-subtle rounded-xl border p-4">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                Balanced F1 Threshold (&tau;_F1 = {tauF1})
              </span>
              <Scale className="h-4 w-4 text-slate-500 dark:text-slate-400" aria-hidden="true" />
            </div>
            <p className="mt-1.5 text-sm font-bold text-slate-900 dark:text-slate-100">
              {result.meets_f1_operating_point
                ? "Crossed (Meets / Exceeds F1 Band)"
                : "Not Crossed (Below F1 Band)"}
            </p>
            <p className="mt-1 tabular-nums text-xs text-slate-600 dark:text-slate-300">
              {modelOutput.toFixed(4)} vs {tauF1} ({diffFromF1 >= 0 ? "+" : ""}
              {diffFromF1.toFixed(4)}) &bull; Condition: output &ge; {tauF1}.
            </p>
          </div>
        </div>
      </section>

      {/* 3. What Influenced Your Result? (SHAP) */}
      <section aria-labelledby="shap-influence-heading" className="dp-card p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200/80 pb-4 dark:border-slate-800">
          <div>
            <h3
              id="shap-influence-heading"
              className="text-lg font-bold text-slate-900 dark:text-slate-100"
            >
              What Influenced Your Result?
            </h3>
            <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
              Top Local Survey Feature Contributions (SHAP) &mdash; These contributions show how the model used your submitted information. They describe statistical associations, not medical causes.
            </p>
          </div>
          {result.shap_explanation && (
            <span className="tabular-nums rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">
              Baseline expected log-odds: {result.shap_explanation.base_value.toFixed(4)} (
              <code>{result.shap_explanation.output_scale}</code>)
            </span>
          )}
        </div>

        {!result.shap_explanation ? (
          <p className="mt-4 text-sm text-slate-600 dark:text-slate-300">
            Local SHAP feature contributions were not attached to this assessment record.
          </p>
        ) : (
          <>
            <div className="mt-5 grid gap-6 md:grid-cols-2">
              <div>
                <h4 className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-rose-700 dark:text-rose-300">
                  <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                  Factors Pushing Model Output Upward (Top 5)
                </h4>
                <p className="mb-3 text-xs text-slate-600 dark:text-slate-300">
                  Positive values moved the model&apos;s internal log-odds higher relative to the baseline.
                </p>
                {positiveFactors.length === 0 ? (
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    No positive contributors recorded.
                  </p>
                ) : (
                  <ul className="space-y-3.5">
                    {positiveFactors.map((f) => {
                      const label = getFeatureLabel(f.feature);
                      const widthPct = Math.min(100, (Math.abs(f.shap_value) / maxAbsShap) * 100);
                      return (
                        <li key={f.feature} className="space-y-1">
                          <div className="flex items-start justify-between gap-2 text-xs font-medium text-slate-800 dark:text-slate-200">
                            <span>
                              <span className="font-semibold text-slate-900 dark:text-slate-100">
                                {label}
                              </span>{" "}
                              <code className="text-[11px] text-slate-500 dark:text-slate-400">
                                ({f.feature})
                              </code>{" "}
                              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                                {getDomainLabel(f.domain_group)}
                              </span>
                            </span>
                            <span className="shrink-0 tabular-nums font-bold text-rose-700 dark:text-rose-300">
                              +{f.shap_value.toFixed(4)}
                            </span>
                          </div>
                          <div
                            role="img"
                            aria-label={`${label} (${f.feature}, ${getDomainLabel(f.domain_group)}) contributed +${f.shap_value.toFixed(4)} log-odds`}
                            className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800"
                          >
                            <div
                              className="h-full rounded-full bg-rose-500 dark:bg-rose-400"
                              style={{ width: `${widthPct}%` }}
                            />
                          </div>
                          <p className="text-[11px] text-slate-600 dark:text-slate-400">
                            {label} pushed the model output upward relative to its baseline.
                          </p>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>

              <div>
                <h4 className="mb-1 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-brand-700 dark:text-brand-300">
                  <ArrowDownRight className="h-4 w-4" aria-hidden="true" />
                  Factors Pushing Model Output Downward (Top 5)
                </h4>
                <p className="mb-3 text-xs text-slate-600 dark:text-slate-300">
                  Negative values moved the model&apos;s internal log-odds lower relative to the baseline.
                </p>
                {negativeFactors.length === 0 ? (
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    No negative contributors recorded.
                  </p>
                ) : (
                  <ul className="space-y-3.5">
                    {negativeFactors.map((f) => {
                      const label = getFeatureLabel(f.feature);
                      const widthPct = Math.min(100, (Math.abs(f.shap_value) / maxAbsShap) * 100);
                      return (
                        <li key={f.feature} className="space-y-1">
                          <div className="flex items-start justify-between gap-2 text-xs font-medium text-slate-800 dark:text-slate-200">
                            <span>
                              <span className="font-semibold text-slate-900 dark:text-slate-100">
                                {label}
                              </span>{" "}
                              <code className="text-[11px] text-slate-500 dark:text-slate-400">
                                ({f.feature})
                              </code>{" "}
                              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                                {getDomainLabel(f.domain_group)}
                              </span>
                            </span>
                            <span className="shrink-0 tabular-nums font-bold text-brand-700 dark:text-brand-300">
                              {f.shap_value.toFixed(4)}
                            </span>
                          </div>
                          <div
                            role="img"
                            aria-label={`${label} (${f.feature}, ${getDomainLabel(f.domain_group)}) contributed ${f.shap_value.toFixed(4)} log-odds`}
                            className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800"
                          >
                            <div
                              className="h-full rounded-full bg-brand-600 dark:bg-brand-400"
                              style={{ width: `${widthPct}%` }}
                            />
                          </div>
                          <p className="text-[11px] text-slate-600 dark:text-slate-400">
                            {label} pushed the model output downward relative to its baseline.
                          </p>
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
          </>
        )}
      </section>

      {/* 4. What Your 21 Answers Tell Us */}
      {submittedInputs !== undefined && (
        <SubmittedHealthSummary
          inputs={submittedInputs}
          schemaFeatures={schemaFeatures}
          createdAt={submissionMeta?.createdAt}
          heightCm={submissionMeta?.heightCm}
          weightKg={submissionMeta?.weightKg}
          bmiUsed={submissionMeta?.bmiUsed}
        />
      )}

      {/* 5. What Should You Do Next? */}
      <NextStepsGuidance
        resultTier={result.result_tier}
        assessmentId={submissionMeta?.assessmentId}
      />

      {/* 6. Scientific Limitations and Research Details */}
      <section aria-labelledby="scientific-limitations-heading" className="space-y-4">
        <div className="flex items-center gap-2">
          <FlaskConical className="h-5 w-5 text-brand-600 dark:text-brand-400" aria-hidden="true" />
          <h3
            id="scientific-limitations-heading"
            className="text-lg font-bold text-slate-900 dark:text-slate-100"
          >
            Scientific Limitations and Research Details
          </h3>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-amber-200 bg-amber-50/75 p-4 dark:border-amber-700/70 dark:bg-amber-950/40">
            <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amber-900 dark:text-amber-200">
              <Info className="h-3.5 w-3.5" aria-hidden="true" /> Non-Reassurance Notice
            </h4>
            <p className="mt-1.5 text-sm leading-relaxed text-amber-950 dark:text-amber-100">
              {result.non_reassurance_notice}
            </p>
          </div>

          <div className="dp-card p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Combined Target Meaning
            </h4>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
              {result.combined_class_explanation}
            </p>
          </div>

          <div className="dp-card p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Calibration &amp; Precision Context
            </h4>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
              {result.calibration_and_uncertainty_note}
            </p>
          </div>
        </div>

        <details className="dp-card p-4 text-xs text-slate-600 dark:text-slate-300">
          <summary className="cursor-pointer font-semibold text-slate-800 dark:text-slate-100">
            Technical Research Audit Metadata ({result.model_family} / {result.config_id})
          </summary>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            <div>
              <strong>Experiment / Protocol:</strong> Experiment {result.experiment_id} ({result.protocol_version})
            </div>
            <div>
              <strong>Operating Points Note:</strong> {result.research_operating_points.classification_note}
            </div>
            <div className="sm:col-span-2">
              <strong>Verified Model Artifact SHA-256:</strong>{" "}
              <code className="break-all">{result.artifact_sha256}</code>
            </div>
          </div>
        </details>
      </section>
    </div>
  );
}
