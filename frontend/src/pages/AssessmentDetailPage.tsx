import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { ArrowLeft, MessageSquareHeart } from "lucide-react";
import { ResultCard } from "../components/ResultCard";
import { LoadingBlock, StateNotice } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import type { AssessmentCreateResponse, AssessmentDetailResponse } from "../types/api";
import {
  BRFSS_AGE_LABELS,
  BRFSS_GENHLTH_LABELS,
  formatApiErrorMessage,
} from "../utils/labels";

function formatInputValue(key: string, val: number): string {
  if (key === "Age") {
    const label = BRFSS_AGE_LABELS[String(val)];
    return label ? `${val} (${label})` : String(val);
  }
  if (key === "GenHlth") {
    const label = BRFSS_GENHLTH_LABELS[String(val)];
    return label ? `${val} (${label})` : String(val);
  }
  return String(val);
}

export function AssessmentDetailPage() {
  const { assessmentId } = useParams<{ assessmentId: string }>();
  const location = useLocation();
  const { authorizedRequest } = useAuth();

  const initialCreated = (location.state as { createdResult?: AssessmentCreateResponse } | null)
    ?.createdResult;
  const [detail, setDetail] = useState<AssessmentDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!assessmentId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await authorizedRequest<AssessmentDetailResponse>(
        `/assessments/${assessmentId}`
      );
      setDetail(res);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load saved assessment."));
    } finally {
      setLoading(false);
    }
  }, [assessmentId, authorizedRequest]);

  useEffect(() => {
    let active = true;
    (async () => {
      if (!assessmentId) return;
      try {
        const res = await authorizedRequest<AssessmentDetailResponse>(
          `/assessments/${assessmentId}`
        );
        if (active) {
          setDetail(res);
        }
      } catch (err) {
        if (active) {
          setError(formatApiErrorMessage(err, "Could not load saved assessment."));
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
  }, [assessmentId, authorizedRequest]);

  if (loading && !initialCreated) {
    return <LoadingBlock label="Loading saved assessment and SHAP factors..." />;
  }

  if (error) {
    return (
      <div className="space-y-4">
        <Link
          to="/dashboard"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline dark:text-brand-300"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" /> Back to Dashboard
        </Link>
        <StateNotice tone="error" onRetry={loadDetail}>
          {error}
        </StateNotice>
      </div>
    );
  }

  const activeResult = detail?.result ?? initialCreated?.result;
  if (!activeResult) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link
          to="/dashboard"
          className="inline-flex min-h-[38px] items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline dark:text-brand-300"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" /> Back to Dashboard
        </Link>
        <Link
          to="/coach"
          state={{ assessmentId }}
          className="dp-btn-contrast inline-flex min-h-[40px] items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold"
        >
          <MessageSquareHeart className="h-4 w-4" aria-hidden="true" />
          Discuss Educational Next Steps with AI Coach
        </Link>
      </div>

      <ResultCard result={activeResult} />

      {detail && (
        <section className="dp-card p-6">
          <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">
            Saved Survey Input Snapshot
          </h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            Submitted {new Date(detail.created_at).toLocaleString()}
            {detail.height_cm && detail.weight_kg
              ? ` • Recorded Height/Weight: ${detail.height_cm} cm / ${detail.weight_kg} kg (BMI ${detail.bmi_used})`
              : ` • BMI ${detail.bmi_used}`}{" "}
            &bull; Artifact SHA-256: <code className="break-all">{detail.result.artifact_sha256}</code>
          </p>
          <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4 md:grid-cols-6">
            {Object.entries(detail.inputs).map(([key, val]) => (
              <div key={key} className="dp-surface-subtle rounded-lg border px-3 py-2">
                <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">{key}</div>
                <div className="tabular-nums text-sm font-semibold text-slate-900 dark:text-slate-100">
                  {formatInputValue(key, val)}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
