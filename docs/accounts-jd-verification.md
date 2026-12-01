# Accounts, JD Match, Recruiter View and pricing — verification

## Result

Implemented on top of the existing app; no restart or deterministic-engine replacement. Original PDF parser, deterministic rules/sections, evidence matcher and core Truth Check verifier match the prior PDF-fix release byte-for-byte.

### Verified here

- **177 backend tests passed**, including the original regressions, explicit JD list/title handling, grounded/ungrounded semantic JD notes, semantic notes not changing local scores, student recruiter context, no invented projects, auth error safety, forged client plan metadata ignored, full-success counting, parser/backend/AI failure release, idempotent replay without another AI call, disconnect cancellation, production auth-bypass rejection bearer-auth OpenAPI documentation and modern/legacy privileged-key header handling.
- **9 frontend unit tests passed:** pending request identity across rerenders/reloads, account/input isolation, intentional new request after success, tone invariance, filters and annotation coordinate/priority logic.
- **8 real PostgreSQL migration/function tests passed** in PGlite. Scenarios combine new Free user, first/second successful analysis, third blocked, Plus fifth/sixth boundaries, duplicate completion/replay, failure/cancellation release, stale lease recovery, pending-reservation last-credit protection, calendar rollover, retry-cache expiry, RLS cross-account isolation and denial of browser writes/RPC execution.
- **17 Chromium browser tests passed** against a production frontend and isolated local API. Covers two-plan pricing, honest checkout, auth gating with working file chooser, mocked Google PKCE redirect and code exchange/callback, authenticated usage/idempotency headers, recruiter evidence, exhausted quota/upgrade messaging, normal PDF rendering and interactions, mobile layout, real multipart local upload, invalid/empty/large/corrupted PDF errors, network retry, and older backend response handling.
- Frontend lint, TypeScript typecheck and production build passed. Backend import/startup and `/health` passed.

Automated tests made **no live Groq/Gemini requests** and created no real Google accounts. Supabase auth/provider network responses were mocked; metering SQL itself ran on PostgreSQL rather than a reimplemented quota counter. The local real-upload browser backend explicitly used `AI_PROVIDER=none`, `AUTH_REQUIRED=false`, `ENVIRONMENT=test`. Unit/API tests inject mock providers and users. The browser suite refuses to reuse an unknown running server.

The 17-test browser run used these clearly synthetic public build settings (not credentials for a live project):

```powershell
# From frontend; stop development servers before running E2E.
$env:NEXT_PUBLIC_API_URL="http://127.0.0.1:8001"
$env:NEXT_PUBLIC_SUPABASE_URL="https://resutruth-test.supabase.co"
$env:NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY="sb_publishable_synthetic_test"
npx playwright install chromium
npm run build
npm run test:e2e
```

Use a separate test terminal, then close it so these environment overrides do not mask real `.env.local` settings when starting your app. Browser fixtures are clearly synthetic. Chromium was supplied through a compatible local binary in this environment because the normal browser installer was unreliable; the standard user command above remains supported.

### Still requires your configuration

A live hosted Supabase migration, real Google consent/redirect setup and the user's Groq key cannot be verified here because those credentials/projects were not provided. This is not a claim of live production readiness or a multi-instance load test. Windows commands are documented, but the Windows operating-system picker was not manually operated in this Linux test environment. OCR, payments, permanent history and advanced premium-only tools were not added.

## Files and architecture

| Area | Files |
|---|---|
| Shared pricing | `shared/plans.json`, `backend/app/plans.py`, `frontend/src/lib/plans.ts` |
| Auth/usage | `backend/app/auth.py`, `usage.py`, `config.py`, `main.py`, `supabase/migrations/001_auth_and_usage.sql` |
| JD and recruiter | `backend/app/jd.py`, `recruiter.py`, `report_models.py`, `responses.py`, additive AI schema/prompt/service changes |
| Auth UI | `frontend/src/lib/supabase.ts`, `api.ts`, `idempotency.ts`, `components/auth-provider.tsx`, `sign-in-form.tsx`, `navigation.tsx`, `upload-form.tsx`, sign-in/callback routes and layout |
| Results/pricing UI | `components/recruiter-view.tsx`, `pricing.tsx`, `results-dashboard.tsx`, global styles, landing/pricing/checkout pages, response types |
| Tests and setup | New backend account/JD-recruiter tests, PostgreSQL migration tests, browser account tests, refreshed synthetic fixtures, package lock, environment examples, README and these docs |

The frontend forwards a Supabase access token; FastAPI validates it with Supabase Auth. The server chooses the effective plan from trusted subscription dates, then calls service-only atomic PostgreSQL reserve/finish functions. An idempotency key is bound to the user and input hash. Only usable Truth-Checked full AI output commits success. Failures release the reservation and never count as a successful use. Successful retries replay a private short-lived result. Calendar aggregates require no monthly row reset. No frontend counter is trusted.

JD semantic relationships are optional additions to the same primary AI response and pass the existing Truth Check. Local coverage formulas remain authoritative. Recruiter View selects supported existing evidence; it does not ask the model to invent recruiter facts. All observations remain professional across tone modes.

## Retention and rollout

Read `auth-and-usage.md` before enabling public access. Retry recovery temporarily stores extracted result JSON in the private database cache, while raw PDFs remain unstored. Logical retry expiry is 15 minutes. Configure the documented five-minute purge schedule for timely physical deletion when idle; otherwise a later account/reserve call purges expired rows. This is not an analysis-history entitlement.

Default auth is fail-closed. An explicitly labeled local development bypass exists for testing without a Supabase project and is rejected in production. The existing `.env` and `.env.local` files are untouched. No service key, real AI key, payment handler or fabricated premium entitlement is included in the source package.


## Reverification — 1 November 2026

Reran frontend lint/typecheck/build, all 9 frontend unit tests, all 8 PostgreSQL tests, backend import/health and all 17 browser tests. Added three JD regressions covering inline Required/Preferred labels and common heading variants. One new test exposed a priority bug: a later Preferred heading on the same line could incorrectly classify an earlier required term as preferred. The parser now segments explicit headings before applying section priority. All 177 backend tests pass after the fix. No runtime credentials or secret files changed.

Live Google/Supabase and Groq remain unverified; automated auth/AI responses are mocked. Real hosted setup and the user's Windows app must be tested separately before declaring that installation fully operational.
