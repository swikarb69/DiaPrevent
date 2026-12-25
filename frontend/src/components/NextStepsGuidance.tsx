import {
  Activity,
  Apple,
  Compass,
  HeartPulse,
  MessageSquareHeart,
  MoonStar,
  Stethoscope,
} from "lucide-react";
import { Link } from "react-router-dom";
import type { ResultTier } from "../types/api";

const GUIDANCE_ITEMS = [
  {
    icon: Activity,
    title: "Maintain regular physical activity",
    detail:
      "Aim for consistent aerobic movement and muscle-strengthening activity suited to your fitness and mobility.",
  },
  {
    icon: Apple,
    title: "Eat a balanced, nutrient-rich diet",
    detail:
      "Include non-starchy vegetables, whole fruits, fiber-rich grains, lean proteins, and limited sugary beverages.",
  },
  {
    icon: MoonStar,
    title: "Support healthy sleep & stress habits",
    detail:
      "Keep steady sleep schedules and manage ongoing stress, which interact closely with metabolic wellness.",
  },
  {
    icon: HeartPulse,
    title: "Monitor key health indicators",
    detail:
      "Keep track of routine blood pressure, cholesterol checks, body weight trends, and day-to-day energy.",
  },
  {
    icon: Stethoscope,
    title: "Consider clinical testing & medical guidance",
    detail:
      "Only standard lab tests (such as HbA1c, fasting plasma glucose, or OGTT) ordered by a clinician can assess prediabetes or diabetes.",
  },
];

export function NextStepsGuidance({
  resultTier,
  assessmentId,
}: {
  resultTier: ResultTier;
  assessmentId?: string;
}) {
  const clinicalEmphasis =
    resultTier === "below_research_operating_points"
      ? "Even when your model output sits below both research thresholds, continue routine preventive checkups and speak with a healthcare professional if you have symptoms, family history, or personal concerns."
      : "Because this model output crossed at least one research operating threshold, consider discussing routine preventive blood sugar screening (such as HbA1c or fasting glucose) with a qualified clinician.";

  return (
    <section
      aria-labelledby="next-steps-heading"
      className="dp-card space-y-5 p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200/80 pb-4 dark:border-slate-800">
        <div>
          <h3
            id="next-steps-heading"
            className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-slate-100"
          >
            <Compass className="h-5 w-5 text-brand-600 dark:text-brand-400" aria-hidden="true" />
            What Should You Do Next?
          </h3>
          <p className="mt-1 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
            {clinicalEmphasis}
          </p>
        </div>

        {assessmentId && (
          <Link
            to="/coach"
            state={{ assessmentId }}
            className="dp-btn-primary shrink-0 text-xs"
          >
            <MessageSquareHeart className="h-4 w-4" aria-hidden="true" />
            Explore Healthy Habits with AI Coach
          </Link>
        )}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {GUIDANCE_ITEMS.map(({ icon: Icon, title, detail }) => (
          <div key={title} className="dp-surface-subtle rounded-xl border p-4">
            <h4 className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
              <Icon className="h-4 w-4 shrink-0 text-brand-600 dark:text-brand-400" aria-hidden="true" />
              {title}
            </h4>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
              {detail}
            </p>
          </div>
        ))}
      </div>

      <p className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs leading-relaxed text-slate-600 dark:border-slate-700 dark:bg-slate-900/70 dark:text-slate-300">
        <strong>Educational Scope Guardrail:</strong> These healthy-lifestyle suggestions are general public-health literacy information—not a medical diagnosis, medication or prescription plan, guarantee of disease prevention, or individualized clinical treatment derived from SHAP weights.
      </p>
    </section>
  );
}
