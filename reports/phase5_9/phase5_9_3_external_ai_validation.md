# DiaPrevent — Phase 5.9.3: External AI Provider Validation Report

**Date:** 2026-12-19  
**Stage Status:** **BLOCKED / NOT VERIFIED FOR LIVE EXTERNAL API** (No external API key configured; HTTP adapter transport, timeout/error handling, PII minimization, and safety guardrails verified)

---

## 1. Provider Abstraction & Security Audit

Inspected [`llm_client.py`](../../backend/app/services/llm_client.py), [`coach_safety.py`](../../backend/app/services/coach_safety.py), [`rag_service.py`](../../backend/app/services/rag_service.py), [`coach_service.py`](../../backend/app/services/coach_service.py), and [`coach.py`](../../backend/app/api/routes/coach.py):

- **Smallest-Risk Supported Cloud Providers:** `OpenAILLMClient` (`POST {base_url}/chat/completions`, `Bearer` header) and `GeminiLLMClient` (`POST {base_url}/models/{model}:generateContent`, `x-goog-api-key` header — never passed in URL query strings). Optional future `OllamaLLMClient` supported cleanly.
- **Fail-Closed Default (`LLM_PROVIDER=none` or missing `LLM_API_KEY`):** Uses `UnconfiguredLLMClient` raising `503 LLM_UNAVAILABLE` rather than fabricating LLM replies.
- **Error, Timeout & Secret Redaction:** Upstream timeouts (`LLM_TIMEOUT_SECONDS = 15.0` default), HTTP `429`/`5xx`, and malformed/empty JSON payloads map to `503 LLM_UNAVAILABLE`; logger records only exception class names without keys, prompts, URLs, or headers.
- **PII Minimization & Safety Priority:** Outbound payloads omit email, display name, UUIDs, IP hashes, and `predicted_probability`. Acute emergency red-flag detection (`pre_llm`) runs *before* calling `LLMClient`, and `post_llm` verification blocks diagnosis/dosing/risk-% claims regardless of upstream reply or prompt injection.

---

## 2. Verification Results

- **HTTP Adapter & Error-Handling Suite ([`backend/tests/test_coach_provider.py`](../../backend/tests/test_coach_provider.py)):**
  - Simulated HTTP transport checks verified `OpenAILLMClient`, `GeminiLLMClient`, and `OllamaLLMClient` valid parsing, `ReadTimeout` (`503`), HTTP `429`/`502` (`503`), malformed JSON (`503`), and zero secret logging.
- **Live External Provider Test (`@pytest.mark.external_ai`):**
  - `test_live_external_llm_provider_e2e` **SKIPPED** because `DIAPREVENT_LIVE_LLM_TEST` and `LLM_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` are unset on this host.
  - A simulated HTTP transport test is **not** counted as live external-provider verification.

---

## 3. Exact User Commands to Execute Live External Provider Validation

To validate against a live cloud provider using disposable non-PHI prompts (never commit API keys):

```powershell
$env:DIAPREVENT_LIVE_LLM_TEST="1"
$env:LLM_PROVIDER="gemini"        # or "openai"
$env:LLM_MODEL="gemini-2.5-flash" # or "gpt-4o-mini"
$env:LLM_API_KEY="<YOUR_DISPOSABLE_TEST_API_KEY>"
.\.venv\Scripts\python.exe -m pytest backend/tests/test_coach_provider.py -m external_ai -v

# Clean up credentials from shell session afterward
Remove-Item Env:DIAPREVENT_LIVE_LLM_TEST, Env:LLM_PROVIDER, Env:LLM_MODEL, Env:LLM_API_KEY
```
