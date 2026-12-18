import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Calculator, CheckCircle2, ClipboardList } from "lucide-react";
import { ApiRequestError } from "../api/client";
import { PathwayBanner } from "../components/PathwayBanner";
import { useAuth } from "../context/AuthContext";
import type {
  AssessmentCreateResponse,
  AssessmentSchemaResponse,
  FeatureSchemaItem,
} from "../types/api";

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

const DOMAIN_TITLES: Record<"L" | "H" | "D", string> = {
  L: "Lifestyle & Behavioral Factors (Domain L)",
  H: "Health-Status & Care Indicators (Domain H)",
  D: "Demographic & Socioeconomic Context (Domain D)",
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
  const [unitSystem, setUnitSystem] = useState<"metric" | "imperial">(
    profile?.preferred_units ?? "metric"
  );
  const [heightCm, setHeightCm] = useState<string>("170");
  const [weightKg, setWeightKg] = useState<string>("72");
  const [heightFeet, setHeightFeet] = useState<string>("5");
  const [heightInches, setHeightInches] = useState<string>("7");
  const [weightLbs, setWeightLbs] = useState<string>("159");
  const [includeShap, setIncludeShap] = useState(true);
  const [loadingSchema, setLoadingSchema] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [consenting, setConsenting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (profile?.preferred_units) {
      setUnitSystem(profile.preferred_units);
    }
  }, [profile?.preferred_units]);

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
          setError(err instanceof ApiRequestError ? err.message : "Could not load schema.");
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
    const metric = getNormalizedMetricHeightWeight();
    if (!metric) {
      setError(
        unitSystem === "metric"
          ? "Enter valid height (50–260 cm) and weight (20–400 kg) to calculate integer BMI."
          : "Enter valid height (ft/in, 0–11 in) and weight (lbs) to calculate integer BMI."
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
    setValues((prev) => ({ ...prev, BMI: rounded }));
  };

  const handleAcceptResearchConsent = async () => {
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
      setError(err instanceof ApiRequestError ? err.message : "Failed to save consent.");
    } finally {
      setConsenting(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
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
      setError(err instanceof ApiRequestError ? err.message : "Assessment submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loadingSchema) {
    return <p className="text-sm text-slate-600">Loading 21-item BRFSS research schema...</p>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
          <ClipboardList className="h-6 w-6 text-brand-600" />
          21-Item Adult BRFSS Research Assessment
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Submits all 21 structured survey variables to the SHA-256-verified Phase 3 XGBoost Primary C model and returns a qualified operating-point band.
        </p>
      </div>

      {eligibility && <PathwayBanner eligibility={eligibility} />}

      {eligibility &&
        eligibility.pathway === "adult_assessment" &&
        !eligibility.eligible_for_research_ml && (
          <div className="rounded-2xl border border-amber-300 bg-white p-5 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900">
              Research ML Consent Required
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Before submitting inputs to the experimental XGBoost Primary C model, please confirm that you understand the dataset combines self-reported prediabetes and diabetes among U.S. adults and does not provide clinical diagnosis or future-onset prediction.
            </p>
            <button
              type="button"
              onClick={handleAcceptResearchConsent}
              disabled={consenting}
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              <CheckCircle2 className="h-4 w-4" />
              {consenting ? "Recording consent..." : "Accept Research ML Disclaimer (v2026.1)"}
            </button>
          </div>
        )}

      {error && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          {error}
        </div>
      )}

      {eligibility?.eligible_for_research_ml && schema && (
        <form onSubmit={handleSubmit} className="space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <Calculator className="h-4 w-4 text-brand-600" />
                Optional Height &amp; Weight &rarr; Integer BMI Helper
              </h2>
              <div className="inline-flex rounded-lg border border-slate-200 p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setUnitSystem("metric")}
                  className={`rounded-md px-2.5 py-1 font-medium ${
                    unitSystem === "metric" ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-100"
                  }`}
                >
                  Metric (cm / kg)
                </button>
                <button
                  type="button"
                  onClick={() => setUnitSystem("imperial")}
                  className={`rounded-md px-2.5 py-1 font-medium ${
                    unitSystem === "imperial" ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-100"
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
                    <label htmlFor="bmi-height-cm" className="block text-xs font-medium text-slate-600">
                      Height (cm)
                    </label>
                    <input
                      id="bmi-height-cm"
                      type="number"
                      step="0.1"
                      value={heightCm}
                      onChange={(e) => setHeightCm(e.target.value)}
                      className="mt-1 w-32 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="bmi-weight-kg" className="block text-xs font-medium text-slate-600">
                      Weight (kg)
                    </label>
                    <input
                      id="bmi-weight-kg"
                      type="number"
                      step="0.1"
                      value={weightKg}
                      onChange={(e) => setWeightKg(e.target.value)}
                      className="mt-1 w-32 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                </>
              ) : (
                <>
                  <div>
                    <label htmlFor="bmi-height-ft" className="block text-xs font-medium text-slate-600">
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
                      className="mt-1 w-24 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="bmi-height-in" className="block text-xs font-medium text-slate-600">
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
                      className="mt-1 w-24 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="bmi-weight-lbs" className="block text-xs font-medium text-slate-600">
                      Weight (lbs)
                    </label>
                    <input
                      id="bmi-weight-lbs"
                      type="number"
                      step="0.5"
                      value={weightLbs}
                      onChange={(e) => setWeightLbs(e.target.value)}
                      className="mt-1 w-28 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                </>
              )}
              <button
                type="button"
                onClick={applyBmiFromHeightWeight}
                className="rounded-lg border border-brand-600 px-3 py-1.5 text-sm font-semibold text-brand-700 hover:bg-brand-50"
              >
                Compute Rounded BMI ({values.BMI})
              </button>
            </div>
          </div>

          {(["L", "H", "D"] as const).map((domain) => {
            const domainItems = schema.features.filter((f) => f.domain_group === domain);
            return (
              <div key={domain} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <h2 className="mb-4 border-b border-slate-100 pb-2 text-base font-semibold text-slate-900">
                  {DOMAIN_TITLES[domain]}
                </h2>
                <div className="grid gap-4 sm:grid-cols-2">
                  {domainItems.map((field: FeatureSchemaItem) => (
                    <div key={field.name} className="space-y-1">
                      <label htmlFor={`field-${field.name}`} className="block text-sm font-medium text-slate-800">
                        {field.order}. {field.label} (<code>{field.name}</code>)
                      </label>
                      <p className="text-xs text-slate-500">{field.description}</p>

                      {field.choices ? (
                        <select
                          id={`field-${field.name}`}
                          value={values[field.name]}
                          onChange={(e) =>
                            setValues((prev) => ({
                              ...prev,
                              [field.name]: Number(e.target.value),
                            }))
                          }
                          className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                        >
                          {Object.entries(field.choices).map(([code, label]) => (
                            <option key={code} value={Number(code)}>
                              {code} — {label}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <input
                          id={`field-${field.name}`}
                          type="number"
                          min={field.min_value}
                          max={field.max_value}
                          step={1}
                          required
                          value={values[field.name]}
                          onChange={(e) =>
                            setValues((prev) => ({
                              ...prev,
                              [field.name]: Math.trunc(Number(e.target.value)),
                            }))
                          }
                          className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm tabular-nums"
                        />
                      )}
                    </div>
                  ))}
                </div>
              </div>
            );
          })}

          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                checked={includeShap}
                onChange={(e) => setIncludeShap(e.target.checked)}
              />
              Include local interventional SHAP explanation factors
            </label>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-brand-600 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-brand-700 disabled:opacity-50"
            >
              {submitting ? "Running Verified Model..." : "Submit Experimental Assessment"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
