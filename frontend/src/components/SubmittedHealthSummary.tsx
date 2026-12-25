import { AlertTriangle, ClipboardCheck } from "lucide-react";
import type { FeatureSchemaItem } from "../types/api";
import {
  buildFeatureCatalog,
  DOMAIN_SECTION_META,
  translateBrfssInput,
  type DomainGroup,
} from "../utils/brfssMetadata";

const GROUP_DISPLAY_ORDER: readonly DomainGroup[] = ["H", "L", "D"];

interface SubmittedHealthSummaryProps {
  inputs: Record<string, number> | null | undefined;
  schemaFeatures?: FeatureSchemaItem[];
  createdAt?: string;
  heightCm?: number | null;
  weightKg?: number | null;
  bmiUsed?: number | null;
}

export function SubmittedHealthSummary({
  inputs,
  schemaFeatures,
  createdAt,
  heightCm,
  weightKg,
  bmiUsed,
}: SubmittedHealthSummaryProps) {
  const catalog = buildFeatureCatalog(schemaFeatures);
  const translated = catalog.map((feat) => translateBrfssInput(feat, inputs));
  const missingCount = translated.filter((t) => t.isMissing).length;

  return (
    <section
      aria-labelledby="submitted-health-heading"
      className="dp-card space-y-5 p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200/80 pb-4 dark:border-slate-800">
        <div>
          <h3
            id="submitted-health-heading"
            className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-slate-100"
          >
            <ClipboardCheck className="h-5 w-5 text-brand-600 dark:text-brand-400" aria-hidden="true" />
            Your Submitted Health Information
          </h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            What your 21 answers tell us &mdash; exact survey values and decoded CDC BRFSS meanings sent to the model.{" "}
            <span className="font-medium text-slate-700 dark:text-slate-200">
              Saved Survey Input Snapshot
            </span>
            {createdAt ? ` (${new Date(createdAt).toLocaleString()})` : ""}
            {heightCm && weightKg
              ? ` • Recorded Height/Weight: ${heightCm} cm / ${weightKg} kg`
              : ""}
            {typeof bmiUsed === "number" ? ` • Whole BMI used: ${bmiUsed}` : ""}.
          </p>
        </div>

        <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
          {21 - missingCount} / 21 answers recorded
        </span>
      </div>

      {missingCount > 0 && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950 dark:border-amber-700/70 dark:bg-amber-950/40 dark:text-amber-100"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-300" aria-hidden="true" />
          <span>
            {missingCount} of the 21 expected survey fields {missingCount === 1 ? "is" : "are"} missing or unrecorded in this snapshot and shown explicitly below.
          </span>
        </div>
      )}

      <div className="space-y-6">
        {GROUP_DISPLAY_ORDER.map((group) => {
          const groupMeta = DOMAIN_SECTION_META[group];
          const groupItems = translated.filter((t) => t.feature.domainGroup === group);

          return (
            <div key={group} className="space-y-3">
              <div>
                <h4 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  {groupMeta.title} ({groupItems.length})
                </h4>
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  {groupMeta.description}
                </p>
              </div>

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {groupItems.map((item) => (
                  <article
                    key={item.feature.name}
                    className={`rounded-xl border p-3.5 ${
                      item.isMissing
                        ? "border-amber-300 bg-amber-50/70 dark:border-amber-700/70 dark:bg-amber-950/30"
                        : "dp-surface-subtle"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                        #{item.feature.order} &bull; <code>{item.feature.name}</code>
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          item.feature.valueType === "integer"
                            ? "bg-sky-100 text-sky-900 dark:bg-sky-950/70 dark:text-sky-200"
                            : item.feature.valueType === "ordinal"
                              ? "bg-indigo-100 text-indigo-900 dark:bg-indigo-950/70 dark:text-indigo-200"
                              : "bg-slate-200/80 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        }`}
                      >
                        {item.kindBadge}
                      </span>
                    </div>

                    <h5 className="mt-1.5 text-sm font-semibold text-slate-900 dark:text-slate-100">
                      {item.feature.label}
                    </h5>

                    <p
                      className={`mt-1 tabular-nums text-sm font-bold ${
                        item.isMissing
                          ? "text-amber-900 dark:text-amber-200"
                          : "text-brand-700 dark:text-brand-300"
                      }`}
                    >
                      {item.displayValue}
                    </p>

                    {item.codeCaption && (
                      <p className="mt-0.5 text-[11px] font-medium text-slate-600 dark:text-slate-300">
                        {item.codeCaption}
                      </p>
                    )}

                    <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                      {item.feature.description}
                    </p>

                    {item.feature.codingNote && (
                      <p className="mt-1.5 border-t border-slate-200/70 pt-1.5 text-[11px] leading-relaxed text-slate-600 dark:border-slate-700 dark:text-slate-400">
                        Note: {item.feature.codingNote}
                      </p>
                    )}
                  </article>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
