import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Download, Settings, ShieldAlert, Trash2 } from "lucide-react";
import { PageHeader, StateNotice } from "../components/ui";
import { ThemeToggle } from "../components/ThemeToggle";
import { useAuth } from "../context/AuthContext";
import type { CareStatus, ConsentListResponse, ConsentType } from "../types/api";
import { BRFSS_AGE_LABELS, formatApiErrorMessage, formatPathway } from "../utils/labels";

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
  const [ageDefault, setAgeDefault] = useState<string>(
    profile?.age_bracket_default ? String(profile.age_bracket_default) : ""
  );
  const [sexDefault, setSexDefault] = useState<string>(
    profile?.sex_default !== null && profile?.sex_default !== undefined
      ? String(profile.sex_default)
      : ""
  );
  const [consents, setConsents] = useState<ConsentListResponse | null>(null);
  const [consentsError, setConsentsError] = useState<string | null>(null);

  const [deletePassword, setDeletePassword] = useState("");
  const [deleteConfirmed, setDeleteConfirmed] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [busyConsent, setBusyConsent] = useState<ConsentType | null>(null);
  const [exporting, setExporting] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const loadConsents = useCallback(async () => {
    setConsentsError(null);
    try {
      const c = await authorizedRequest<ConsentListResponse>("/privacy/consents");
      setConsents(c);
    } catch (err) {
      setConsentsError(formatApiErrorMessage(err, "Could not load consent history."));
    }
  }, [authorizedRequest]);

  useEffect(() => {
    if (profile) {
      setDisplayName(profile.display_name ?? "");
      setPreferredUnits(profile.preferred_units);
      setCareStatus(profile.diabetes_care_status);
      setAgeDefault(profile.age_bracket_default ? String(profile.age_bracket_default) : "");
      setSexDefault(
        profile.sex_default !== null && profile.sex_default !== undefined
          ? String(profile.sex_default)
          : ""
      );
    }
    void loadConsents();
  }, [loadConsents, profile]);

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (saving) return;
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
          age_bracket_default: ageDefault ? Number(ageDefault) : null,
          sex_default: sexDefault !== "" ? Number(sexDefault) : null,
        },
      });
      await refreshProfile();
      setStatusMsg("Profile and pathway settings updated.");
    } catch (err) {
      setErrorMsg(formatApiErrorMessage(err, "Failed to save profile."));
    } finally {
      setSaving(false);
    }
  };

  const handleToggleConsent = async (consentType: ConsentType, accepted: boolean) => {
    if (busyConsent) return;
    setBusyConsent(consentType);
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
      setErrorMsg(formatApiErrorMessage(err, "Could not update consent."));
    } finally {
      setBusyConsent(null);
    }
  };

  const handleExport = async () => {
    if (exporting) return;
    setExporting(true);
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
      setErrorMsg(formatApiErrorMessage(err, "Privacy export failed."));
    } finally {
      setExporting(false);
    }
  };

  const handleDeleteAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    if (deleting) return;
    setErrorMsg(null);
    if (!deleteConfirmed) {
      setErrorMsg("Confirm the irreversible deletion acknowledgment checkbox before deleting your account.");
      return;
    }
    setDeleting(true);
    try {
      await authorizedRequest<void>("/privacy/account", {
        method: "DELETE",
        body: { password: deletePassword },
      });
      clearSession();
      navigate("/auth");
    } catch (err) {
      setErrorMsg(formatApiErrorMessage(err, "Account deletion failed."));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        icon={<Settings className="h-6 w-6 text-brand-600 dark:text-brand-400" aria-hidden="true" />}
        title="Profile, Consents & Privacy"
        subtitle={
          profile ? (
            <span>
              Signed in as <strong className="text-slate-900 dark:text-slate-100">{profile.email}</strong> &bull; Active pathway:{" "}
              <strong className="text-slate-800 dark:text-slate-200">{formatPathway(profile.pathway)}</strong> &bull; Cohort:{" "}
              <strong>{profile.is_adult ? "Adult (18+)" : "Youth (<18)"}</strong>
            </span>
          ) : undefined
        }
      />

      {statusMsg && <StateNotice tone="success">{statusMsg}</StateNotice>}
      {errorMsg && <StateNotice tone="error">{errorMsg}</StateNotice>}

      <section className="dp-card space-y-3 p-6">
        <div>
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
            Appearance &amp; Theme
          </h2>
          <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">
            Choose Light, Dark, or System appearance. Saved locally on this browser and never sent to external AI services.
          </p>
        </div>
        <ThemeToggle variant="full" />
      </section>

      <form onSubmit={handleProfileSave} className="dp-card space-y-5 p-6">
        <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
          Account Preferences &amp; Care Status
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label htmlFor="set-name" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
              Display Name
            </label>
            <input
              id="set-name"
              type="text"
              maxLength={100}
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Optional display name"
              className="dp-input mt-1 py-2"
            />
          </div>
          <div>
            <label htmlFor="set-units" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
              Preferred Units
            </label>
            <select
              id="set-units"
              value={preferredUnits}
              onChange={(e) => setPreferredUnits(e.target.value as "metric" | "imperial")}
              className="dp-input mt-1 py-2"
            >
              <option value="metric">Metric (cm / kg)</option>
              <option value="imperial">Imperial (ft/in / lb)</option>
            </select>
          </div>
          <div>
            <label htmlFor="set-care" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
              Diabetes Care Status
            </label>
            <select
              id="set-care"
              value={careStatus}
              onChange={(e) => setCareStatus(e.target.value as CareStatus)}
              className="dp-input mt-1 py-2"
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
          <div>
            <label htmlFor="set-age-default" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
              Default Survey Age Bracket
            </label>
            <select
              id="set-age-default"
              value={ageDefault}
              onChange={(e) => setAgeDefault(e.target.value)}
              className="dp-input mt-1 py-2"
            >
              <option value="">Not set</option>
              {Object.entries(BRFSS_AGE_LABELS).map(([code, label]) => (
                <option key={code} value={code}>
                  {code} — {label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="set-sex-default" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
              Default Survey Sex Code
            </label>
            <select
              id="set-sex-default"
              value={sexDefault}
              onChange={(e) => setSexDefault(e.target.value)}
              className="dp-input mt-1 py-2"
            >
              <option value="">Not set</option>
              <option value="0">0 — Female</option>
              <option value="1">1 — Male</option>
            </select>
          </div>
        </div>
        <button type="submit" disabled={saving} className="dp-btn-primary">
          {saving ? "Saving..." : "Save Profile"}
        </button>
      </form>

      <section className="dp-card space-y-4 p-6">
        <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
          Consent Controls (Append-Only Ledger)
        </h2>
        {consentsError && (
          <StateNotice tone="error" onRetry={loadConsents}>
            {consentsError}
          </StateNotice>
        )}
        <div className="space-y-3">
          {(Object.keys(CONSENT_LABELS) as ConsentType[]).map((ctype) => {
            const currentAccepted = Boolean(profile?.consents?.[ctype]?.accepted);
            const isBusy = busyConsent === ctype;
            return (
              <div
                key={ctype}
                className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 p-4 dark:border-slate-700"
              >
                <div>
                  <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {CONSENT_LABELS[ctype].title} &mdash;{" "}
                    <span className={currentAccepted ? "text-brand-700 dark:text-brand-300" : "text-slate-600 dark:text-slate-400"}>
                      {currentAccepted ? "Accepted" : "Not Accepted / Revoked"}
                    </span>
                  </p>
                  <p className="text-xs text-slate-600 dark:text-slate-300">{CONSENT_LABELS[ctype].summary}</p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={Boolean(busyConsent)}
                    onClick={() => handleToggleConsent(ctype, true)}
                    className="min-h-[36px] rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50 dark:bg-brand-500 dark:text-slate-950 dark:hover:bg-brand-400"
                  >
                    {isBusy ? "Saving..." : "Accept"}
                  </button>
                  <button
                    type="button"
                    disabled={Boolean(busyConsent)}
                    onClick={() => handleToggleConsent(ctype, false)}
                    className="min-h-[36px] rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    {isBusy ? "Saving..." : "Revoke"}
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {consents && consents.history.length > 0 && (
          <details className="pt-2 text-xs text-slate-600 dark:text-slate-300">
            <summary className="cursor-pointer font-semibold text-slate-700 dark:text-slate-200">
              View Consent Audit Ledger ({consents.history.length} records)
            </summary>
            <ul className="mt-2 space-y-1">
              {consents.history.map((item) => (
                <li key={item.id} className="tabular-nums">
                  {new Date(item.recorded_at).toLocaleString()} &bull; <code>{item.consent_type}</code>{" "}
                  v{item.policy_version} &rarr;{" "}
                  <strong>{item.accepted ? "accepted" : "revoked"}</strong>
                </li>
              ))}
            </ul>
          </details>
        )}
      </section>

      <div className="grid gap-6 md:grid-cols-2">
        <section className="dp-card space-y-3 p-6">
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Export Personal Data</h2>
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            Download a JSON archive of your account, profile, consent ledger, saved assessments, and AI Coach threads (never includes password hashes or session token secrets).
          </p>
          <button
            type="button"
            disabled={exporting}
            onClick={handleExport}
            className="dp-btn-secondary"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            {exporting ? "Preparing Export..." : "Download Privacy Export (.json)"}
          </button>
        </section>

        <form
          onSubmit={handleDeleteAccount}
          className="space-y-3 rounded-2xl border border-rose-200 bg-rose-50/50 p-6 shadow-sm dark:border-rose-800/70 dark:bg-rose-950/35"
        >
          <h2 className="flex items-center gap-2 text-base font-semibold text-rose-900 dark:text-rose-200">
            <ShieldAlert className="h-4 w-4" aria-hidden="true" />
            Irreversible Account Deletion
          </h2>
          <p className="text-xs leading-relaxed text-rose-800 dark:text-rose-300">
            Re-enter your password and confirm below to permanently delete your profile, sessions, assessments, and coach messages. Anonymized non-PHI audit entries are retained cleanly.
          </p>
          <div>
            <label htmlFor="delete-account-password" className="block text-xs font-medium text-rose-900 dark:text-rose-200">
              Current Password Confirmation <span aria-hidden="true">*</span>
            </label>
            <input
              id="delete-account-password"
              type="password"
              autoComplete="current-password"
              required
              value={deletePassword}
              onChange={(e) => setDeletePassword(e.target.value)}
              placeholder="Confirm current password"
              className="dp-input mt-1 border-rose-300 py-2 focus:border-rose-600 focus:ring-rose-500/20 dark:border-rose-700/80 dark:focus:border-rose-400"
            />
          </div>
          <label className="flex items-start gap-2 text-xs font-medium text-rose-900 dark:text-rose-200">
            <input
              type="checkbox"
              checked={deleteConfirmed}
              onChange={(e) => setDeleteConfirmed(e.target.checked)}
              className="mt-0.5"
            />
            <span>I understand this permanently deletes my account and saved records.</span>
          </label>
          <button
            type="submit"
            disabled={deleting || !deleteConfirmed || !deletePassword}
            className="inline-flex min-h-[40px] items-center gap-2 rounded-xl bg-rose-700 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-800 disabled:cursor-not-allowed disabled:opacity-50 dark:bg-rose-600 dark:hover:bg-rose-500"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" />
            {deleting ? "Deleting Account..." : "Permanently Delete Account"}
          </button>
        </form>
      </div>
    </div>
  );
}
