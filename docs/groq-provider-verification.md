# Prompt 5.5 — Groq provider update

## Files changed

- `backend/app/ai/groq.py` (new): Groq Responses transport, strict canonical schema adaptation, error classification and parsed retry/reset metadata.
- `backend/app/ai/providers.py`: selectable Groq/Gemini factory; existing provider protocol retained with AIProvider alias; mocks remain explicitly injected.
- `backend/app/config.py`, `backend/.env.example`: Groq primary selection, secret key/model, bounded output/input settings.
- `backend/app/ai/input.py`: configurable input limits using the existing redaction/structured preparation.
- `backend/app/ai/service.py`: requested graceful unavailability warning; existing single schema retry and Truth Check call retained.
- `backend/app/ai/manual_groq_check.py` (new): opt-in synthetic-resume live check.
- `backend/tests/test_groq.py` (new), `backend/tests/test_ai.py`: mocked transport, adversarial pipeline tests and explicit Gemini factory regression.
- `README.md` and this report: update/start/key/model/test instructions and limits.

## Architecture

Parser → existing deterministic engine → selected AIProvider (Groq primary, Gemini explicitly selectable, Mock injected for tests) → Pydantic schema validation → existing Truth Check → canonical response → existing frontend.

No deterministic-engine, evidence-verifier, public-model or frontend contract changes were made. No XAI provider was added. The uploaded copy is version 0.4.0 and has no scoring or tone transformation modules; those stages were not invented or implemented as part of this provider update. Future stages can consume the same canonical findings after Truth Check.

Groq-specific HTTP code is confined to `ai/groq.py`. The default is `openai/gpt-oss-120b` through `https://api.groq.com/openai/v1/responses`. GPT-OSS models use medium reasoning, a 4,096-token total output budget, and at most eight concise prioritized findings requested. Only completed assistant output_text items are consumed; reasoning, tool output and raw envelopes are never exposed. No tools or streaming generation are enabled.

Strict JSON Schema comes from AIOutput, with closed objects, every canonical property required (including finding_type), and const converted to enum. Provider schema length/range keywords are omitted for compatibility; the original stricter Pydantic model still enforces all ranges, string lengths and maximum 20 findings before Truth Check. No Groq-specific finding format exists.

Input defaults: 18,000 resume characters, 4,000 JD characters. Existing redaction removes detected contact values; PDF bytes/filename/geometry are not sent. This is not complete anonymization. Truncation uses the existing UI flag. Defaults can be configured in the backend .env.

## Secrets and model selection

Add/update only these settings in `D:\ResuTruth\ResuTruth\backend\.env`:

```dotenv
AI_PROVIDER=groq
GROQ_API_KEY=your_actual_key
GROQ_MODEL=openai/gpt-oss-120b
```

Existing Gemini keys may remain. `AI_PROVIDER=gemini` explicitly selects Gemini. Groq failures never automatically call Gemini. Missing keys return deterministic-only results. `mock`/`none` selections disable live providers; application mocks require explicit injection, preventing accidental synthetic feedback in production.

To change models, edit GROQ_MODEL and restart the backend. A model must support strict schema output on the Responses API. GPT-OSS 20B/120B receive medium reasoning; other configured models omit that control. Unsupported models gracefully return deterministic results rather than weakening validation.

## Failure and rate limits

One primary analysis request; only invalid final JSON/Pydantic output can trigger one corrective request. HTTP 429, authentication failures, request/model errors, timeouts, provider outages, oversized/malformed/incomplete HTTP envelopes and refusals do not retry. No automatic endpoint fallback, repeated backoff or live-provider switch exists.

429 errors read Retry-After (seconds or HTTP date) and Groq reset duration headers into internal error metadata. No provider error bodies, keys or request payloads appear in the warning:

“AI interpretation is temporarily unavailable. Your deterministic resume checks are still available.”

No shared distributed rate limiter or quota scheduler is added; repeated explicit user submissions can still consume provider quota. Free-tier availability and limits depend on account/model and can change. These budgets improve efficiency but cannot guarantee quota availability. Medium reasoning uses part of the output budget; an incomplete answer safely falls back to deterministic results.

## Verification

124 backend tests passed. Existing parser/rule/Truth Check tests are retained. Groq tests use only HTTP MockTransport, including valid structured output, schema corrective retry once, missing key, 429 header parsing/no retry, auth/model/outage failures, timeout, oversized/malformed/incomplete/refused envelopes, factory selection, model controls and public API serialization.

Adversarial Groq pipeline tests reject fabricated evidence, invented metrics, missing detected links/skills and future expected graduation criticism. Unsupported suggested percentages become placeholders. Injection text remains in untrusted input and cannot become system instructions; mocked extra score fields are rejected by Pydantic. Mock tests validate application safeguards, not a guarantee of live-model obedience or perfect semantic truth. Existing Truth Check limitations still apply.

Backend import/startup and `/health` passed. Frontend lint, typecheck and build passed. One upstream TestClient/httpx deprecation warning remains; no test failed. The latest compatible dependencies resolved from requirements.txt during verification (FastAPI 0.143.0, Pydantic 2.14.1, httpx 0.28.1). Runtime dependency ranges were not changed.

No live Groq API calls were made. No key was included in the source upload. Optional manual command, from backend:

```powershell
.\.venv\Scripts\python.exe -m app.ai.manual_groq_check --live
```

This explicitly consumes quota using a synthetic PDF and may send one corrective retry. It exercises parser, deterministic engine, Groq, Pydantic and Truth Check, printing only model/status/counts. It is not collected by pytest.

Official implementation references:
- https://console.groq.com/docs/responses-api
- https://console.groq.com/docs/structured-outputs
- https://console.groq.com/docs/rate-limits

## Windows update

Stop both servers, download the updated ResuTruth-Current.zip into Downloads, and run:

```powershell
Expand-Archive -Path "$HOME\Downloads\ResuTruth-Current.zip" -DestinationPath "D:\ResuTruth" -Force
```

The updated archive contains a ResuTruth root folder. It excludes `.env`, `.env.local`, installed packages and generated caches; existing local secrets are preserved. Restart the backend with the existing Uvicorn command and the frontend with npm run dev. The root README contains complete commands. No Stage 6 work was started.
