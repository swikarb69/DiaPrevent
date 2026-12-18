import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle2, Download, ShieldAlert, Trash2 } from "lucide-react";
import { ApiRequestError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { CareStatus, ConsentListResponse, ConsentType } from "../types/api";

const CONSENT_LABELS: Record<ConsentType, { title: string; summary: string }> = {
  privacy_policy: {
    title: "Privacy Policy",
    summary: "Account storage, privacy export, and deletion rights.",
  },
  research_ml_disclaimer: {
    title: "Research ML Disclaimer",
    summary: "Authorizes experimental adult BRFSS XGBoost assessment.",
  },
  ai_coach_disclaimer: {
    title: "AI Health Coach Disclaimer",
    summary: "Authorizes minimized educational prompts to configured AI Coach provider.",
  },
};

export function SettingsPage() {
  const { profile, authorizedRequest, refreshProfile, clearSession } = useAuth();
  const navigate = useNavigate();

  const [displayName, setDisplayName] = useState(profile?.display_name ?? "");
  const [preferredUnits, setPreferredUnits] = useState<"metric" | "imperial">(
    profile?.preferred_units ?? "metric"
  );
  const [careStatus, setCareStatus] = useState<CareStatus>(
    profile?.diabetes_care_status ?? "none"
  );
  const [consents, setConsents] = useState<ConsentListResponse | null>(null);

  const [deletePassword, setDeletePassword] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const loadConsents = async () => {
    try {
      const c = await authorizedRequest<ConsentListResponse>("/privacy/consents");
      setConsents(c);
    } catch {
      // ignore if loading initially
    }
  };

  useEffect(() => {
    if (profile) {
      setDisplayName(profile.display_name ?? "");
      setPreferredUnits(profile.preferred_units);
      setCareStatus(profile.diabetes_care_status);
    }
    loadConsents();
  }, [profile]);

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      await authorizedRequest("/profile", {
        method: "PATCH",
        body: {
          display_name: displayName.trim() ? displayName.trim() : null,
          preferred_units: preferredUnits,
          diabetes_care_status: careStatus,
        },
      });
      await refreshProfile();
      setStatusMsg("Profile and pathway settings updated.");
    } catch (err) {
      setErrorMsg(err instanceof ApiRequestError ? err.message : "Failed to save profile.");
    } finally {
      setSaving(false);
    }
  };

  const handleToggleConsent = async (consentType: ConsentType, accepted: boolean) => {
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      await authorizedRequest("/privacy/consents", {
        method: "POST",
        body: {
          consent_type: consentType,
          policy_version: "2026.1",
          accepted,
        },
      });
      await refreshProfile();
      await loadConsents();
      setStatusMsg(`Recorded ${consentType}: ${accepted ? "Accepted" : "Revoked"}.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiRequestError ? err.message : "Could not update consent.");
    }
  };

  const handleExport = async () => {
    setErrorMsg(null);
    try {
      const data = await authorizedRequest<Record<string, unknown>>("/privacy/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "diaprevent-data-export.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setStatusMsg("Downloaded privacy data export JSON.");
    } catch (err) {
      setErrorMsg(err instanceof ApiRequestError ? err.message : "Privacy export failed.");
    }
  };

  const handleDeleteAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setDeleting(true);
    try {
      await authorizedRequest<void>("/privacy/account", {
        method: "DELETE",
        body: { password: deletePassword },
      });
      clearSession();
      navigate("/auth");
    } catch (err) {
      setErrorMsg(err instanceof ApiRequestError ? err.message : "Account deletion failed.");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold tracking-tight text-slate-900">
        Profile, Consents &amp; Privacy
      </h1>

      {statusMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-900">
          <CheckCircle2 className="h-4 w-4 text-brand-700" />
          <span>{statusMsg}</span>
        </div>
      )}

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
          {errorMsg}
        </div>
      )}

      <form onSubmit={handleProfileSave} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h2 className="text-base font-semibold text-slate-900">Account Profile &amp; Care Status</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label htmlFor="set-name" className="block text-sm font-medium text-slate-700">
              Display Name
            </label>
            <input
              id="set-name"
              type="text"
              maxLength={100}
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="set-units" className="block text-sm font-medium text-slate-700">
              Preferred Units
            </label>
            <select
              id="set-units"
              value={preferredUnits}
              onChange={(e) => setPreferredUnits(e.target.value as "metric" | "imperial")}
              className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="metric">Metric (cm / kg)</option>
              <option value="imperial">Imperial (in / lb)</option>
            </select>
          </div>
          <div>
            <label htmlFor="set-care" className="block text-sm font-medium text-slate-700">
              Diabetes Care Status
            </label>
            <select
              id="set-care"
              value={careStatus}
              onChange={(e) => setCareStatus(e.target.value as CareStatus)}
              className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="none">No known diabetes or prediabetes</option>
              <option value="unsure">Unsure of current status</option>
              <option value="prediabetes">Known prediabetes</option>
              <option value="diagnosed_type2">Diagnosed Type 2</option>
              <option value="diagnosed_type1">Diagnosed Type 1</option>
              <option value="diagnosed_gestational">Diagnosed Gestational</option>
              <option value="diagnosed_other">Diagnosed Other</option>
            </select>
          </div>
        </div>
        <button
          type="submit"
          disabled={saving}
          className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
        >
          {saving ? "Saving..." : "Save Profile"}
        </button>
      </form>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h2 className="text-base font-semibold text-slate-900">Consent Controls (Append-Only Ledger)</h2>
        <div className="space-y-3">
          {(Object.keys(CONSENT_LABELS) as ConsentType[]).map((ctype) => {
            const currentAccepted = Boolean(profile?.consents?.[ctype]?.accepted);
            return (
              <div key={ctype} className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 p-4">
                <div>
                  <p className="text-sm font-semibold text-slate-900">
                    {CONSENT_LABELS[ctype].title} —{" "}
                    <span className={currentAccepted ? "text-brand-700" : "text-slate-500"}>
                      {currentAccepted ? "Accepted" : "Not Accepted / Revoked"}
                    </span>
                  </p>
                  <p className="text-xs text-slate-500">{CONSENT_LABELS[ctype].summary}</p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => handleToggleConsent(ctype, true)}
                    className="rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700"
                  >
                    Accept
                  </button>
                  <button
                    type="button"
                    onClick={() => handleToggleConsent(ctype, false)}
                    className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    Revoke
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {consents && consents.history.length > 0 && (
          <details className="pt-2 text-xs text-slate-600">
            <summary className="cursor-pointer font-semibold text-slate-700">
              View Consent Audit Ledger ({consents.history.length} records)
            </summary>
            <ul className="mt-2 space-y-1">
              {consents.history.map((item) => (
                <li key={item.id} className="tabular-nums">
                  {new Date(item.recorded_at).toLocaleString()} &bull; <code>{item.consent_type}</code> v{item.policy_version} &rarr;{" "}
                  <strong>{item.accepted ? "accepted" : "revoked"}</strong>
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-3">
          <h2 className="text-base font-semibold text-slate-900">Export Personal Data</h2>
          <p className="text-xs text-slate-600">
            Download a JSON archive of your account, profile, consent ledger, saved assessments, and AI Coach threads (never includes password hashes or session token secrets).
          </p>
          <button
            type="button"
            onClick={handleExport}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
          >
            <Download className="h-4 w-4" />
            Download Privacy Export (.json)
          </button>
        </div>

        <form onSubmit={handleDeleteAccount} className="rounded-2xl border border-rose-200 bg-rose-50/50 p-6 shadow-sm space-y-3">
          <h2 className="flex items-center gap-2 text-base font-semibold text-rose-900">
            <ShieldAlert className="h-4 w-4" />
            Irreversible Account Deletion
          </h2>
          <p className="text-xs text-rose-800">
            Re-enter your password to permanently delete your profile, sessions, assessments, and coach messages. Anonymized non-PHI audit entries are retained cleanly.
          </p>
          <div>
            <label htmlFor="delete-account-password" className="block text-xs font-medium text-rose-900">
              Current Password Confirmation
            </label>
            <input
              id="delete-account-password"
              type="password"
              required
              value={deletePassword}
              onChange={(e) => setDeletePassword(e.target.value)}
              placeholder="Confirm current password"
              className="mt-1 w-full rounded-xl border border-rose-300 bg-white px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={deleting}
            className="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-800 disabled:opacity-50"
          >
            <Trash2 className="h-4 w-4" />
            {deleting ? "Deleting Account..." : "Permanently Delete Account"}
          </button>
        </form>
      </div>
    </div>
  );
}
