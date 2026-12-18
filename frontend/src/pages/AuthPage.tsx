import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle2, KeyRound, Lock, ShieldCheck } from "lucide-react";
import { apiRequest, ApiRequestError } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { CareStatus, ConsentType } from "../types/api";

type AuthMode = "login" | "register" | "reset";

const CARE_STATUS_OPTIONS: Array<{ value: CareStatus; label: string; hint: string }> = [
  {
    value: "none",
    label: "No known diabetes or prediabetes diagnosis",
    hint: "Eligible for adult (18+) experimental research ML assessment with consents.",
  },
  {
    value: "unsure",
    label: "Unsure of current diabetes status",
    hint: "Routes to educational clarification pathway encouraging lab evaluation; ML disabled.",
  },
  {
    value: "prediabetes",
    label: "Known prediabetes",
    hint: "Routes to prediabetes education & lifestyle pathway; ML disabled.",
  },
  {
    value: "diagnosed_type2",
    label: "Diagnosed Type 2 diabetes",
    hint: "Routes to diagnosed support pathway; ML disabled.",
  },
  {
    value: "diagnosed_type1",
    label: "Diagnosed Type 1 diabetes",
    hint: "Routes to diagnosed support pathway; ML disabled.",
  },
  {
    value: "diagnosed_gestational",
    label: "Diagnosed gestational diabetes",
    hint: "Routes to diagnosed support pathway; ML disabled.",
  },
  {
    value: "diagnosed_other",
    label: "Other diagnosed diabetes subtype",
    hint: "Routes to diagnosed support pathway; ML disabled.",
  },
];

export function AuthPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [isAdult, setIsAdult] = useState<boolean>(true);
  const [careStatus, setCareStatus] = useState<CareStatus>("none");

  // Explicit unchecked-by-default consents — zero auto-granting.
  const [privacyAccepted, setPrivacyAccepted] = useState(false);
  const [mlConsentAccepted, setMlConsentAccepted] = useState(false);
  const [coachConsentAccepted, setCoachConsentAccepted] = useState(false);

  // Password reset state
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [resetNotice, setResetNotice] = useState<string | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      navigate("/dashboard");
    } catch (err) {
      setErrorMsg(err instanceof ApiRequestError ? err.message : "Unable to sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (!privacyAccepted) {
      setErrorMsg("Explicit acceptance of the Privacy Policy is required to create an account.");
      return;
    }
    const consents: Array<{ consent_type: ConsentType; policy_version: string; accepted: boolean }> = [
      { consent_type: "privacy_policy", policy_version: "2026.1", accepted: true },
    ];
    if (mlConsentAccepted) {
      consents.push({ consent_type: "research_ml_disclaimer", policy_version: "2026.1", accepted: true });
    }
    if (coachConsentAccepted) {
      consents.push({ consent_type: "ai_coach_disclaimer", policy_version: "2026.1", accepted: true });
    }

    setSubmitting(true);
    try {
      await register({
        email: email.trim(),
        password,
        display_name: displayName.trim() ? displayName.trim() : null,
        is_adult_attested: isAdult,
        diabetes_care_status: careStatus,
        consents,
      });
      navigate("/dashboard");
    } catch (err) {
      setErrorMsg(err instanceof ApiRequestError ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setResetNotice(null);
    setSubmitting(true);
    try {
      const res = await apiRequest<{ message: string }>("/auth/password-reset/request", {
        method: "POST",
        body: { email: email.trim() },
      });
      setResetNotice(res.message);
    } catch (err) {
      setErrorMsg(err instanceof ApiRequestError ? err.message : "Reset request failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setResetNotice(null);
    setSubmitting(true);
    try {
      const res = await apiRequest<{ message: string }>("/auth/password-reset/confirm", {
        method: "POST",
        body: { token: resetToken.trim(), new_password: newPassword },
      });
      setResetNotice(`${res.message} You may now sign in with your updated password.`);
      setResetToken("");
      setNewPassword("");
    } catch (err) {
      setErrorMsg(err instanceof ApiRequestError ? err.message : "Password reset confirmation failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-brand-50/40 to-slate-100 px-4 py-10">
      <div className="mx-auto grid max-w-5xl gap-8 lg:grid-cols-12 lg:items-start">
        <section className="space-y-6 lg:col-span-5 lg:pt-4">
          <div className="inline-flex items-center gap-2 rounded-full border border-brand-200 bg-white px-3 py-1 text-xs font-semibold text-brand-800 shadow-sm">
            <ShieldCheck className="h-4 w-4 text-brand-600" />
            University Research &amp; Health Literacy Platform
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
            DiaPrevent
          </h1>
          <p className="text-base leading-relaxed text-slate-600">
            Explore how cross-sectional lifestyle, health-status, and demographic indicators relate to diabetes-related status in U.S. adult BRFSS survey data, supported by transparent SHAP explanations and citation-grounded educational coaching.
          </p>

          <div className="space-y-3 rounded-2xl border border-amber-200 bg-amber-50/80 p-4 text-sm text-amber-950">
            <div className="flex items-center gap-2 font-semibold">
              <AlertTriangle className="h-4 w-4 text-amber-700" />
              Important Scientific Boundaries
            </div>
            <ul className="list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-amber-900">
              <li>Adult-only (18+) cross-sectional survey research model — never validated for youth under 18.</li>
              <li>Positive training labels combine self-reported prediabetes and diabetes (13.93% prevalence).</li>
              <li>Never outputs clinical diagnoses, personal risk percentages, or future-onset forecasts.</li>
              <li>Users with unsure status, prediabetes, or diagnosed diabetes receive tailored educational pathways instead of ML screening.</li>
            </ul>
          </div>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8 lg:col-span-7">
          <div className="mb-6 flex gap-2 border-b border-slate-200 pb-3">
            {(
              [
                ["login", "Sign In"],
                ["register", "Create Account"],
                ["reset", "Reset Password"],
              ] as Array<[AuthMode, string]>
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => {
                  setMode(key);
                  setErrorMsg(null);
                  setResetNotice(null);
                }}
                className={`rounded-lg px-3.5 py-2 text-sm font-semibold transition ${
                  mode === key
                    ? "bg-brand-600 text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {errorMsg && (
            <div
              role="alert"
              className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900"
            >
              {errorMsg}
            </div>
          )}

          {resetNotice && (
            <div className="mb-4 flex items-start gap-2 rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-900">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-700" />
              <span>{resetNotice}</span>
            </div>
          )}

          {mode === "login" && (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label htmlFor="login-email" className="block text-sm font-medium text-slate-700">
                  Email Address
                </label>
                <input
                  id="login-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                  placeholder="you@example.edu"
                />
              </div>

              <div>
                <label htmlFor="login-password" className="block text-sm font-medium text-slate-700">
                  Password
                </label>
                <input
                  id="login-password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
              >
                <Lock className="h-4 w-4" />
                {submitting ? "Signing in..." : "Sign In"}
              </button>
            </form>
          )}

          {mode === "register" && (
            <form onSubmit={handleRegister} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="reg-email" className="block text-sm font-medium text-slate-700">
                    Email Address
                  </label>
                  <input
                    id="reg-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-brand-600 focus:outline-none"
                    placeholder="alex@example.edu"
                  />
                </div>
                <div>
                  <label htmlFor="reg-name" className="block text-sm font-medium text-slate-700">
                    Display Name (Optional)
                  </label>
                  <input
                    id="reg-name"
                    type="text"
                    maxLength={100}
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-brand-600 focus:outline-none"
                    placeholder="Alex"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="reg-password" className="block text-sm font-medium text-slate-700">
                  Password (12–128 characters)
                </label>
                <input
                  id="reg-password"
                  type="password"
                  required
                  minLength={12}
                  maxLength={128}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-brand-600 focus:outline-none"
                />
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-2">
                <span className="block text-sm font-semibold text-slate-800">Age Cohort Attestation</span>
                <div className="flex flex-col gap-2 sm:flex-row sm:gap-4">
                  <label className="flex items-center gap-2 text-sm text-slate-700">
                    <input
                      type="radio"
                      name="age-cohort"
                      checked={isAdult === true}
                      onChange={() => setIsAdult(true)}
                    />
                    I am 18 years or older
                  </label>
                  <label className="flex items-center gap-2 text-sm text-slate-700">
                    <input
                      type="radio"
                      name="age-cohort"
                      checked={isAdult === false}
                      onChange={() => setIsAdult(false)}
                    />
                    I am under 18 (Youth Educational Mode)
                  </label>
                </div>
              </div>

              <div>
                <label htmlFor="reg-care-status" className="block text-sm font-medium text-slate-700">
                  Current Diabetes Care Status
                </label>
                <select
                  id="reg-care-status"
                  value={careStatus}
                  onChange={(e) => setCareStatus(e.target.value as CareStatus)}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm focus:border-brand-600 focus:outline-none"
                >
                  {CARE_STATUS_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                <p className="mt-1 text-xs text-slate-500">
                  {CARE_STATUS_OPTIONS.find((o) => o.value === careStatus)?.hint}
                </p>
              </div>

              <div className="space-y-2.5 rounded-xl border border-slate-200 p-3.5 text-sm">
                <p className="font-semibold text-slate-800">Explicit Consents</p>
                <label className="flex items-start gap-2.5">
                  <input
                    type="checkbox"
                    checked={privacyAccepted}
                    onChange={(e) => setPrivacyAccepted(e.target.checked)}
                    className="mt-1"
                  />
                  <span>
                    <strong>Privacy Policy (Required, v2026.1):</strong> I consent to secure local account &amp; survey storage and understand I can export or delete my account at any time.
                  </span>
                </label>
                <label className="flex items-start gap-2.5">
                  <input
                    type="checkbox"
                    checked={mlConsentAccepted}
                    onChange={(e) => setMlConsentAccepted(e.target.checked)}
                    className="mt-1"
                  />
                  <span>
                    <strong>Research ML Disclaimer (Optional, v2026.1):</strong> I understand the BRFSS model is experimental, cross-sectional, and not a clinical diagnosis.
                  </span>
                </label>
                <label className="flex items-start gap-2.5">
                  <input
                    type="checkbox"
                    checked={coachConsentAccepted}
                    onChange={(e) => setCoachConsentAccepted(e.target.checked)}
                    className="mt-1"
                  />
                  <span>
                    <strong>AI Health Coach Disclaimer (Optional, v2026.1):</strong> I understand AI Coach responses are educational only and exclude personal identifiers when calling a configured provider.
                  </span>
                </label>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
              >
                {submitting ? "Creating account..." : "Create Account"}
              </button>
            </form>
          )}

          {mode === "reset" && (
            <div className="space-y-6">
              <form onSubmit={handleResetRequest} className="space-y-3">
                <h2 className="text-sm font-semibold text-slate-800">1. Request Password Reset Token</h2>
                <div>
                  <label htmlFor="reset-email" className="block text-sm font-medium text-slate-700">
                    Account Email
                  </label>
                  <input
                    id="reset-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
                    placeholder="Account email"
                  />
                </div>
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-2 rounded-xl bg-slate-800 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-900 disabled:opacity-50"
                >
                  <KeyRound className="h-4 w-4" />
                  Send Reset Request
                </button>
              </form>

              <form onSubmit={handleResetConfirm} className="space-y-3 border-t border-slate-200 pt-5">
                <h2 className="text-sm font-semibold text-slate-800">2. Confirm Reset Token</h2>
                <div>
                  <label htmlFor="reset-token" className="block text-sm font-medium text-slate-700">
                    Single-Use Reset Token
                  </label>
                  <input
                    id="reset-token"
                    type="text"
                    required
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
                    placeholder="Paste single-use reset token"
                  />
                </div>
                <div>
                  <label htmlFor="reset-new-password" className="block text-sm font-medium text-slate-700">
                    New Password (12–128 characters)
                  </label>
                  <input
                    id="reset-new-password"
                    type="password"
                    required
                    minLength={12}
                    maxLength={128}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
                    placeholder="New password (12-128 chars)"
                  />
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <button
                    type="submit"
                    disabled={submitting}
                    className="inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
                  >
                    Update Password
                  </button>
                  <button
                    type="button"
                    onClick={() => setMode("login")}
                    className="text-sm font-semibold text-brand-700 hover:underline"
                  >
                    Back to Sign In
                  </button>
                </div>
              </form>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
