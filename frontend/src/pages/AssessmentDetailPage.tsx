import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { ArrowLeft, MessageSquareHeart } from "lucide-react";
import { ApiRequestError } from "../api/client";
import { ResultCard } from "../components/ResultCard";
import { useAuth } from "../context/AuthContext";
import type { AssessmentCreateResponse, AssessmentDetailResponse } from "../types/api";

export function AssessmentDetailPage() {
  const { assessmentId } = useParams<{ assessmentId: string }>();
  const location = useLocation();
  const { authorizedRequest } = useAuth();

  const initialCreated = (location.state as { createdResult?: AssessmentCreateResponse } | null)
    ?.createdResult;
  const [detail, setDetail] = useState<AssessmentDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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
          setError(err instanceof ApiRequestError ? err.message : "Could not load assessment.");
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
    return <p className="text-sm text-slate-600">Loading saved assessment...</p>;
  }

  if (error) {
    return (
      <div className="space-y-4">
        <Link to="/dashboard" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700">
          <ArrowLeft className="h-4 w-4" /> Back to Dashboard
        </Link>
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          {error}
        </div>
      </div>
    );
  }

  const activeResult = detail?.result ?? initialCreated?.result;
  if (!activeResult) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link to="/dashboard" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to Dashboard
        </Link>
        <Link
          to="/coach"
          state={{ assessmentId }}
          className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
        >
          <MessageSquareHeart className="h-4 w-4" />
          Discuss Educational Next Steps with AI Coach
        </Link>
      </div>

      <ResultCard result={activeResult} />

      {detail && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h3 className="text-base font-semibold text-slate-900">Saved Survey Input Snapshot</h3>
          <p className="mt-1 text-xs text-slate-500">
            Submitted {new Date(detail.created_at).toLocaleString()} &bull; Artifact SHA-256:{" "}
            <code className="break-all">{detail.result.artifact_sha256}</code>
          </p>
          <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4 md:grid-cols-6">
            {Object.entries(detail.inputs).map(([key, val]) => (
              <div key={key} className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2">
                <div className="text-[11px] font-medium text-slate-500">{key}</div>
                <div className="tabular-nums text-sm font-semibold text-slate-900">{val}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
