# Contributing

Use synthetic resumes only. Never commit real resumes, customer results, environment secrets, access tokens, screenshots containing personal information or live payment fixtures.

1. Set up frontend/backend using README. Auth defaults to required. Use an isolated Supabase test project, or explicit local-only `AUTH_REQUIRED=false` for unmetered preview.
2. Keep deterministic rules, canonical contracts, Truth Check and documented score formulas consistent. A real quote is necessary but not sufficient to establish that every surrounding claim is factual.
3. Add a failing regression for a demonstrated correctness/security defect, fix the cause, then run backend pytest, frontend lint/typecheck/unit/database/build/browser checks. Do not skip, xfail or delete a failing test to make CI green.
4. Never require paid/live AI, real Google accounts or Razorpay requests in automated tests. Mock those boundaries; use actual parser models and PostgreSQL SQL/RLS tests.
5. Browser tests use the built app and an isolated local API; stop existing servers on 3001/8001 first. Standard setup is `npx playwright install --with-deps chromium`. A local executable override is supported for constrained environments; do not commit a downloaded browser.
6. Migrations are append-only and run once in order. Include rollback/backup advice for production data, enforce ownership and server-only quota/entitlement writes, and test across users and retry races.
7. Do not change pricing, enable live payments, introduce new data retention or weaken auth/CORS in a cleanup PR. Describe limitations plainly.

This public source release uses AGPLv3; see LICENSE and THIRD_PARTY_NOTICES.md. Preserve upstream notices. Dependency audit findings must be reported with runtime vs development scope; do not use `npm audit fix --force` to downgrade tooling blindly.
