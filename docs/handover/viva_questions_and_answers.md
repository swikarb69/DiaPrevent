# DiaPrevent — Academic Viva Questions & Answers

- **Document:** `docs/handover/viva_questions_and_answers.md`
- **Scope:** Covers research design, statistics, explainability, calibration, software engineering, security, and clinical/ethical limits (`45` questions total), grounded strictly in verified DiaPrevent artifacts.

---

## Section A — Problem Formulation, Dataset & Class Imbalance

### Q1. What specific research question does DiaPrevent investigate?
**Answer:** It tests: *"Does combining lifestyle information with health indicators improve diabetes-status classification compared with using either group independently?"*—evaluating incremental discrimination while adjusting for demographic and socioeconomic covariates (`Age`, `Sex`, `Education`, `Income`).

### Q2. What dataset is used, and why did you pull it from UCI rather than an unofficial Kaggle copy?
**Answer:** We used the official **CDC Diabetes Health Indicators** dataset (UCI ID `891`, DOI `10.24432/C53919`, upstream CDC BRFSS 2014 survey) retrieved programmatically via `ucimlrepo.fetch_ucirepo(id=891)` in `src/data/acquire_dataset.py`. Pulling directly from UCI guarantees verifiable metadata, reproducible row ordering (`253,680 × 22`), and immutable SHA-256 verification (`5449F01A...C11A5EFF`).

### Q3. What is the exact meaning of `Diabetes_binary = 1`?
**Answer:** `Diabetes_binary = 0` (`218,334` rows, `86.0667%`) represents no reported diabetes, whereas `Diabetes_binary = 1` (`35,346` rows, `13.9333%`) **combines prediabetes and diagnosed diabetes** without separating Type 1, Type 2, or prior gestational diabetes.

### Q4. Why is this NOT a future diabetes-onset prediction model?
**Answer:** BRFSS 2014 is a cross-sectional telephone survey in which predictors and diabetes status were collected simultaneously without longitudinal follow-up dates. Therefore, models perform cross-sectional status classification and cannot establish temporal precedence or future incidence.

### Q5. Why is accuracy misleading on this dataset?
**Answer:** With a `6.18 : 1` class imbalance (`86.07%` negative), a trivial classifier that predicts `0` for everyone scores `86.07%` accuracy while missing `100%` of prediabetes/diabetes cases. Consequently, we prioritize Precision–Recall AUC (`PR-AUC`), `ROC-AUC`, F1, and high-recall screening operating points.

### Q6. Are the `24,206` duplicate rows data-entry errors?
**Answer:** Not necessarily. UCI provides no unique person identifier (`ID` is just row index `0..253,679`), and `18` of `21` predictors are binary or coarse ordinal categories. Distinct U.S. adults—especially healthy individuals (`98.97%` of duplicates fall in `y = 0`)—legitimately report identical answer profiles. Thus, we keep the primary distribution while running a `229,474`-row deduplicated sensitivity track (`dedup_c`).

### Q7. What is the `1,566`-profile conflicting-label Bayes floor?
**Answer:** Across the `21` predictors alone, `1,566` distinct covariate profiles (`5,218` rows: `3,532` labeled `0` and `1,686` labeled `1`) contain both positive and negative outcomes. This imposes a `0.65%` (`1,640`-row) irreducible classification noise floor that no deterministic function of these `21` survey inputs can separate.

---

## Section B — Feature Engineering, Leakage & Dual-Control Splitting

### Q8. How did you partition the `21` predictors, and why is `BMI` placed in `H` instead of `L`?
**Answer:** Features partition into **Lifestyle (`L`, 5)** (`Smoker`, `PhysActivity`, `Fruits`, `Veggies`, `HvyAlcoholConsump`), **Health Indicators (`H`, 12)** (`HighBP`, `HighChol`, `CholCheck`, `Stroke`, `HeartDiseaseorAttack`, `GenHlth`, `MentHlth`, `PhysHlth`, `DiffWalk`, `AnyHealthcare`, `NoDocbcCost`, `BMI`), and **Demographics (`D`, 4)** (`Age`, `Sex`, `Education`, `Income`). `BMI` sits in `H` alongside hypertension and dyslipidemia because body mass reflects multi-factorial physiological state rather than a single daily behavioral habit.

### Q9. Why did you create the `S1` and `S2` sensitivity exclusions?
**Answer:** `S1` removes healthcare-utilization flags (`CholCheck`, `AnyHealthcare`, `NoDocbcCost`) because patients who see doctors regularly are far more likely to receive a formal diagnosis (`CholCheck=1` prevalence is `96.27%`). `S2` additionally removes `GenHlth`, `DiffWalk`, and `PhysHlth` to test robustness against downstream functional symptoms that could follow diagnosis rather than precede it.

### Q10. What leakage happens under a naive `70/15/15` random split?
**Answer:** Our Phase 2 audit found that naive row-level random splitting leaks `12.99%` of test observations (`4,943 / 38,052`) as exact `21`-feature covariate duplicates in training (`12.14%` exact 22-column copies).

### Q11. What is the Dual-Control splitting methodology, and why didn't you just use connected components across all experiments?
**Answer:** Attempting connected-component grouping simultaneously across reduced-feature sets collapses `99%–100%` of records into a single giant component. Instead, Dual-Control uses: (1) a common `21`-feature-grouped `70/15/15` primary split (`177,902 / 37,911 / 37,867`, `0` full-profile overlap) locking identical test records for valid paired tests; (2) `6` separate own-signature splits (`mode="sensitivity"`) enforcing zero overlap on reduced signatures (`A`, `B`, `B-S1`, `C-S1`, `B-S2`, `C-S2`); and (3) a `21`-feature-grouped deduplicated split (`dedup_c`, `229,474` rows).

### Q12. Why did Experiment `A` in `mode="sensitivity"` require a `±0.75` pp tolerance exception?
**Answer:** Under `A = L+D` (`9` features), `253,680` rows collapse into `17,820` signatures (`7,971` mixed groups spanning `218,998` rows, max cardinality `1,854`). A `50`-seed audit proved only `9/50` (`18%`) seeds satisfy `±0.5` pp and `±1.0%` simultaneously; under fixed `seed = 42`, `sens_A` achieved `13.369%` val positivity (`-0.564` pp), outperforming the 50-seed median without seed shopping.

### Q13. Why do `D0` (`4` feats) and `A0` (`5` feats) NOT have own-signature splits?
**Answer:** With `5` binary variables (`A0` has only `2^5 = 32` unique profiles) and `4` demographic codes (`D0` has `1,128` cells), grouping by signature would assign entire demographic/behavioral strata to one split and reflect natural population coincidence rather than respondent duplication.

### Q14. How do you guarantee zero leakage in preprocessing and identifier columns?
**Answer:** Identifier columns (`row_id`, `source_row_id`, `dedup_row_id`, `group_id`, `ID`) are guarded out in `load_experiment_splits`. Preprocessing factories (`build_linear_preprocessor`, `build_tree_preprocessor`) return unfitted `ColumnTransformer` objects embedded inside `sklearn.pipeline.Pipeline`, fitting strictly on `X_train` without SMOTE or test inspection.

---

## Section C — Modeling, Metrics, Statistics, Calibration & SHAP

### Q15. Why compare Logistic Regression, Random Forest, and XGBoost?
**Answer:** Logistic Regression serves as an interpretable, well-calibrated additive log-odds baseline (with one-hot encoded ordinals to avoid false equal-interval assumptions); Random Forest captures non-linearities and higher-order interactions via variance-reducing bagging; and XGBoost evaluates regularized sequential gradient boosting on native integer/continuous tabular features.

### Q16. How were hyperparameters and thresholds chosen without peeking at the test set?
**Answer:** Each model family evaluated a pre-specified `8`-configuration grid strictly on the `37,911`-row validation split, selecting winners by `val PR-AUC` (deterministic tie-break cascade). Validation thresholds ($\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$ maximizing specificity subject to $\text{Recall}_{\text{val}} \ge 0.75$) were frozen prior to single-pass test evaluation.

### Q17. Why did `Primary C` models get `< 0.75` test recall (e.g., `0.7411` RF `C`) even though $\tau^*_{\text{screen}}$ requires `>= 0.75`?
**Answer:** Because $\tau^*_{\text{screen}}$ was locked strictly on `val` (`n = 37,911`) where recall met `>= 0.75` (`0.7587` RF `C`, `0.7674` XGB `C`), evaluating that frozen threshold on the unseen test split (`n = 37,867`) incurs minor normal sampling variance (`0.740–0.748` near `0.75`). Re-tuning thresholds on test data would violate test-set isolation.

### Q18. Why did you prioritize PR-AUC over ROC-AUC?
**Answer:** Under `6.18 : 1` imbalance (`32,576` test negatives), ROC-AUC divides false positives by a large negative pool (`FPR`), keeping curves optimistic. PR-AUC (Average Precision) directly measures positive predictive concentration against the `0.1397` base rate.

### Q19. Explain your main confirmatory findings and why `C vs. B` is statistically significant yet small.
**Answer:** On `primary_c`, `XGBoost C` leads (`PR-AUC = 0.4383 [0.4263, 0.4503]`, `ROC-AUC = 0.8311`). Paired bootstrap ($m = 24$ Holm–Bonferroni) proves health indicators dominate (`C vs. A`: `+0.1693` PR-AUC, `p_holm = 0.0240`), whereas adding `5` binary lifestyle flags onto `H+D` (`C vs. B`) adds `+0.0038` in XGBoost (`p_holm = 0.0360`) and `+0.0028` in LR (`p_holm = 0.0240`), and fails Holm adjustment in Random Forest (`+0.0027`, `p_holm = 0.1000`). High test sample size (`n = 37,867`) gives statistical power to detect small `0.003–0.004` differences, even though health intermediates already absorb much lifestyle variance.

### Q20. How do XGBoost and Random Forest compare statistically?
**Answer:** Both tree ensembles significantly beat Logistic Regression on `B` and `C` (`+0.0200` to `+0.0224` PR-AUC, `p_holm = 0.0240`). However, **XGBoost vs. Random Forest differences on test PR-AUC (`+0.0014` to `+0.0026`) are NOT statistically significant** (`p_holm = 0.2160` to `0.4540`, McNemar `p_holm >= 0.4376`), even though XGBoost attains tiny ROC-AUC margins (`+0.0017` to `+0.0019`, `p_holm = 0.0240`) and tighter native calibration (`ECE_q = 0.0041` vs. `0.0104`).

### Q21. Why did you use stratified paired bootstrap + Holm–Bonferroni + McNemar?
**Answer:** Stratified paired bootstrap resamples identical `row_id` indices (`B = 1,000`, `seed = 42`) preserving the `13.97%` positive ratio so shared-population correlations cancel accurately in `delta` CIs. Holm–Bonferroni controls family-wise error rate across `m = 24` pre-specified tests without assuming independence. McNemar tests discordant errors specifically at deployed binary decision cutoffs ($\tau^*_{\text{F1}}$, $\tau^*_{\text{screen}}$) using exact log-space computation when $\chi^2_{\text{cc}}$ underflows `float64`.

### Q22. Why wasn't paired bootstrap used for `mode="sensitivity"` (`C-S1 vs. B-S1`, etc.)?
**Answer:** Under `mode="sensitivity"`, each experiment uses its own signature-grouped split, producing distinct test observations (`37,495–39,310` rows). Pairing predictions across non-identical test rows is statistically invalid, so own-signature sensitivity tracks are reported descriptively only.

### Q23. What caused the `0.1827` Brier score anomaly in `Primary C-S2 XGBoost`, and does it invalidate `tau_F1`/`tau_screen`?
**Answer:** Validation PR-AUC picked `xgb_d3_lr0.1_balanced` (`scale_pos_weight = 6.184476`, `0.405036`) over `xgb_d3_lr0.05_unweighted` (`0.404575`) by `+0.000461`. Because inverse weighting shifts log-odds by `+\ln(6.1845) = +1.8220`, test calibration slope stayed `0.9926` while intercept-at-slope-1 shifted to `-1.8108`, inflating mean predicted probability from `0.1397` to `0.3921`. Frozen validation thresholds (`0.61` / `0.53`) remain mathematically valid because they were selected on that same shifted probability scale, but raw weighted probabilities must never be interpreted as risk estimates.

### Q24. What did interventional SHAP reveal, and why shouldn't SHAP values be called causal?
**Answer:** All three model families agree on the exact top five predictors in `Primary C`: `GenHlth`, `Age`, `BMI`, `HighBP`, and `HighChol` (`70.86%–73.96%` of total attribution), and show lifestyle share compressing from `26.55%` (`XGB A`) to `5.04%` (`XGB C`) and rebounding to `9.78%` under `S2`. Interventional SHAP perturbs features independently off-manifold across correlated clusters (`GenHlth`–`PhysHlth` `0.45`), quantifying *model reliance* rather than causal biological effects (highlighted by `HvyAlcoholConsump` having an inverse `-0.3880` SHAP slope due to post-diagnosis/reporting patterns).

### Q25. Why can't model probabilities be displayed to users as personal diabetes percentages?
**Answer:** First, `Diabetes_binary = 1` mixes prediabetes and diabetes on a retrospective 2014 U.S. survey rather than prospective clinical risk; second, self-report biases and `~0.324` screening PPV mean a raw probability (especially if miscalibrated or unverified externally) can falsely reassure or alarm individuals. DiaPrevent therefore maps `XGBoost Primary C` solely to qualified categorical alignment bands.

---

## Section D — Software Architecture, Security, Privacy & Deployment

### Q26. Why choose FastAPI + React + PostgreSQL + Nginx in a modular monolith instead of microservices?
**Answer:** For a single-team academic health platform, a modular monolith (`api -> schemas -> services -> db/models`) provides strict separation of concerns, synchronous SQLAlchemy/ACID transactions for auth/consents/assessments, minimal operational latency, and straightforward testing without distributed RPC complexity.

### Q27. Why store access tokens in React memory and refresh tokens in `HttpOnly` cookies?
**Answer:** Storing Bearer JWTs in `localStorage` exposes them to XSS exfiltration. Holding short-lived (`15`-min) access JWTs strictly in React state while keeping rotating `256`-bit opaque refresh tokens in `HttpOnly; SameSite=Lax; Path=/api/v1/auth` cookies balances XSS resistance with seamless session persistence.

### Q28. How do you prevent CSRF and refresh-token replay attacks?
**Answer:** Protected API routes require explicit `Authorization: Bearer` headers (immune to ambient cookie CSRF). Cookie-using `/auth/refresh` and `/auth/logout` validate `Origin`/`Referer` headers alongside `SameSite=Lax`. Every refresh revokes the prior token (`revoked_at`) in `auth_sessions`; presenting a revoked token immediately invalidates the entire `token_family_id` (plus atomic compare-and-swap protection tested concurrently).

### Q29. Why Argon2id, and what parameters do you enforce?
**Answer:** Argon2id resists both GPU brute-forcing (memory-hardness) and side-channel timing attacks. We hash `12–128` char passwords with `argon2-cffi` (`memory_cost = 65536 KiB`, `time_cost = 3`, `parallelism = 2`) and run a dummy verification on unknown-email logins to prevent timing enumeration.

### Q30. How are cohort eligibility and consents enforced on the backend?
**Answer:** Registration never auto-grants `research_ml_disclaimer` or `ai_coach_disclaimer`. Before executing `MLInferenceService`, FastAPI dependency `get_eligible_assessment_user` verifies `is_adult = True`, `diabetes_care_status == 'none'`, and active `privacy_policy` + `research_ml_disclaimer` records in an append-only `consents` ledger—returning `403` otherwise. Clients cannot escalate `is_adult` via `PATCH /profile`.

### Q31. How does the runtime ML service verify model integrity without touching raw BRFSS data?
**Answer:** `scripts/bootstrap_model_bundle.py` extracts `model.joblib`, `run_summary.json`, `bundle_manifest.json`, and an anonymized `100`-row transformed `shap_background_100.npz` matrix into `MODEL_BUNDLE_DIR`. On startup, `MLInferenceService` recomputes and verifies uppercase SHA-256 checksums (`6C96570E...` and `ABE4ABDA...`); any mismatch or missing file fails closed with `503 MODEL_ARTIFACT_UNAVAILABLE`.

### Q32. How do you prevent the AI Health Coach from diagnosing users or leaking PII?
**Answer:** Four layers protect `/coach`: (1) explicit `ai_coach_disclaimer` consent gating; (2) deterministic pre-LLM emergency symptom detection (`chest pain`, `shortness of breath`, `fruity breath`, `blood sugar over 400`, `suicidal`) short-circuiting to urgent care guidance; (3) PII minimization stripping emails, names, UUIDs, and raw probabilities before sending prompts plus static CDC/NIDDK/ADA/WHO retrieval; and (4) post-LLM output verification blocking diagnostic declarations or medication-dosing advice.

### Q33. Why are `InMemoryRateLimiter` and `DeferredProductionEmailSink` flagged as deployment blockers?
**Answer:** `InMemoryRateLimiter` tracks request deques in single-process memory (it doesn't synchronize across multiple API workers), and behind `nginx` without trusted proxy header parsing, `request.client.host` collapses to the proxy IP. `DeferredProductionEmailSink` intentionally avoids hardcoding insecure SMTP credentials, logging deferral instead of sending emails in `staging`/`production`. Both require Redis + trusted-proxy IPs + real SMTP before public launch.

### Q34. How do you ensure account deletion respects privacy while keeping security audit logs?
**Answer:** `DELETE /api/v1/privacy/account` requires password re-verification, then deletes user profile, consents, assessments, results, sessions, and coach threads via cascading foreign-key rules while setting `audit_events.user_id = NULL` (which stores only opaque hashes and event codes, zero PII).

### Q35. How do Docker and Nginx harden local containerized deployment?
**Answer:** `backend/Dockerfile` runs as non-root `diaprevent` (`10001:10001`) mounting `./artifacts/bundle:ro`; `frontend/Dockerfile` builds static assets into `nginxinc/nginx-unprivileged:1.27-alpine` with `Content-Security-Policy`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, and `COOP` headers; `docker-compose.yml` exposes only `127.0.0.1:${FRONTEND_PORT:-8080}:8080`, isolating `postgres` and `backend` internally.

---

## Section E — Difficult Faculty Cross-Examination & Future Work

### Q36. If `XGBoost C` only beats `B` by `+0.0038` PR-AUC (`0.4383` vs. `0.4346`), wasn't collecting lifestyle data pointless?
**Answer:** Scientifically, null/small incremental findings are equally valuable! Our work quantifies *exactly why* binary BRFSS survey flags add little beyond clinical status (`~0.0038` PR-AUC, SHAP share dropping `26.55% -> 5.04%`): coarse yes/no habits cannot substitute for objective dietary caloric load, accelerometry, or lab biomarkers, and existing clinical status (`BMI`, `HighBP`) mediates prior lifestyle effects.

### Q37. Why didn't you apply SMOTE or oversampling to fix the `6.18 : 1` imbalance?
**Answer:** Synthesizing artificial tabular feature combinations (like fractional `GenHlth = 2.4` or synthetic comorbidities) creates off-manifold records and severely distorts baseline probability calibration without improving PR-AUC over native probability ranking + validation threshold tuning. Avoiding SMOTE kept unweighted `XGBoost Primary C` naturally well-calibrated (`ECE_q = 0.0041`).

### Q38. Could you improve performance further with deep learning or Platt scaling?
**Answer:** On `21` low-dimensional tabular features, gradient-boosted trees match or outperform MLPs while offering exact `TreeSHAP` additivity (`<= 5.48e-6`). We did not apply post-hoc Platt/isotonic calibration because it was excluded from the pre-registered Phase 3 protocol—and crucially, unweighted `XGBoost C` already achieved calibration slope `0.9973` natively; post-hoc calibration is reserved for future weighted-model protocols on a dedicated split.

### Q39. How did you verify PostgreSQL compatibility vs. SQLite?
**Answer:** Every ORM table (`10` tables, `UUID`, `JSONB`/`JSON`, `CheckConstraint`, indexes) is verified via offline PostgreSQL DDL compilation, Alembic `001_mvp_core` lifecycle tests, and live `postgres:16-alpine` execution (`test_migrations.py` and `test_postgresql_workflows.py` passing in Phase 5.13).

### Q40. What happens if someone runs the app without setting `LLM_API_KEY` or corrupts `model.joblib`?
**Answer:** Both fail closed cleanly: missing/corrupt `model.joblib` triggers `503 MODEL_ARTIFACT_UNAVAILABLE` on `/health/ready` and `POST /assessments`; missing `LLM_API_KEY` (`LLM_PROVIDER=none`) triggers `503 LLM_UNAVAILABLE` on normal chat prompts while deterministic red-flag emergency guidance remains active.

### Q41. What prevented live external LLM API verification in Phase 5.13?
**Answer:** No private third-party `LLM_API_KEY` exists on the evaluation host, and project security rules strictly prohibit fabricating API calls or asking users to paste secrets into logs/chat. Mocked OpenAI/Gemini/Ollama unit contracts (`test_coach_provider.py`) passed, while `test_live_external_llm_provider_e2e` was skipped and transparently reported as unverified until a local key is supplied.

### Q42. Why can't we deploy DiaPrevent to the public internet tomorrow using `docker-compose.yml`?
**Answer:** Public deployment requires: (1) HTTPS/TLS edge termination; (2) real production SMTP for password resets; (3) Redis-backed rate limiting across multiple API workers; (4) trusted-proxy client IP forwarding; (5) automated encrypted database backups and restore drills; (6) centralized monitoring/alerting; and (7) external legal/clinical governance review.

### Q43. How do `test_final_report_integrity.py` and your Evidence Ledger guard against reporting errors?
**Answer:** `tests/test_final_report_integrity.py` programmatically verifies Phase 3 report links, required sections, and numeric alignment against saved CSV/JSON artifacts; Phase 5.12 added a line-by-line Evidence Ledger (`reports/phase5_12_research_evidence_ledger.md`) and external citation audit (`reports/phase5_12_reference_verification.md`) linking every manuscript claim to verified source files.

### Q44. What would you do next to make DiaPrevent clinically deployable?
**Answer:** Replace cross-sectional BRFSS labels with prospective longitudinal cohort follow-up (`HbA1c` / fasting glucose onset ground truth), validate across non-U.S. diverse clinical cohorts, measure quantitative lifestyle telemetry (wearables/nutrition logs), complete external security/accessibility audits, and engage medical ethics oversight.

### Q45. How can a reviewer reproduce everything cleanly from a fresh Git clone?
**Answer:** Clone `swikarb69/DiaPrevent`, set up Python `3.11` (`.venv`) and Node `20`, run `src/data/acquire_dataset.py` $\to$ `src.data.prepare_datasets` $\to$ Phase 3 training/evaluation scripts $\to$ `scripts/bootstrap_model_bundle.py`, verify SHA-256 checksums, run `alembic upgrade head`, and execute the documented pytest + Vitest + Playwright suites.
