# Razorpay TEST billing verification — 1 November 2026

Release: ResuTruth 0.12.0. Live keys and billing enabled in production are rejected; billing defaults to disabled. Existing environment secrets are not included in this release.

## Results

| Check | Result |
| --- | --- |
| Backend pytest | 211 passed |
| Backend application import and `/health` | Passed |
| Default billing configuration | Disabled; test mode only |
| Frontend ESLint | Passed |
| Frontend TypeScript | Passed |
| Frontend unit tests | 9 passed |
| PostgreSQL billing and quota tests (PGlite) | 21 passed |
| Next.js production build | Passed |
| Chromium browser tests | 24 passed |

The backend emitted one dependency deprecation warning about Starlette's HTTPX TestClient integration. It did not fail startup or tests.

## Scope and evidence

Provider tests use HTTPX mock transports and mock provider objects; identity tests mock external Supabase responses. The SQL tests execute both migrations and the real billing/quota functions in PostgreSQL through PGlite, including browser-role permission checks. Browser tests run the built frontend and real deterministic backend for PDF upload/rendering; billing scenarios intercept identity/provider/checkout responses. No automated test purchases anything or calls paid AI.

Billing coverage includes subscription ownership, HMAC verification over original webhook bytes, server verification of captured payments and associated paid invoices, amount/currency checks, mandate-only callbacks, failed payments, cancellation, renewal, expiry, refund tombstones, duplicate and out-of-order delivery, worker leases, crash recovery, retry limits, and uncertain creation recovery. Frontend tests verify that success callbacks cannot activate Plus before server confirmation, rejected callbacks remain Free, checkout retries reuse identity, and live-key responses are blocked.

Quota tests verify five TOTAL monthly analyses for Plus. Upgrading an account with two Free analyses already used displays Plus 2/5; a new account displays Plus 0/5. Payment events never reset analysis usage.

Existing PDF selection, drag/drop, validation, corrupted files, PDF.js rendering, rotated/cropped evidence alignment, annotations, dashboard filters, mobile layout, recruiter evidence and tone invariance remain covered. The PDF parser, deterministic rules/section parser, Truth Check verifier and evidence matcher were compared byte-for-byte with the prior release and are unchanged.

## External integration remaining

No merchant Razorpay test credentials or hosted Supabase configuration were available here. A real Razorpay TEST transaction, real Google sign-in and public webhook delivery were **not** executed. Complete the exact dashboard, migration, secret configuration and test-transaction checklist in [razorpay-test-mode.md](razorpay-test-mode.md). Mock tests cannot establish that a merchant account is correctly configured.

The explicit command `python -m app.billing.manual_check --test` performs a real test-plan GET only after credentials are configured. It cannot charge money and is not a substitute for the documented checkout/webhook round trip.

## Files changed

- Backend: new `app/billing/` provider, models, service, routes and manual check; application configuration/lifespan; `.env.example`; isolated test fixtures and billing tests.
- Database: `supabase/migrations/002_razorpay_test_billing.sql` adds service-only billing persistence, durable inbox, payment proofs, revocations and transactional entitlement functions.
- Frontend: test checkout, upgrade link, billing types, pricing/navigation/quota integration, billing styles, package version and PostgreSQL/browser tests.
- Documentation: README, auth/usage guide, this verification report and the exact Razorpay test-mode setup guide.

The archive excludes actual environment files, dependency directories, virtual environments, browser screenshots and generated build output. Apply migration 002 once to an existing database; do not rerun migration 001 or overwrite current secret files.
