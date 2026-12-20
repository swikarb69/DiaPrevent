# DiaPrevent — Final Viva Preparation Guide (`48` Technical Questions & Answers)

- **Document:** `docs/handover/final_viva_questions.md`
- **Target Audience:** B.Tech CSE capstone defense & faculty viva evaluation
- **Evidence Scope:** Grounded strictly in Phases 1–6.7 verified artifacts (`XGBoost Primary C`, Neon Free PostgreSQL, Render Free cloud deployment, Gemini `gemini-3.5-flash-lite`, Gmail SMTP).

---

## 1. Research Problem & Novelty

### Q1. What is DiaPrevent's core research question?
**Answer:** It tests: *"Does combining lifestyle information (`L`, 5 features) with health-status indicators (`H`, 12 features) improve diabetes-status classification compared with using either group independently?"* while adjusting for adult demographics and socioeconomic covariates (`D`, 4 features).

### Q2. What makes DiaPrevent novel compared to generic Kaggle diabetes notebooks?
**Answer:** Most student notebooks run random train/test splits on PIMA or BRFSS data, apply SMOTE indiscriminately, pick accuracy/ROC-AUC, and deploy raw probabilities as "diabetes percentage risk." DiaPrevent instead proves and eliminates `12.99%` covariate profile leakage using a **Dual-Control splitting methodology**, applies **Holm–Bonferroni paired bootstrap inference**, audits **native calibration anomalies (`C-S2`)**, and enforces **strict clinical-boundary and security guardrails** in live production.

### Q3. Why did you study `H` and `L` incrementally instead of just throwing all 21 columns into one model?
**Answer:** Simply training one 21-feature model cannot reveal whether lifestyle questions add meaningful predictive signal over existing health-status markers (`HighBP`, `HighChol`, `GenHlth`, `BMI`). Comparing `D0`, `A0`, `B0`, `A`, `B`, `C`, plus `S1`/`S2` ablation tracks quantifies incremental gain rigorously.

---

## 2. Dataset & Class Imbalance

### Q4. Which exact dataset did you use, and why pull directly from UCI?
**Answer:** We used the **CDC Diabetes Health Indicators** dataset ([UCI ID: 891](https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators), DOI `10.24432/C53919`), extracted from the 2014 CDC Behavioral Risk Factor Surveillance System (`BRFSS`) adult telephone survey via `ucimlrepo.fetch_ucirepo(id=891)`. Direct acquisition preserves canonical column metadata and locks the `253,680 × 22` CSV to SHA-256 `5449F01A01BED2B3326145B2A5679AD1215651F3BB8D826A9FA4E495C11A5EFF`.

### Q5. What does `Diabetes_binary = 1` mean clinically?
**Answer:** `0` (`218,334` rows, `86.0667%`) means no reported diabetes, while `1` (`35,346` rows, `13.9333%`) **combines self-reported prediabetes and diagnosed diabetes** (without separating Type 1, Type 2, or prior gestational diabetes).

### Q6. Why is accuracy a poor metric for this dataset?
**Answer:** At a `6.18 : 1` imbalance (`86.07%` class `0`), a dummy classifier predicting all zeros achieves `86.07%` accuracy while catching `0%` of prediabetes/diabetes cases. Therefore, we evaluate **PR-AUC**, **ROC-AUC**, **Brier score**, and validation-tuned screening/F1 operating points.

### Q7. How did you handle the `24,206` exact duplicate rows (`9.54%`) and `1,566` conflicting profiles?
**Answer:** Because UCI omits persistent respondent IDs (`ID` is just sequential `0..253,679`) and `18/21` features are binary or coarse ordinal, distinct healthy adults (`98.97%` of exact duplicates are `y=0`) legitimately answer identically. Retaining them preserves prevalence calibration (`primary_c`), while a separate `229,474`-row `dedup_c` track confirms model rankings hold without exact `(X, y)` duplicates. Meanwhile, `1,566` conflicting `X` profiles (`5,218` rows) establish an irreducible `0.65%` (`1,640`-row) Bayes noise floor.

---

## 3. Feature Engineering & Preprocessing

### Q8. How are the 21 features grouped, and why is `BMI` placed in `H`?
**Answer:** Predictors partition into **Lifestyle (`L`, 5)**: `Smoker`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump`; **Health Indicators (`H`, 12)**: `HighBP`, `HighChol`, `CholCheck`, `Stroke`, `HeartDiseaseorAttack`, `GenHlth`, `MentHlth`, `PhysHlth`, `DiffWalk`, `AnyHealthcare`, `NoDocbcCost`, `BMI`; and **Demographics (`D`, 4)**: `Age`, `Sex`, `Education`, `Income`. `BMI` is in `H` because it reflects integrated physiological status rather than a single daily behavior.

### Q9. What are the `S1` and `S2` sensitivity tracks?
**Answer:** `S1` removes healthcare-access flags (`CholCheck`, `AnyHealthcare`, `NoDocbcCost`) to test confounding from frequent clinic visits (`CholCheck=1` is `96.27%`). `S2` further drops downstream functional markers (`GenHlth`, `DiffWalk`, `PhysHlth`) that may represent consequences rather than precursors of diabetes.

### Q10. Why did naive random splitting fail your leakage audit?
**Answer:** A naive `70/15/15` split leaked **`12.99%` of test observations (`4,943 / 38,052`)** as identical `21`-feature profiles already seen in training (`12.14%` exact 22-column copies).

### Q11. Explain the Dual-Control splitting methodology.
**Answer:** Grouping via connected components across all subsets collapses `99%–100%` of records into one component. Dual-Control resolves this cleanly: (1) a shared `21`-feature-grouped `70/15/15` **primary split** (`177,902 / 37,911 / 37,867`, `0` full-profile leakage) preserving identical test indices (`n=37,867`) for valid paired statistical tests; (2) **six own-signature sensitivity splits** (`A`, `B`, `B-S1`, `C-S1`, `B-S2`, `C-S2`) enforcing zero reduced-signature overlap; and (3) **`dedup_c`** (`229,474` deduplicated rows).

### Q12. How do Logistic Regression and tree preprocessors avoid data leakage and false ordinality?
**Answer:** Identifier columns (`row_id`, `source_row_id`, `dedup_row_id`, `group_id`, `ID`) are stripped before preprocessing. `build_linear_preprocessor` applies `OneHotEncoder(ORDINAL_CATEGORIES)` (`49` total columns in `C`) and `StandardScaler` on continuous counts inside an unfitted `sklearn.pipeline.Pipeline` fitted strictly on `X_train`, preventing false linear spacing on `GenHlth`, `Age`, `Education`, and `Income`. Trees receive native integer codes (`21` columns).

---

## 4. Machine Learning Algorithms & Model Selection

### Q13. Why compare Logistic Regression, Random Forest, and XGBoost?
**Answer:** Logistic Regression offers an interpretable, smooth additive log-odds baseline; Random Forest models non-linear interactions via variance-reducing bagging (`200` trees); XGBoost (`300` histogram trees) optimizes sequential residual gradients (`eval_metric="aucpr"`).

### Q14. Why didn't you apply SMOTE or class oversampling?
**Answer:** Oversampling creates synthetic intermediate values on binary/ordinal survey codes, distorting feature covariance and inflating predicted probabilities (`ECE`) without improving ranking on tabular data. Unweighted training kept `XGBoost Primary C` natively calibrated (`ECE_q = 0.0041`).

### Q15. How was `XGBoost Primary C` selected without test-set leakage?
**Answer:** All `8` pre-specified configurations per family were trained on `177,902` train rows and ranked strictly on `37,911` validation rows by `validation PR-AUC` (`0.4381` for `xgb_d5_lr0.05_unweighted`), freezing both hyperparameters and decision thresholds prior to single-pass test evaluation (`n = 37,867`).

### Q16. What were the final primary test metrics for all three `Primary C` models?
**Answer:** On `n = 37,867` (`0.1397` base rate):
- **`XGBoost Primary C` (`xgb_d5_lr0.05_unweighted`):** **PR-AUC `0.4383 [0.4263, 0.4503]`**, **ROC-AUC `0.8311 [0.8257, 0.8364]`**, **Brier `0.0966`**.
- **`Random Forest Primary C` (`rf_d16_leaf20_unweighted`):** PR-AUC `0.4359 [0.4236, 0.4481]`, ROC-AUC `0.8293 [0.8236, 0.8346]`, Brier `0.0970`.
- **`Logistic Regression Primary C` (`lr_c0.1_unweighted`):** PR-AUC `0.4159 [0.4046, 0.4297]`, ROC-AUC `0.8248 [0.8193, 0.8301]`, Brier `0.0983`.

---

## 5. PR-AUC vs. ROC-AUC & Statistical Testing

### Q17. Why prioritize PR-AUC over ROC-AUC in Phase 3?
**Answer:** Because `86.03%` of test rows are negative (`32,576`), false-positive rate (`FP / N`) stays compressed even when precision is modest. PR-AUC directly evaluates positive predictive density above the `0.1397` chance baseline.

### Q18. Explain the main Holm–Bonferroni statistical findings (`B = 1,000`, `m = 24`).
**Answer:** Adding health indicators (`C vs. A`) boosts PR-AUC massively (`+0.1536` to `+0.1694`, `p_holm = 0.0240`). Adding lifestyle variables onto `H+D` (`C vs. B`) gives small statistically significant gains in XGBoost (`+0.0038`, `p_holm = 0.0360`) and LR (`+0.0028`, `p_holm = 0.0240`), and non-significant gain in RF (`+0.0027`, `p_holm = 0.1000`). Both tree models beat LR on `B`/`C` (`+0.0200` to `+0.0224`, `p_holm = 0.0240`), while **`XGBoost vs. Random Forest` PR-AUC differences are NOT statistically significant** (`p_holm >= 0.2160`).

### Q19. Why use McNemar's test alongside paired bootstrap?
**Answer:** Paired bootstrap tests threshold-free ranking (`PR-AUC`/`ROC-AUC`), whereas McNemar's exact binomial/chi-square test evaluates discordant classification errors specifically at the frozen deployed thresholds ($\tau^*_{\text{screen}}$ and $\tau^*_{\text{F1}}$). Using log-space exact binomial tails prevented `float64` underflow on `18` extreme discordant pairs.

---

## 6. Calibration, Brier Score & Threshold Selection

### Q20. What do `Brier = 0.0966`, `Slope = 0.9973`, and `Quantile ECE = 0.0041` tell us?
**Answer:** Against the climatology Brier baseline (`0.1202`), `XGBoost Primary C` achieves `BSS = +0.1967`, near-ideal slope `0.9973` (no systematic over- or under-confidence across risk deciles), intercept-at-slope-1 `+0.0061`, and `0.41%` average absolute calibration error across quantile bins—without any post-hoc Platt or isotonic scaling.

### Q21. Why did `Primary C-S2 XGBoost` suffer a `0.1827` Brier score spike?
**Answer:** Validation PR-AUC selected the weighted model (`scale_pos_weight = 6.184476`) by `+0.000461` over its unweighted counterpart. Multiplying negative weights by `1/w` shifts log-odds by `+\ln(6.1845) = +1.8220`, keeping slope `0.9926` intact while shifting intercept to `-1.8108` and mean predicted probability to `0.3921`. Thresholds tuned on that same validation scale (`0.61` / `0.53`) remain valid, but raw weighted scores cannot be interpreted as probabilities.

### Q22. How were thresholds `0.16` and `0.23` chosen, and why not use `0.50`?
**Answer:** At default `0.50`, `XGBoost Primary C` catches only `16.42%` of positives (`F1 = 0.2569`). Scanning `0.01..0.99` on validation data yielded **Screening `tau_screen = 0.16`** (maximizing validation specificity subject to `recall >= 0.75`; test recall `0.7501`, specificity `0.7463`, PPV `~32.4%`) and **Balanced `tau_f1 = 0.23`** (maximizing validation F1; test F1 `0.4702`, PPV `~38.0%`).

---

## 7. SHAP Explainability & Cross-Sectional Limits

### Q23. How was SHAP computed cleanly without loading 253k rows in production?
**Answer:** `TreeExplainer` uses `feature_perturbation="interventional"` on `model_output="raw"` (log-odds) anchored to a deterministic `100`-row stratified `primary/train` background matrix stored in `shap_background_100.npz` (max XGBoost additivity error `<= 5.48e-6`).

### Q24. Why did Lifestyle (`L`) SHAP share drop from `26.55%` (`XGB A`) to `5.04%` (`XGB C`)?
**Answer:** When `H` predictors (`BMI`, `HighBP`, `GenHlth`, `HighChol`) enter the model, they mediate and absorb variance previously attributed to `PhysActivity` and `Smoker` (`GenHlth`–`PhysHlth` correlation `+0.4518`). Removing clinical status surrogates in `S2` causes `L` share to rebound to `9.78%`.

### Q25. Why aren't SHAP values causal, using `HvyAlcoholConsump` as an example?
**Answer:** Interventional SHAP measures how much the statistical model changes its output when perturbing inputs independently—often creating synthetic off-manifold profiles. In BRFSS, heavy alcohol reporting shows a negative correlation (`-0.0571`) and negative SHAP slope (`-0.3880`) likely due to survivorship/abstention after diagnosis rather than protective physiology.

### Q26. Why can't DiaPrevent predict future diabetes onset or diagnose patients?
**Answer:** BRFSS 2014 records current self-reported status and predictors at one point in time (`cross-sectional`), excludes laboratory `HbA1c`/FPG confirmation, and merges prediabetes with diabetes. It therefore classifies cross-sectional survey alignment, not prospective disease incidence.

---

## 8. Backend, Frontend & Database Architecture

### Q27. Why choose a FastAPI + SQLAlchemy modular monolith over microservices?
**Answer:** Separating `routes -> schemas -> services -> db/models` keeps ACID user/consent/assessment/audit transactions atomic in one process, avoids network serialization latency for in-process XGBoost + SHAP (`<150 ms` local CPU), and simplifies free-tier deployment (`512 MB` RAM on Render).

### Q28. Why keep access JWTs in React memory instead of `localStorage`, and how do page reloads stay signed in?
**Answer:** JavaScript in `localStorage`/`sessionStorage` can be exfiltrated via any third-party script or XSS bug. Holding `15`-minute Bearer JWTs solely in React state isolates them from browser storage; on reload, `AuthContext` silently calls `POST /api/v1/auth/refresh`, sending the `HttpOnly; Secure; SameSite=Lax` refresh cookie (`Path=/api/v1/auth`) to mint a fresh access token.

### Q29. What happens if a stolen refresh token is replayed?
**Answer:** Each `auth_sessions` row stores a SHA-256 hash, `token_family_id`, and `revoked_at`. Rotating marks the old token revoked (`WHERE revoked_at IS NULL` atomic CAS); presenting an already-revoked token triggers reuse detection that immediately revokes **every** active session in that `token_family_id` and records an audit event.

### Q30. How does your Neon PostgreSQL setup handle pooled vs. unpooled connections?
**Answer:** Production `DATABASE_URL` uses Neon's PgBouncer `-pooler` endpoint with `DB_POOL_SIZE=3`, `DB_MAX_OVERFLOW=5`, and `DB_POOL_RECYCLE_SECONDS=300` for runtime web requests, while `alembic/env.py` prefers direct `DATABASE_URL_UNPOOLED` (`001_mvp_core`, `10` tables) because DDL migrations require direct session-level locks and transactional DDL.

### Q31. Why separate `assessments` and `assessment_results`, and why suppress `predicted_probability` in the API?
**Answer:** Decoupling `21`-feature immutable inputs (`assessments`) from model outputs (`assessment_results`, pinned with `artifact_sha256` and `protocol_version`) maintains research provenance if future models re-score inputs. `AssessmentResultOut` intentionally omits `predicted_probability` to obey Phase 4 safety rules (`U3`) against false risk precision.

### Q32. How do cohort eligibility and consent gates enforce medical safety server-side?
**Answer:** Dependency `get_eligible_assessment_user` inspects `user_profiles` (`is_adult` + `diabetes_care_status`) and the append-only `user_consents` ledger. Only `18+` adults with `diabetes_care_status == 'none'` and active `privacy_policy` + `research_ml_disclaimer` execute ML inference; minors, `'unsure'`, `'prediabetes'`, and diagnosed users receive `403` and educational/clarification routing.

---

## 9. Security Hardening, Gemini AI Coach & Deployment

### Q33. How did you verify model integrity without committing `model.joblib` to Git?
**Answer:** `diaprevent-model-bundle-v1.tar.gz` (`241,600` B) is hosted on a pinned public GitHub Release (`v1.0.0-model-bundle`). On container boot, `ensure_model_bundle.py` enforces HTTPS, a `25 MB` archive cap, TarSlip-safe regular-file extraction, archive SHA-256 verification (`C3070D6E...`), and per-file SHA-256 checks (`model.joblib`, `run_summary.json`, `shap_background_100.npz`), while `ml_service.py` loads `shap_background_100.npz` with `allow_pickle=False` and fails closed (`503`) on any mismatch.

### Q34. How does the AI Coach prevent diagnosis, medication dosing, and PII leaks?
**Answer:** `coach_service.py` + `coach_safety.py` enforce 4 layers: (1) explicit `ai_coach_disclaimer` consent; (2) deterministic pre-LLM acute emergency detector (chest pain, shortness of breath, severe hypoglycemia/hyperglycemia, suicidal ideation) short-circuiting to `911`/urgent care without invoking Gemini; (3) PII scrubbing + minimized prompts grounded via `rag_service.py` static CDC/NIDDK/ADA/WHO corpus; and (4) post-LLM blocking of diagnostic/dosing claims.

### Q35. How did Phase 6.5 harden Render's reverse-proxy edge?
**Answer:** Render routes traffic through edge proxies (`X-Forwarded-For`), which previously collapsed all users onto one proxy IP in rate limiting. Phase 6.5 added opt-in right-to-left `TRUSTED_PROXY_COUNT` (`1` on Render, `0` locally to prevent header spoofing), capped `InMemoryRateLimiter` at `10,000` LRU keys to protect `512 MB` RAM, added a `1 MiB` pure-ASGI `MaxRequestBodySizeMiddleware` (`413`), enforced strict `Origin`/`Referer` presence on `production`/`staging` cookie routes, and added static-site HSTS.

### Q36. What dependency security issues were uncovered in Phase 6.5.1 and how did you fix them?
**Answer:** `npm audit --omit=dev` flagged `react-router` (`6.0.0 - 7.18.2`, High/Moderate advisories `GHSA-x8j4-g9rr-8j87`, `GHSA-wrjc-x8rr-h8h6`, `GHSA-337j-9hxr-rhxg`, `GHSA-7m2v-44vx-v55w`), and `6.30.6` was already the final v6 release. We upgraded cleanly to React 18-compatible `react-router-dom@7.18.8` (without `--force`), verified routing/auth-redirect/reset-token tests, and confirmed `0` production npm vulnerabilities and `0` vulnerabilities across `143` `.venv` packages via isolated `pip-audit`. Remaining `6` Vite/Vitest `devDependencies` advisories stay excluded from production `dist/`.

### Q37. How is password-reset email security handled without exposing tokens?
**Answer:** Reset requests generate a `256`-bit CSPRNG token stored strictly as a SHA-256 hash (`15`-min TTL) in `password_reset_tokens`, always returning generic `202 Accepted` regardless of email existence. Production `SmtpEmailTransport` uses `smtp.gmail.com:587` with verified `STARTTLS` + `certifi` CAs and atomically marks the token used (`503`) if SMTP dispatch fails. Confirmation hashes the new password with Argon2id and revokes all active user sessions.

### Q38. How does account deletion preserve anonymized security audit logs?
**Answer:** `DELETE /api/v1/privacy/account` re-authenticates the user's password, updates `audit_events.user_id = NULL` (since `audit_events` stores only event codes and IP SHA-256 hashes, zero PII), and deletes the `users` row—cascading deletion across `user_profiles`, `user_consents`, `auth_sessions`, `assessments`, `assessment_results`, and `coach_*` tables.

### Q39. How does frontend static deployment communicate with the backend without mixed-content or cross-origin cookie issues?
**Answer:** `render.yaml` sets `VITE_API_BASE_URL=""` on `diaprevent-web.onrender.com` and configures Render rewrite rules proxying `/api/*` and `/health/*` to `https://diaprevent-api.onrender.com`. Browser cookies stay same-origin over HTTPS, protected by `Strict-Transport-Security`, `Content-Security-Policy`, and strict `CORS_ALLOWED_ORIGINS` allowlisting.

### Q40. How do structured logs prevent accidental PHI/secret leaks?
**Answer:** `StructuredJsonFormatter` (`logging.py`) scrubs Bearer tokens and DSN passwords via regex and replaces sensitive keys (`password`, `secret`, `token`, `api_key`, `cookie`, `smtp_username`, `email`, `inputs_json`, `coach_messages`) with `[REDACTED]`.

---

## 10. Operational Constraints, Limitations & Future Work

### Q41. What happens when someone hits `diaprevent-web.onrender.com` after 15 minutes of inactivity?
**Answer:** The static React SPA loads immediately from Render CDN, while the backend container (`diaprevent-api` on Render Free) spins up on the first `/api/*` or `/health/*` request (~30–60s cold start including `/app/bundle` verification, Alembic check, and SHAP initialization).

### Q42. Why wasn't PostgreSQL/Render metrics or live password-reset email re-tested in Phase 6.7?
**Answer:** Outbound SMTP dispatch was intentionally omitted during Phase 6.7 to avoid unsolicited email after controlled single-email Gmail STARTTLS verification passed in Phase 6.4 (`smtp: available` on live `/health/integrations`). Similarly, `.env.render` was deleted upon Phase 6.6 closure per secret hygiene, so direct Render control-plane/RAM metrics were reported honestly as `NOT TESTED` in Phase 6.7.

### Q43. What happens if Gemini free-tier quota (`429`) is exhausted during a live demo?
**Answer:** `GeminiLLMClient` intentionally avoids retrying `429` quota exhaustion and raises `503 LLM_UNAVAILABLE` fail-closed (the UI displays an honest availability banner without storing fabricated medical advice). Meanwhile, deterministic pre-LLM emergency guidance continues operating offline.

### Q44. Why didn't you implement OCR lab-report extraction (`002_secondary_tracking`) in MVP?
**Answer:** Per Phase 4 (`U5`) scope discipline, medical report uploads/OCR and manual biomarker tracking belong to cleanly scoped Secondary Extensions (`002_secondary_tracking`) requiring isolated candidate-verification tables (`extracted_report_values`) so noisy OCR numbers never silently enter clinical tracking.

### Q45. Is DiaPrevent compliant with HIPAA/GDPR or ready for hospital screening?
**Answer:** **No.** Although DiaPrevent implements privacy-by-design controls (minimization, append-only consents, JSON export, cascading purge, Argon2id, SHA-256 verification), it uses retrospective anonymous BRFSS survey data without clinical validation, BAA agreements, or regulatory clearance, and is strictly an educational research tool.

### Q46. How does `tests/test_final_report_integrity.py` prevent documentation drift?
**Answer:** It parses Markdown reports and artifacts automatically under pytest to assert required sections, relative link resolution, absence of placeholders, and exact numeric matches against saved CSV/JSON experiment summaries.

### Q47. What was the hardest technical bug encountered during deployment, and how did you resolve it?
**Answer:** Initial Render Blueprint deployment failed (`update_failed`) on empty `/app/bundle` + missing `JWT_SECRET_KEY`, and our first Render API key lacked env-var permissions (`403`). Switching to a scoped env-write Render API key allowed automated per-key HTTPS `PUT /env-vars/{key}` injection of a fresh 64-byte CSPRNG `JWT_SECRET_KEY`, pinned release SHA-256, and Neon/Gemini/SMTP secrets, bringing `diaprevent-api` cleanly to `live`.

### Q48. How would you upgrade DiaPrevent if moving beyond the `₹0` capstone budget?
**Answer:** Upgrade backend compute to always-on multi-worker instances (eliminating cold starts), add Redis for shared cross-worker rate limiting, replace cross-sectional BRFSS with longitudinal clinical `HbA1c` incidence data, enable automated off-host encrypted PostgreSQL backups/observability, and pursue formal clinical/ethics validation.
