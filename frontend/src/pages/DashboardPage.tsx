import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, ClipboardList, MessageSquareHeart, ShieldCheck } from "lucide-react";
import { ApiRequestError } from "../api/client";
import { PathwayBanner } from "../components/PathwayBanner";
import { useAuth } from "../context/AuthContext";
import type { DashboardSummaryResponse } from "../types/api";

export function DashboardPage() {
  const { profile, authorizedRequest } = useAuth();
  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await authorizedRequest<DashboardSummaryResponse>("/dashboard/summary");
        if (active) {
          setSummary(data);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof ApiRequestError ? err.message : "Failed to load dashboard.");
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [authorizedRequest]);

  if (loading) {
    return <p className="text-sm text-slate-600">Loading your dashboard...</p>;
  }

  if (error || !summary) {
    return (
      <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
        {error ?? "Dashboard data is unavailable."}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Welcome{profile?.display_name ? `, ${profile.display_name}` : ""}
          </h1>
          <p className="text-sm text-slate-600">
            Care status: <strong className="text-slate-900">{summary.diabetes_care_status}</strong> &bull; Pathway:{" "}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">{summary.pathway}</code>
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          {summary.eligible_for_research_ml && (
            <Link
              to="/assessment/new"
              className="inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-700"
            >
              <ClipboardList className="h-4 w-4" />
              New 21-Item Research Assessment
            </Link>
          )}
          <Link
            to="/coach"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-800 hover:bg-slate-50"
          >
            <MessageSquareHeart className="h-4 w-4 text-brand-600" />
            AI Health Coach
          </Link>
        </div>
      </div>

      {profile?.eligibility && <PathwayBanner eligibility={profile.eligibility} />}

      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Completed Assessments
          </p>
          <p className="mt-2 tabular-nums text-3xl font-bold text-slate-900">
            {summary.total_assessments}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {summary.total_assessments === 0
              ? "No synthetic defaults shown before your first submission."
              : "Stored with immutable categorical operating-point snapshots."}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm md:col-span-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Latest Qualified Research Result
          </p>
          {summary.latest_assessment ? (
            <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-lg font-bold text-slate-900">
                  {summary.latest_assessment.result_tier_label}
                </p>
                <p className="text-xs text-slate-500">
                  Submitted {new Date(summary.latest_assessment.created_at).toLocaleString()} &bull; BMI used:{" "}
                  <span className="tabular-nums font-medium">{summary.latest_assessment.bmi_used}</span>
                </p>
              </div>
              <Link
                to={`/assessments/${summary.latest_assessment.assessment_id}`}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800"
              >
                Inspect Details &amp; SHAP <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          ) : (
            <div className="mt-2 text-sm text-slate-600">
              No assessment completed yet.{" "}
              {summary.eligible_for_research_ml
                ? "Start a 21-item survey assessment whenever you are ready."
                : "Your active care pathway focuses on public-health education and clinical follow-up rather than experimental ML screening."}
            </div>
          )}
        </div>
      </div>

      {summary.recent_assessments.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">Recent Assessment History</h2>
          <div className="mt-3 divide-y divide-slate-100">
            {summary.recent_assessments.map((item) => (
              <div key={item.assessment_id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
                <div>
                  <p className="font-medium text-slate-900">{item.result_tier_label}</p>
                  <p className="text-xs text-slate-500">
                    {new Date(item.created_at).toLocaleString()} &bull; Tier: <code>{item.result_tier}</code>
                  </p>
                </div>
                <Link
                  to={`/assessments/${item.assessment_id}`}
                  className="text-xs font-semibold text-brand-700 hover:underline"
                >
                  View Record &rarr;
                </Link>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <ShieldCheck className="h-4 w-4 text-brand-600" />
          Pathway Notices &amp; Scientific Context
        </h2>
        <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-slate-600">
          {summary.educational_notices.map((note, idx) => (
            <li key={idx}>{note}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
