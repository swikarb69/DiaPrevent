import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, ClipboardList, MessageSquareHeart, Settings, ShieldCheck } from "lucide-react";
import { PathwayBanner } from "../components/PathwayBanner";
import { LoadingBlock, PageHeader, StateNotice } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import type {
  AssessmentHistoryItem,
  AssessmentListResponse,
  DashboardSummaryResponse,
} from "../types/api";
import {
  BRFSS_AGE_LABELS,
  formatApiErrorMessage,
  formatCareStatus,
  formatPathway,
  formatResultTierBadge,
} from "../utils/labels";

export function DashboardPage() {
  const { profile, authorizedRequest } = useAuth();
  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null);
  const [historyItems, setHistoryItems] = useState<AssessmentHistoryItem[]>([]);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await authorizedRequest<DashboardSummaryResponse>("/dashboard/summary");
      setSummary(data);
      setHistoryItems(data.recent_assessments);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Failed to load dashboard."));
    } finally {
      setLoading(false);
    }
  }, [authorizedRequest]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await authorizedRequest<DashboardSummaryResponse>("/dashboard/summary");
        if (active) {
          setSummary(data);
          setHistoryItems(data.recent_assessments);
        }
      } catch (err) {
        if (active) {
          setError(formatApiErrorMessage(err, "Failed to load dashboard."));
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

  const handleLoadAllHistory = async () => {
    if (loadingMore) return;
    setLoadingMore(true);
    try {
      const list = await authorizedRequest<AssessmentListResponse>(
        "/assessments?limit=50&offset=0"
      );
      setHistoryItems(list.items);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load full assessment history."));
    } finally {
      setLoadingMore(false);
    }
  };

  if (loading) {
    return <LoadingBlock label="Loading your dashboard and pathway status..." />;
  }

  if (error && !summary) {
    return (
      <StateNotice tone="error" onRetry={loadSummary}>
        {error}
      </StateNotice>
    );
  }

  if (!summary) {
    return (
      <StateNotice tone="error" onRetry={loadSummary}>
        Dashboard data is unavailable.
      </StateNotice>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome${profile?.display_name ? `, ${profile.display_name}` : ""}`}
        subtitle={
          <span>
            Care status: <strong className="text-slate-900 dark:text-slate-100">{formatCareStatus(summary.diabetes_care_status)}</strong>{" "}
            &bull; Active pathway: <strong className="text-slate-800 dark:text-slate-200">{formatPathway(summary.pathway)}</strong>
          </span>
        }
        actions={
          <>
            {summary.eligible_for_research_ml && (
              <Link to="/assessment/new" className="dp-btn-primary">
                <ClipboardList className="h-4 w-4" aria-hidden="true" />
                New 21-Item Research Assessment
              </Link>
            )}
            <Link to="/coach" className="dp-btn-secondary">
              <MessageSquareHeart className="h-4 w-4 text-brand-600 dark:text-brand-400" aria-hidden="true" />
              AI Health Coach
            </Link>
          </>
        }
      />

      {error && (
        <StateNotice tone="error" onRetry={loadSummary}>
          {error}
        </StateNotice>
      )}

      {profile?.eligibility && <PathwayBanner eligibility={profile.eligibility} />}

      <div className="grid gap-4 md:grid-cols-3">
        <div className="dp-card p-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            Completed Assessments
          </p>
          <p className="mt-2 tabular-nums text-3xl font-bold text-slate-900 dark:text-slate-100">
            {summary.total_assessments}
          </p>
          <p className="mt-1.5 text-xs text-slate-600 dark:text-slate-300">
            {summary.total_assessments === 0
              ? "No synthetic defaults shown before your first submission."
              : "Stored with immutable categorical operating-point snapshots."}
          </p>
        </div>

        <div className="dp-card p-5 md:col-span-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            Latest Qualified Research Result
          </p>
          {summary.latest_assessment ? (
            <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-lg font-bold text-slate-900 dark:text-slate-100">
                    {summary.latest_assessment.result_tier_label}
                  </p>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                    {formatResultTierBadge(summary.latest_assessment.result_tier)}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                  Submitted {new Date(summary.latest_assessment.created_at).toLocaleString()} &bull; BMI used:{" "}
                  <span className="tabular-nums font-medium">{summary.latest_assessment.bmi_used}</span>
                  {" "}&bull; Age:{" "}
                  <span>
                    {BRFSS_AGE_LABELS[String(summary.latest_assessment.age_bracket)] ??
                      `Bracket ${summary.latest_assessment.age_bracket}`}
                  </span>
                </p>
              </div>
              <Link
                to={`/assessments/${summary.latest_assessment.assessment_id}`}
                className="dp-btn-contrast inline-flex min-h-[38px] items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold"
              >
                Inspect Details &amp; SHAP <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          ) : (
            <div className="mt-2 space-y-2 text-sm text-slate-600 dark:text-slate-300">
              <p>
                No assessment completed yet.{" "}
                {summary.eligible_for_research_ml
                  ? "Start a 21-item survey assessment whenever you are ready."
                  : summary.pathway === "adult_assessment"
                    ? "Accept the Research ML Disclaimer to unlock your 21-item survey assessment."
                    : "Your active care pathway focuses on public-health education and clinical follow-up rather than experimental ML screening."}
              </p>
              {summary.pathway === "adult_assessment" && !summary.eligible_for_research_ml && (
                <Link
                  to="/settings"
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-700 hover:underline dark:text-brand-300"
                >
                  <Settings className="h-3.5 w-3.5" aria-hidden="true" /> Review Research ML Consent
                </Link>
              )}
            </div>
          )}
        </div>
      </div>

      {historyItems.length > 0 && (
        <section className="dp-card p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              Recent Assessment History ({historyItems.length} of {summary.total_assessments})
            </h2>
            {summary.total_assessments > historyItems.length && (
              <button
                type="button"
                onClick={handleLoadAllHistory}
                disabled={loadingMore}
                className="text-xs font-semibold text-brand-700 hover:underline disabled:opacity-50 dark:text-brand-300"
              >
                {loadingMore
                  ? "Loading saved history..."
                  : `Show all ${summary.total_assessments} saved records`}
              </button>
            )}
          </div>
          <div className="mt-3 divide-y divide-slate-100 dark:divide-slate-800">
            {historyItems.map((item) => (
              <div key={item.assessment_id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-medium text-slate-900 dark:text-slate-100">{item.result_tier_label}</p>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                      {formatResultTierBadge(item.result_tier)}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">
                    {new Date(item.created_at).toLocaleString()} &bull; BMI{" "}
                    <span className="tabular-nums font-medium">{item.bmi_used}</span>
                  </p>
                </div>
                <Link
                  to={`/assessments/${item.assessment_id}`}
                  className="inline-flex min-h-[36px] items-center text-xs font-semibold text-brand-700 hover:underline dark:text-brand-300"
                >
                  View Record &rarr;
                </Link>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="dp-card p-5">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
          <ShieldCheck className="h-4 w-4 text-brand-600 dark:text-brand-400" aria-hidden="true" />
          Pathway Notices &amp; Scientific Context
        </h2>
        <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-slate-600 dark:text-slate-300">
          {summary.educational_notices.map((note, idx) => (
            <li key={idx}>{note}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}
