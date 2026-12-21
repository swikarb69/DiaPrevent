import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Calculator, CheckCircle2, ClipboardList, Info } from "lucide-react";
import { PathwayBanner } from "../components/PathwayBanner";
import { LoadingBlock, PageHeader, StateNotice } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import type {
  AssessmentCreateResponse,
  AssessmentSchemaResponse,
  FeatureSchemaItem,
} from "../types/api";
import { formatApiErrorMessage } from "../utils/labels";

const INITIAL_DEFAULTS: Record<string, number> = {
  Smoker: 0,
  PhysActivity: 1,
  Fruits: 1,
  Veggies: 1,
  HvyAlcoholConsump: 0,
  HighBP: 0,
  HighChol: 0,
  CholCheck: 1,
  Stroke: 0,
  HeartDiseaseorAttack: 0,
  GenHlth: 2,
  MentHlth: 0,
  PhysHlth: 0,
  DiffWalk: 0,
  AnyHealthcare: 1,
  NoDocbcCost: 0,
  BMI: 25,
  Age: 5,
  Sex: 0,
  Education: 5,
  Income: 5,
};

const DOMAIN_META: Record<"L" | "H" | "D", { title: string; rationale: string }> = {
  L: {
    title: "1. Lifestyle & Behavioral Factors (Domain L)",
    rationale: "Captures modifiable daily habits (tobacco, activity, nutrition, alcohol) from BRFSS behavioral modules.",
  },
  H: {
    title: "2. Health-Status & Care Indicators (Domain H)",
    rationale: "Captures cardiometabolic history, perceived general health, recent health days, healthcare access, and rounded integer BMI.",
  },
  D: {
    title: "3. Demographic & Socioeconomic Context (Domain D)",
    rationale: "Adjusts cross-sectional modeling for adult age bracket, sex, education, and household income distribution.",
  },
};

export function AssessmentWizardPage() {
  const { profile, authorizedRequest, refreshProfile } = useAuth();
  const navigate = useNavigate();

  const [schema, setSchema] = useState<AssessmentSchemaResponse | null>(null);
  const [values, setValues] = useState<Record<string, number>>(() => ({
    ...INITIAL_DEFAULTS,
    ...(profile?.age_bracket_default ? { Age: profile.age_bracket_default } : {}),
    ...(profile?.sex_default !== null && profile?.sex_default !== undefined
      ? { Sex: profile.sex_default }
      : {}),
  }));
  // Preserve raw string drafts for integer number boxes so clearing digits doesn't snap immediately to 0.
  const [numericDrafts, setNumericDrafts] = useState<Record<string, string>>({
    BMI: String(INITIAL_DEFAULTS.BMI),
    MentHlth: String(INITIAL_DEFAULTS.MentHlth),
    PhysHlth: String(INITIAL_DEFAULTS.PhysHlth),
  });
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const [unitSystem, setUnitSystem] = useState<"metric" | "imperial">(
    profile?.preferred_units ?? "metric"
  );
  const [heightCm, setHeightCm] = useState<string>("170");
  const [weightKg, setWeightKg] = useState<string>("72");
  const [heightFeet, setHeightFeet] = useState<string>("5");
  const [heightInches, setHeightInches] = useState<string>("7");
  const [weightLbs, setWeightLbs] = useState<string>("159");
  const [bmiNotice, setBmiNotice] = useState<string | null>(null);
  const [includeShap, setIncludeShap] = useState(true);
  const [loadingSchema, setLoadingSchema] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [consenting, setConsenting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (profile?.preferred_units) {
      setUnitSystem(profile.preferred_units);
    }
    setValues((prev) => ({
      ...prev,
      ...(profile?.age_bracket_default ? { Age: profile.age_bracket_default } : {}),
      ...(profile?.sex_default !== null && profile?.sex_default !== undefined
        ? { Sex: profile.sex_default }
        : {}),
    }));
  }, [profile?.age_bracket_default, profile?.preferred_units, profile?.sex_default]);

  const loadSchema = useCallback(async () => {
    setLoadingSchema(true);
    setError(null);
    try {
      const s = await authorizedRequest<AssessmentSchemaResponse>("/assessments/schema");
      setSchema(s);
    } catch (err) {
      setError(formatApiErrorMessage(err, "Could not load 21-item BRFSS research schema."));
    } finally {
      setLoadingSchema(false);
    }
  }, [authorizedRequest]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const s = await authorizedRequest<AssessmentSchemaResponse>("/assessments/schema");
        if (active) {
          setSchema(s);
        }
      } catch (err) {
        if (active) {
          setError(formatApiErrorMessage(err, "Could not load 21-item BRFSS research schema."));
        }
      } finally {
        if (active) {
          setLoadingSchema(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [authorizedRequest]);

  const eligibility = profile?.eligibility;

  const getNormalizedMetricHeightWeight = (): { cm: number; kg: number } | null => {
    if (unitSystem === "metric") {
      const h = Number(heightCm);
      const w = Number(weightKg);
      if (!Number.isFinite(h) || !Number.isFinite(w) || h < 50 || h > 260 || w < 20 || w > 400) {
        return null;
      }
      return { cm: Number(h.toFixed(1)), kg: Number(w.toFixed(1)) };
    }
    const ft = Number(heightFeet);
    const inches = Number(heightInches);
    const lbs = Number(weightLbs);
    if (
      !Number.isFinite(ft) ||
      !Number.isFinite(inches) ||
      !Number.isFinite(lbs) ||
      ft < 1 ||
      inches < 0 ||
      inches >= 12 ||
      lbs <= 0
    ) {
      return null;
    }
    const totalInches = ft * 12 + inches;
    const cm = Number((totalInches * 2.54).toFixed(1));
    const kg = Number((lbs * 0.45359237).toFixed(1));
    if (cm < 50 || cm > 260 || kg < 20 || kg > 400) {
      return null;
    }
    return { cm, kg };
  };

  const applyBmiFromHeightWeight = () => {
    setBmiNotice(null);
    const metric = getNormalizedMetricHeightWeight();
    if (!metric) {
      setError(
        unitSystem === "metric"
          ? "Enter valid height (50–260 cm) and weight (20–400 kg) to calculate integer BMI."
          : "Enter valid height (1–8 ft, 0–11 in) and positive weight (lbs) to calculate integer BMI."
      );
      return;
    }
    const rawBmi = metric.kg / Math.pow(metric.cm / 100, 2);
    const rounded = Math.round(rawBmi);
    if (rounded < 10 || rounded > 100) {
      setError(`Calculated BMI (${rounded}) falls outside valid BRFSS bounds (10–100).`);
      return;
    }
    setError(null);
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.BMI;
      return next;
    });
    setValues((prev) => ({ ...prev, BMI: rounded }));
    setNumericDrafts((prev) => ({ ...prev, BMI: String(rounded) }));
    setBmiNotice(`Applied integer BMI ${rounded} kg/m² (${metric.cm} cm, ${metric.kg} kg).`);
  };

  const handleNumericDraftChange = (field: FeatureSchemaItem, raw: string) => {
    setNumericDrafts((prev) => ({ ...prev, [field.name]: raw }));
    if (raw.trim() === "") {
      setFieldErrors((prev) => ({
        ...prev,
        [field.name]: `Required whole number between ${field.min_value} and ${field.max_value}.`,
      }));
      return;
    }
    const parsed = Number(raw);
    if (!Number.isInteger(parsed) || parsed < field.min_value || parsed > field.max_value) {
      setFieldErrors((prev) => ({
        ...prev,
        [field.name]: `Enter a whole number between ${field.min_value} and ${field.max_value}.`,
      }));
      return;
    }
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next[field.name];
      return next;
    });
    setValues((prev) => ({ ...prev, [field.name]: parsed }));
  };

  const handleAcceptResearchConsent = async () => {
    if (consenting) return;
    setConsenting(true);
    setError(null);
    try {
      await authorizedRequest("/privacy/consents", {
        method: "POST",
        body: {
          consent_type: "research_ml_disclaimer",
          policy_version: "2026.1",
          accepted: true,
        },
      });
      await refreshProfile();
    } catch (err) {
      setError(formatApiErrorMessage(err, "Failed to save consent."));
    } finally {
      setConsenting(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting || !schema) return;
    setError(null);

    const validationErrors: Record<string, string> = {};
    for (const field of schema.features) {
      if (!field.choices) {
        const draft = (numericDrafts[field.name] ?? String(values[field.name] ?? "")).trim();
        const num = Number(draft);
        if (!draft || !Number.isInteger(num) || num < field.min_value || num > field.max_value) {
          validationErrors[field.name] = `Enter a whole number between ${field.min_value} and ${field.max_value}.`;
        }
      }
    }
    if (Object.keys(validationErrors).length > 0) {
      setFieldErrors(validationErrors);
      setError("Please fix the highlighted survey values before submitting.");
      return;
    }

    setSubmitting(true);
    try {
      const metric = getNormalizedMetricHeightWeight();
      const payload = {
        include_local_shap: includeShap,
        height_cm: metric ? metric.cm : null,
        weight_kg: metric ? metric.kg : null,
        inputs: values,
      };
      const created = await authorizedRequest<AssessmentCreateResponse>("/assessments", {
        method: "POST",
        body: payload,
      });
      navigate(`/assessments/${created.assessment_id}`, { state: { createdResult: created } });
    } catch (err) {
      setError(formatApiErrorMessage(err, "Assessment submission failed."));
    } finally {
      setSubmitting(false);
    }
  };

  if (loadingSchema) {
    return <LoadingBlock label="Loading 21-item BRFSS research schema..." />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        icon={<ClipboardList className="h-6 w-6 text-brand-600 dark:text-brand-400" aria-hidden="true" />}
        title="21-Item Adult BRFSS Research Assessment"
        subtitle="Submits all 21 structured survey variables to the SHA-256-verified Phase 3 XGBoost Primary C model and returns a qualified operating-point band."
      />

      {eligibility && <PathwayBanner eligibility={eligibility} />}

      {eligibility &&
        eligibility.pathway === "adult_assessment" &&
        !eligibility.eligible_for_research_ml && (
          <div className="dp-card rounded-2xl border-amber-300 p-5 dark:border-amber-700/70">
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              Research ML Consent Required
            </h2>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              Before submitting inputs to the experimental XGBoost Primary C model, please confirm that you understand the dataset combines self-reported prediabetes and diabetes among U.S. adults and does not provide clinical diagnosis or future-onset prediction.
            </p>
            <button
              type="button"
              onClick={handleAcceptResearchConsent}
              disabled={consenting}
              className="dp-btn-primary mt-4"
            >
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              {consenting ? "Recording consent..." : "Accept Research ML Disclaimer (v2026.1)"}
            </button>
          </div>
        )}

      {error && (
        <StateNotice tone="error" onRetry={!schema ? loadSchema : undefined}>
          {error}
        </StateNotice>
      )}

      {eligibility?.eligible_for_research_ml && schema && (
        <form onSubmit={handleSubmit} className="space-y-6">
          <div className="dp-card flex flex-wrap items-center justify-between gap-3 rounded-xl px-4 py-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-slate-700 dark:text-slate-200">Survey Sections:</span>
              <a
                href="#domain-L"
                className="rounded-md bg-slate-100 px-2.5 py-1 font-medium text-slate-800 hover:bg-brand-50 hover:text-brand-800 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-brand-950/60 dark:hover:text-brand-200"
              >
                Lifestyle (L)
              </a>
              <a
                href="#domain-H"
                className="rounded-md bg-slate-100 px-2.5 py-1 font-medium text-slate-800 hover:bg-brand-50 hover:text-brand-800 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-brand-950/60 dark:hover:text-brand-200"
              >
                Health &amp; BMI (H)
              </a>
              <a
                href="#domain-D"
                className="rounded-md bg-slate-100 px-2.5 py-1 font-medium text-slate-800 hover:bg-brand-50 hover:text-brand-800 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-brand-950/60 dark:hover:text-brand-200"
              >
                Demographics (D)
              </a>
            </div>
            <span className="text-slate-600 dark:text-slate-300">
              All {schema.num_features} items required (<span className="font-semibold text-rose-700 dark:text-rose-400">*</span>). Pre-filled baseline defaults reflect your saved profile where set; review each answer before submitting.
            </span>
          </div>

          <div className="dp-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
                <Calculator className="h-4 w-4 text-brand-600 dark:text-brand-400" aria-hidden="true" />
                Optional Height &amp; Weight &rarr; Integer BMI Helper
              </h2>
              <div className="inline-flex rounded-lg border border-slate-200 p-0.5 text-xs dark:border-slate-700">
                <button
                  type="button"
                  onClick={() => setUnitSystem("metric")}
                  className={`rounded-md px-2.5 py-1 font-medium ${
                    unitSystem === "metric"
                      ? "bg-brand-600 text-white dark:bg-brand-500 dark:text-slate-950"
                      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                  }`}
                >
                  Metric (cm / kg)
                </button>
                <button
                  type="button"
                  onClick={() => setUnitSystem("imperial")}
                  className={`rounded-md px-2.5 py-1 font-medium ${
                    unitSystem === "imperial"
                      ? "bg-brand-600 text-white dark:bg-brand-500 dark:text-slate-950"
                      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                  }`}
                >
                  Imperial (ft/in / lbs)
                </button>
              </div>
            </div>
            <div className="mt-3 flex flex-wrap items-end gap-3">
              {unitSystem === "metric" ? (
                <>
                  <div>
                    <label htmlFor="bmi-height-cm" className="block text-xs font-medium text-slate-700 dark:text-slate-200">
                      Height (cm)
                    </label>
                    <input
                      id="bmi-height-cm"
                      type="number"
                      step="0.1"
                      value={heightCm}
                      onChange={(e) => setHeightCm(e.target.value)}
                      className="dp-input mt-1 w-32 py-1.5"
                    />
                  </div>
                  <div>
                    <label htmlFor="bmi-weight-kg" className="block text-xs font-medium text-slate-700 dark:text-slate-200">
                      Weight (kg)
                    </label>
                    <input
                      id="bmi-weight-kg"
                      type="number"
                      step="0.1"
                      value={weightKg}
                      onChange={(e) => setWeightKg(e.target.value)}
                      className="dp-input mt-1 w-32 py-1.5"
                    />
                  </div>
                </>
              ) : (
                <>
                  <div>
                    <label htmlFor="bmi-height-ft" className="block text-xs font-medium text-slate-700 dark:text-slate-200">
                      Height (ft)
                    </label>
                    <input
                      id="bmi-height-ft"
                      type="number"
                      min={1}
                      max={8}
                      step={1}
                      value={heightFeet}
                      onChange={(e) => setHeightFeet(e.target.value)}
                      className="dp-input mt-1 w-24 py-1.5"
                    />
                  </div>
                  <div>
                    <label htmlFor="bmi-height-in" className="block text-xs font-medium text-slate-700 dark:text-slate-200">
                      Height (in)
                    </label>
                    <input
                      id="bmi-height-in"
                      type="number"
                      min={0}
                      max={11}
                      step={1}
                      value={heightInches}
                      onChange={(e) => setHeightInches(e.target.value)}
                      className="dp-input mt-1 w-24 py-1.5"
                    />
                  </div>
                  <div>
                    <label htmlFor="bmi-weight-lbs" className="block text-xs font-medium text-slate-700 dark:text-slate-200">
                      Weight (lbs)
                    </label>
                    <input
                      id="bmi-weight-lbs"
                      type="number"
                      step="0.5"
                      value={weightLbs}
                      onChange={(e) => setWeightLbs(e.target.value)}
                      className="dp-input mt-1 w-28 py-1.5"
                    />
                  </div>
                </>
              )}
              <button
                type="button"
                onClick={applyBmiFromHeightWeight}
                className="min-h-[38px] rounded-lg border border-brand-600 px-3 py-1.5 text-sm font-semibold text-brand-700 hover:bg-brand-50 dark:border-brand-400 dark:text-brand-300 dark:hover:bg-brand-950/50"
              >
                Compute Rounded BMI ({values.BMI})
              </button>
            </div>
            {bmiNotice && (
              <p role="status" aria-live="polite" className="mt-2 text-xs font-medium text-brand-700 dark:text-brand-300">
                {bmiNotice}
              </p>
            )}
          </div>

          {(["L", "H", "D"] as const).map((domain) => {
            const domainItems = schema.features.filter((f) => f.domain_group === domain);
            if (domainItems.length === 0) return null;
            return (
              <section
                id={`domain-${domain}`}
                key={domain}
                className="dp-card scroll-mt-28 p-6"
              >
                <div className="mb-4 border-b border-slate-100 pb-3 dark:border-slate-800">
                  <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                    {DOMAIN_META[domain].title}
                  </h2>
                  <p className="mt-0.5 flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300">
                    <Info className="h-3.5 w-3.5 shrink-0 text-slate-400 dark:text-slate-500" aria-hidden="true" />
                    {DOMAIN_META[domain].rationale}
                  </p>
                </div>
                <div className="grid gap-5 sm:grid-cols-2">
                  {domainItems.map((field: FeatureSchemaItem) => {
                    const fieldErr = fieldErrors[field.name];
                    return (
                      <div key={field.name} className="space-y-1.5">
                        <label htmlFor={`field-${field.name}`} className="block text-sm font-medium text-slate-800 dark:text-slate-100">
                          {field.order}. {field.label} (<code>{field.name}</code>){" "}
                          <span className="text-rose-700 dark:text-rose-400" aria-hidden="true">*</span>
                        </label>
                        <p id={`desc-${field.name}`} className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                          {field.description}
                        </p>

                        {field.choices ? (
                          <select
                            id={`field-${field.name}`}
                            aria-describedby={`desc-${field.name}`}
                            value={values[field.name]}
                            onChange={(e) =>
                              setValues((prev) => ({
                                ...prev,
                                [field.name]: Number(e.target.value),
                              }))
                            }
                            className="dp-input py-2"
                          >
                            {Object.entries(field.choices).map(([code, label]) => (
                              <option key={code} value={Number(code)}>
                                {code} — {label}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <div>
                            <input
                              id={`field-${field.name}`}
                              type="number"
                              min={field.min_value}
                              max={field.max_value}
                              step={1}
                              required
                              aria-invalid={Boolean(fieldErr)}
                              aria-describedby={`desc-${field.name}`}
                              value={numericDrafts[field.name] ?? String(values[field.name] ?? "")}
                              onChange={(e) => handleNumericDraftChange(field, e.target.value)}
                              className={`dp-input py-2 tabular-nums ${
                                fieldErr
                                  ? "border-rose-400 focus:border-rose-600 focus:ring-rose-500/20 dark:border-rose-500 dark:focus:border-rose-400"
                                  : ""
                              }`}
                            />
                            {fieldErr && (
                              <p role="alert" className="mt-1 text-xs font-medium text-rose-700 dark:text-rose-300">
                                {fieldErr}
                              </p>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </section>
            );
          })}

          <div className="dp-card flex flex-wrap items-center justify-between gap-4 p-5">
            <label className="flex items-center gap-2.5 text-sm text-slate-700 dark:text-slate-200">
              <input
                type="checkbox"
                checked={includeShap}
                onChange={(e) => setIncludeShap(e.target.checked)}
              />
              Include local interventional SHAP explanation factors
            </label>
            <button type="submit" disabled={submitting} className="dp-btn-primary px-6 py-3">
              {submitting ? "Running Verified Model..." : "Submit Experimental Assessment"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
