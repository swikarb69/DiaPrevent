import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Eye, EyeOff, KeyRound, Lock, ShieldCheck } from "lucide-react";
import { apiRequest } from "../api/client";
import { StateNotice } from "../components/ui";
import { ThemeToggle } from "../components/ThemeToggle";
import { useAuth } from "../context/AuthContext";
import type { CareStatus, ConsentType } from "../types/api";
import { formatApiErrorMessage } from "../utils/labels";

type AuthMode = "login" | "register" | "reset";

const CARE_STATUS_OPTIONS: Array<{ value: CareStatus; label: string; hint: string }> = [
  {
    value: "none",
    label: "No known diabetes or prediabetes diagnosis",
    hint: "Eligible for adult (18+) experimental research ML assessment once consents are accepted.",
  },
  {
    value: "unsure",
    label: "Unsure of current diabetes status",
    hint: "Routes to educational clarification pathway encouraging clinical lab evaluation; ML disabled.",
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
  const [searchParams, setSearchParams] = useSearchParams();

  const [mode, setMode] = useState<AuthMode>(() =>
    searchParams.get("mode") === "reset" ? "reset" : "login"
  );
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [displayName, setDisplayName] = useState("");
  const [isAdult, setIsAdult] = useState<boolean>(true);
  const [careStatus, setCareStatus] = useState<CareStatus>("none");

  // Explicit unchecked-by-default consents — zero auto-granting.
  const [privacyAccepted, setPrivacyAccepted] = useState(false);
  const [mlConsentAccepted, setMlConsentAccepted] = useState(false);
  const [coachConsentAccepted, setCoachConsentAccepted] = useState(false);

  // Password reset state
  const [resetToken, setResetToken] = useState(() => searchParams.get("token") ?? "");
  const [newPassword, setNewPassword] = useState("");
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [resetNotice, setResetNotice] = useState<string | null>(null);

  useEffect(() => {
    // Strip reset token/mode query parameters immediately so tokens do not persist in browser history.
    if (searchParams.has("token") || searchParams.has("mode")) {
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    setErrorMsg(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      navigate("/dashboard");
    } catch (err) {
      setErrorMsg(formatApiErrorMessage(err, "Unable to sign in. Check your credentials."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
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
      setErrorMsg(formatApiErrorMessage(err, "Registration failed. Review your inputs and try again."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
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
      setErrorMsg(formatApiErrorMessage(err, "Reset request failed."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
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
      setErrorMsg(formatApiErrorMessage(err, "Password reset confirmation failed."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="dp-canvas min-h-screen border-t-4 border-brand-600 px-4 py-6 dark:border-brand-400 sm:py-10">
      <div className="mx-auto mb-6 flex max-w-5xl items-center justify-end">
        <ThemeToggle variant="compact" />
      </div>
      <div className="mx-auto grid max-w-5xl gap-8 lg:grid-cols-12 lg:items-start">
        <section className="space-y-6 lg:col-span-5 lg:pt-3">
          <div className="inline-flex items-center gap-2 rounded-full border border-brand-200 bg-white px-3 py-1 text-xs font-semibold text-brand-800 shadow-sm dark:border-brand-800/80 dark:bg-slate-900 dark:text-brand-200">
            <ShieldCheck className="h-4 w-4 text-brand-600 dark:text-brand-400" aria-hidden="true" />
            University Research &amp; Health Literacy Platform
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-slate-100 sm:text-4xl">
            DiaPrevent
          </h1>
          <p className="text-base leading-relaxed text-slate-600 dark:text-slate-300">
            Explore how cross-sectional lifestyle, health-status, and demographic indicators relate to diabetes-related status in U.S. adult BRFSS survey data, supported by transparent SHAP explanations and citation-grounded educational coaching.
          </p>

          <div className="space-y-3 rounded-2xl border border-amber-200 bg-amber-50/90 p-4 text-sm text-amber-950 dark:border-amber-800/70 dark:bg-amber-950/40 dark:text-amber-100">
            <div className="flex items-center gap-2 font-semibold">
              <AlertTriangle className="h-4 w-4 text-amber-700 dark:text-amber-300" aria-hidden="true" />
              Important Scientific Boundaries
            </div>
            <ul className="list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-amber-900 dark:text-amber-200">
              <li>Adult-only (18+) cross-sectional survey research model — never validated for youth under 18.</li>
              <li>Positive training labels combine self-reported prediabetes and diabetes (13.93% prevalence).</li>
              <li>Never outputs clinical diagnoses, personal risk percentages, or future-onset forecasts.</li>
              <li>Users with unsure status, prediabetes, or diagnosed diabetes receive tailored educational pathways instead of ML screening.</li>
            </ul>
          </div>
        </section>

        <section className="dp-card p-6 sm:p-8 lg:col-span-7">
          <div
            aria-label="Authentication Mode"
            className="mb-6 flex flex-wrap gap-2 border-b border-slate-200 pb-3 dark:border-slate-700"
          >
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
                aria-pressed={mode === key}
                onClick={() => {
                  setMode(key);
                  setErrorMsg(null);
                  setResetNotice(null);
                }}
                className={`min-h-[40px] rounded-lg px-3.5 py-2 text-sm font-semibold transition ${
                  mode === key
                    ? "bg-brand-600 text-white dark:bg-brand-500 dark:text-slate-950"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {errorMsg && (
            <div className="mb-4">
              <StateNotice tone="error">{errorMsg}</StateNotice>
            </div>
          )}

          {resetNotice && (
            <div
              role="status"
              aria-live="polite"
              className="mb-4 flex items-start gap-2 rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-900 dark:border-brand-800/70 dark:bg-brand-950/50 dark:text-brand-100"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-700 dark:text-brand-300" aria-hidden="true" />
              <span>{resetNotice}</span>
            </div>
          )}

          {mode === "login" && (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label htmlFor="login-email" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                  Email Address <span className="text-rose-700 dark:text-rose-400" aria-hidden="true">*</span>
                </label>
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  required
                  aria-invalid={Boolean(errorMsg)}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="dp-input mt-1"
                  placeholder="you@example.edu"
                />
              </div>

              <div>
                <label htmlFor="login-password" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                  Password <span className="text-rose-700 dark:text-rose-400" aria-hidden="true">*</span>
                </label>
                <div className="relative mt-1">
                  <input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    required
                    aria-invalid={Boolean(errorMsg)}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="dp-input pr-11"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? "Hide entered characters" : "Reveal entered characters"}
                    className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <button type="submit" disabled={submitting} className="dp-btn-primary w-full">
                <Lock className="h-4 w-4" aria-hidden="true" />
                {submitting ? "Signing in..." : "Sign In"}
              </button>
            </form>
          )}

          {mode === "register" && (
            <form onSubmit={handleRegister} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="reg-email" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Email Address <span className="text-rose-700 dark:text-rose-400" aria-hidden="true">*</span>
                  </label>
                  <input
                    id="reg-email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="dp-input mt-1"
                    placeholder="alex@example.edu"
                  />
                </div>
                <div>
                  <label htmlFor="reg-name" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Display Name (Optional)
                  </label>
                  <input
                    id="reg-name"
                    type="text"
                    autoComplete="name"
                    maxLength={100}
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    className="dp-input mt-1"
                    placeholder="Alex"
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between gap-2">
                  <label htmlFor="reg-password" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Password (12–128 characters) <span className="text-rose-700 dark:text-rose-400" aria-hidden="true">*</span>
                  </label>
                  <span className="tabular-nums text-xs text-slate-500 dark:text-slate-400">
                    {password.length} / 12+ chars
                  </span>
                </div>
                <div className="relative mt-1">
                  <input
                    id="reg-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="new-password"
                    required
                    minLength={12}
                    maxLength={128}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="dp-input pr-11"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? "Hide entered characters" : "Reveal entered characters"}
                    className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <fieldset className="dp-surface-subtle space-y-2 rounded-xl border p-3.5">
                <legend className="px-1 text-sm font-semibold text-slate-800 dark:text-slate-100">
                  Age Cohort Attestation
                </legend>
                <div className="flex flex-col gap-2 sm:flex-row sm:gap-4">
                  <label className="flex min-h-[36px] items-center gap-2 text-sm text-slate-700 dark:text-slate-200">
                    <input
                      type="radio"
                      name="age-cohort"
                      checked={isAdult === true}
                      onChange={() => setIsAdult(true)}
                    />
                    I am 18 years or older
                  </label>
                  <label className="flex min-h-[36px] items-center gap-2 text-sm text-slate-700 dark:text-slate-200">
                    <input
                      type="radio"
                      name="age-cohort"
                      checked={isAdult === false}
                      onChange={() => setIsAdult(false)}
                    />
                    I am under 18 (Youth Educational Mode)
                  </label>
                </div>
              </fieldset>

              <div>
                <label htmlFor="reg-care-status" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                  Current Diabetes Care Status
                </label>
                <select
                  id="reg-care-status"
                  value={careStatus}
                  onChange={(e) => setCareStatus(e.target.value as CareStatus)}
                  className="dp-input mt-1"
                >
                  {CARE_STATUS_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                <p className="mt-1.5 text-xs text-slate-600 dark:text-slate-400">
                  {CARE_STATUS_OPTIONS.find((o) => o.value === careStatus)?.hint}
                </p>
              </div>

              <div className="space-y-2.5 rounded-xl border border-slate-200 p-3.5 text-sm dark:border-slate-700 dark:text-slate-200">
                <p className="font-semibold text-slate-800 dark:text-slate-100">Explicit Consents</p>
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

              <button type="submit" disabled={submitting} className="dp-btn-primary w-full">
                {submitting ? "Creating account..." : "Create Account"}
              </button>
            </form>
          )}

          {mode === "reset" && (
            <div className="space-y-6">
              <form onSubmit={handleResetRequest} className="space-y-3">
                <h2 className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                  1. Request Password Reset Token
                </h2>
                <div>
                  <label htmlFor="reset-email" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Account Email <span className="text-rose-700 dark:text-rose-400" aria-hidden="true">*</span>
                  </label>
                  <input
                    id="reset-email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="dp-input mt-1"
                    placeholder="Account email"
                  />
                </div>
                <button
                  type="submit"
                  disabled={submitting}
                  className="dp-btn-contrast inline-flex min-h-[40px] items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold disabled:opacity-50"
                >
                  <KeyRound className="h-4 w-4" aria-hidden="true" />
                  {submitting ? "Sending request..." : "Send Reset Request"}
                </button>
              </form>

              <form onSubmit={handleResetConfirm} className="space-y-3 border-t border-slate-200 pt-5 dark:border-slate-700">
                <h2 className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                  2. Confirm Reset Token
                </h2>
                <div>
                  <label htmlFor="reset-token" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    Single-Use Reset Token <span className="text-rose-700 dark:text-rose-400" aria-hidden="true">*</span>
                  </label>
                  <input
                    id="reset-token"
                    type="text"
                    required
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    className="dp-input mt-1"
                    placeholder="Paste single-use reset token"
                  />
                </div>
                <div>
                  <label htmlFor="reset-new-password" className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                    New Password (12–128 characters) <span className="text-rose-700 dark:text-rose-400" aria-hidden="true">*</span>
                  </label>
                  <div className="relative mt-1">
                    <input
                      id="reset-new-password"
                      type={showNewPassword ? "text" : "password"}
                      autoComplete="new-password"
                      required
                      minLength={12}
                      maxLength={128}
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      className="dp-input pr-11"
                      placeholder="New password (12–128 chars)"
                    />
                    <button
                      type="button"
                      onClick={() => setShowNewPassword((prev) => !prev)}
                      aria-label={showNewPassword ? "Hide entered characters" : "Reveal entered characters"}
                      className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                    >
                      {showNewPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <button type="submit" disabled={submitting} className="dp-btn-primary">
                    {submitting ? "Updating password..." : "Update Password"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setMode("login")}
                    className="text-sm font-semibold text-brand-700 hover:underline dark:text-brand-300"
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
