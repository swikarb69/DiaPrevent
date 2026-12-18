# DiaPrevent Phase 5.10 — Stage 5.10.3: Real External AI Provider Validation Report

**Date:** 2026-12-19  
**Repository:** `D:\00. GITHUB\DiaPrevent` (`main`)

---

## 1. Live Provider Execution Status: **NOT CONFIGURED / SKIPPED**

An inspection of process environment variables (without printing any credential values) and localhost ports confirmed:

- `LLM_PROVIDER`: unset (defaults to `none`)
- `LLM_API_KEY` set: `False`
- `OPENAI_API_KEY` set: `False`
- `GEMINI_API_KEY` set: `False`
- `LLM_BASE_URL` set: `False`
- `DIAPREVENT_LIVE_LLM_TEST`: unset
- Local Ollama (`127.0.0.1:11434`): not listening

Consequently, `test_live_external_llm_provider_e2e` (`@pytest.mark.external_ai`) **skipped cleanly** (`DIAPREVENT_LIVE_LLM_TEST != '1'`). **No external AI provider call was claimed or simulated.** Per Phase 5.10 rules, this missing optional credential does not block the remaining infrastructure rehearsal stages.

---

## 2. Supported Provider Architecture & Contract Verification

Inspected [llm_client.py](../../backend/app/services/llm_client.py), [coach_service.py](../../backend/app/services/coach_service.py), and executed `backend/tests/test_coach_provider.py`, `backend/tests/test_coach_safety.py`, and `backend/tests/test_coach_api.py` (**14 passed, 1 skipped in `8.03s`**):

1. **Supported Providers:**
   - `openai` (`OpenAILLMClient`) — HTTPS Chat Completions via `Authorization: Bearer` header.
   - `gemini` (`GeminiLLMClient`) — HTTPS `generateContent` via `x-goog-api-key` header (key never placed in URL query strings).
   - `ollama` (`OllamaLLMClient`) — optional local HTTP endpoint (`/api/chat`).
   - `none` (`UnconfiguredLLMClient`) — strict fail-closed default raising `503 LLM_UNAVAILABLE`.
2. **Exact Environment Variables:**
   - `LLM_PROVIDER` (`none` | `openai` | `gemini` | `ollama`)
   - `LLM_API_KEY` (required when `LLM_PROVIDER` is `openai` or `gemini`)
   - `LLM_MODEL` (optional override; defaults per adapter)
   - `LLM_BASE_URL` (optional endpoint override)
   - `LLM_TIMEOUT_SECONDS` (bounded `1.0`–`60.0s`, default `15.0s`)
   - `COACH_RATE_LIMIT_PER_HOUR` (per-user/IP API quota, default `30`)
3. **Timeout, Malformed Response & Upstream Error Handling:**
   - Outbound calls use single bounded-timeout requests (`timeout=self._timeout`) without blocking retries on web worker threads.
   - Timeouts (`httpx.ReadTimeout`), HTTP `429` rate limits, `502` gateway errors, and malformed/empty JSON payloads all log only the exception class name (`reason=type(exc).__name__`, zero secret logging) and return `503 LLM_UNAVAILABLE`.
4. **Trusted Grounding, PII Minimization & ML Separation:**
   - Emergency symptoms (`chest pain`, `shortness of breath`, glucose > `400`, DKA indicators, self-harm) trigger deterministically pre-LLM (`test_coach_safety.py`).
   - `_extract_non_pii_assessment_context` passes only `result_tier`, boolean operating-point flags, and directional top-5 SHAP feature names — excluding user IDs, emails, raw `inputs_json`, and raw `predicted_probability`.
   - Post-LLM verification blocks clinical diagnoses, medication dosing, and risk percentages (`test_post_llm_verifier_blocks_diagnosis_dosing_and_risk_percentages`), while `coach_service.py` enforces read-only citations grounded in curated trusted sources.

---

## 3. Secure Instructions to Run Live External Provider Validation Later

In an environment where the user sets their own credential in shell memory (never committed to `.env` or Git):

```powershell
$env:LLM_PROVIDER = "openai"   # or "gemini"
$env:LLM_MODEL = "gpt-4o-mini" # or "gemini-2.5-flash"
$env:LLM_API_KEY = "<USER_PROVIDED_API_KEY>"
$env:DIAPREVENT_LIVE_LLM_TEST = "1"
.venv\Scripts\python.exe -m pytest -m external_ai -v
```
