# Supabase authentication, metering and pricing

## Configure your own project (required for real sign-in and quotas)

Existing `.env` and `.env.local` secrets are not included in releases and are never overwritten by the code. Add settings to your existing files; do not replace the files with an example.

1. Create or choose a dedicated ResuTruth Supabase project. Do not run this schema in an unrelated HackConnect or tutor project. For a new database, run `supabase/migrations/001_auth_and_usage.sql`, `002_razorpay_test_billing.sql`, `003_privacy_and_history.sql`, and `004_release_guards.sql` in that order in its SQL Editor. For an existing database, apply only migrations you have not already applied. Do not rerun setup migrations against the same schema. These create the RLS-protected tables and service-only usage, billing, history and release-guard functions.
2. In `D:\ResuTruth\ResuTruth\backend\.env`, add:

   ```dotenv
   AUTH_REQUIRED=true
   SUPABASE_URL=https://YOUR_PROJECT.supabase.co
   SUPABASE_PUBLISHABLE_KEY=YOUR_PUBLIC_PUBLISHABLE_OR_LEGACY_ANON_KEY
   SUPABASE_SERVICE_ROLE_KEY=YOUR_BACKEND_ONLY_SECRET_OR_SERVICE_ROLE_KEY
   ```

   The backend field accepts a modern `sb_secret_...` key or a legacy `service_role` JWT. Modern secret keys are sent only in the `apikey` header; they are not bearer tokens. Keep `GROQ_API_KEY`, `AI_PROVIDER=groq`, and the other existing settings. The service-role key is privileged and must never go in Next.js, browser code, screenshots, commits or chat.
3. In `frontend/.env.local`, add the public settings only:

   ```dotenv
   NEXT_PUBLIC_API_URL=http://127.0.0.1:8001
   NEXT_PUBLIC_SUPABASE_URL=https://YOUR_PROJECT.supabase.co
   NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=YOUR_PUBLIC_PUBLISHABLE_OR_LEGACY_ANON_KEY
   ```
4. In Supabase Authentication → Providers, enable Google. Create/configure the Google OAuth client as described in the official guide. Google's authorized redirect URI is the Supabase callback shown in your project's Google provider settings, usually `https://YOUR_PROJECT.supabase.co/auth/v1/callback`.
5. In Supabase Authentication → URL Configuration, set the Site URL to `http://localhost:3001`. Add exact allowed redirect URLs `http://localhost:3001/auth/callback` and `http://127.0.0.1:3001/auth/callback`. Add your real HTTPS domain callback before deployment; avoid broad wildcards.
6. Run `npm ci` in frontend, restart both servers, and open `http://localhost:3001/sign-in`. Use the same browser and hostname throughout the PKCE flow. The browser SDK exchanges the code automatically and refreshes the session. FastAPI independently validates every metered request with Supabase Auth's user endpoint.
7. Sign in, check `FREE · 0 / 2`, and upload a text PDF. A successful full AI analysis moves usage to 1 / 2. The second reaches 2 / 2; a third is blocked on the server. Failed or AI-unavailable results show that no credit was used.

Google OAuth and your hosted Supabase project cannot be activated or verified without your project credentials and provider configuration. Automated tests use mocked identity/provider responses and a local PostgreSQL engine. No real customer accounts or paid LLM calls are created by tests.

## Server-side authority

- Default `AUTH_REQUIRED=true` fails closed when Supabase configuration is absent. `/health`, `/api/config` and pricing remain public.
- An explicit `AUTH_REQUIRED=false` is permitted for LOCAL development/tests only and prominently labeled unmetered. `ENVIRONMENT=production` rejects that bypass at startup. Never deploy a server marked development with the bypass enabled.
- Backend validates the bearer token through `/auth/v1/user`, checks the authenticated audience, rejects anonymous identities, and uses the returned UUID. It ignores user-supplied IDs, plan labels and editable user metadata.
- `profiles` contains identity/email/creation time. The effective plan comes only from a server-administered active `subscriptions` row whose entitlement dates contain now. Clients cannot edit profiles, subscriptions or usage. They can read only their own metadata through RLS. Retry results have no browser read grant.
- The Razorpay TEST module can grant Plus only from a server-verified captured payment and matching paid invoice. It is disabled until configured, rejects live keys and cannot run enabled in a production environment. See `razorpay-test-mode.md`; browser success callbacks never grant entitlements by themselves.
- `shared/plans.json` is the authoritative app configuration: Free 2, Plus 5 total, INR 0/59. Both Python and Next.js read it. Server-only RPC arguments receive those allowances; browser roles cannot execute these functions or pass their own allowance.

## Successful-use definition

A counted full analysis must produce parsed content and canonical results, with AI status `complete` and at least one Truth-Checked resume AI finding or verified rubric sample. Missing provider configuration, total AI failure, wholly rejected/empty AI output, parser errors, invalid input, backend failures, authentication errors and cancellation before completion do not count. Deterministic-only results remain visible and explicitly do not use a full-analysis credit. JD-only semantic notes do not by themselves turn a failed full analysis into a charged one.

## Atomic reservations and idempotency

The database obtains the same per-user advisory transaction lock for reserve/finish/snapshot. `used + active reservations` cannot exceed the allowance. Started rows reserve capacity; they are not consumed credits. A reservation expires after ten minutes and is recovered on the next account/reserve call if the server crashed. A unique lease prevents an old cancelled attempt completing a newer retry.

The frontend creates an opaque UUID and sends `Idempotency-Key`. It retains the pending ID and input fingerprint in tab session storage across a reload, without storing PDF/text. FastAPI hashes PDF bytes plus normalized options and binds the key to the authenticated user and input. Reusing a key with different input is rejected. A duplicate pending request returns 409 rather than starting another provider call. A completed retry replays its minimized result for 15 minutes without consuming another credit or calling AI again. After expiration, the server returns an already-completed error and never charges that key again. Intentional new analyses receive a new key. If the tab is closed or storage disabled, preserve the key in your API client when retrying; a fresh key is a new analysis request.

Client disconnect is monitored during processing; cancellation releases the reservation. There is necessarily a small delivery boundary: if the database has already committed success before the network disconnects, the result was successfully generated and is counted. The same-key replay recovers that result. A lost database acknowledgement also resolves through idempotent retry; it cannot create duplicate usage.

## Calendar periods

Both plans use UTC calendar months, not a rolling 30-day window. The UI shows the next period date/timezone. `billing_period` is fixed when the reservation is acquired. An analysis spanning midnight/month-end belongs to its reserved month and is counted there only on success. Next month's aggregate query starts at zero automatically. Subscription entitlement dates decide whether a reservation may use the Plus allowance; they do not redefine calendar usage or add five to the Free allowance. Failed/cancelled rows are excluded from successful totals.

## Temporary retry cache and privacy

After migration 003, `analysis_retry_cache` contains minimized result JSON for retry recovery: document/page/block source text, contact arrays, links and pasted JD are removed, and remaining narrative is redacted where practical. It can still contain identifying employment/project context; no raw PDF is stored. It is private, backend-only, and separate from the safe analysis-history feature. Migration 003 purges older raw-text caches. Cached results become inaccessible to replay after 15 minutes. Account/reserve calls purge expired entries globally. For timely physical deletion even when no users are active, enable Supabase Cron and schedule the following function every five minutes:

```sql
select cron.schedule('resutruth-purge-retry-cache', '*/5 * * * *',
  $$select public.resutruth_purge_retry_cache();$$);
```

Enable Cron using the Supabase dashboard first; the app migration does not silently enable extensions or create jobs. The app also attempts cleanup on startup and every minute while running. Without successful cron/app/account cleanup, expired rows remain physically stored; replay still checks expiry. Supabase backups/log retention are governed by your provider settings; expiry is not a promise of deletion from backups. Usage records retain only IDs, input fingerprints, statuses and timestamps after cache deletion. Deleting an auth user cascades through their profile, subscription and usage/cache rows.

## Pricing

`/pricing` and the landing page share one two-plan component. `/checkout` is unavailable until test billing is configured; then it loads official Razorpay test Checkout. This app does not collect raw payment-card details or enable production money. Existing features (Truth Roast/Check/Score, ATS, basic JD and Recruiter View) are included in Free. Plus currently advertises only a planned larger allowance and existing Free functionality. No advanced history/improvement feature is falsely advertised as available.

## Checks

```powershell
# backend directory
.\.venv\Scripts\python.exe -m pytest -q

# frontend directory
npm test
npm run test:db
npm run lint
npm run typecheck
npm run build
```

`test:db` runs the actual migration and metering SQL in PGlite PostgreSQL, with minimal test-only auth roles. It tests Free/Plus limits, failed/duplicate completion, reservations, leases, monthly rollover, retry expiry and RLS/privilege denial. It is not a hosted Supabase load test. Browser auth tests need the clearly synthetic public build configuration documented in the verification report; they never sign in to a real Google account.

Official references:
- https://supabase.com/docs/guides/auth/social-login/auth-google
- https://supabase.com/docs/guides/auth/sessions/pkce-flow
- https://supabase.com/docs/reference/javascript/auth-getuser
- https://supabase.com/docs/guides/database/functions
- https://supabase.com/docs/guides/database/postgres/row-level-security

- https://supabase.com/docs/guides/getting-started/api-keys

## Privacy-safe analysis history

Migration 003 adds account-isolated recent analyses and saved score/category summaries at `/dashboard`. Both plans use the same retention. Original PDFs and resume/JD text are not stored in history. Deleting a record clears its summary and retry copy, preserving usage/idempotency records. See [privacy-and-history.md](privacy-and-history.md) for exact setup, cleanup, retained metadata and limitations.

The release-candidate backend enforces verified Google identities using trusted Supabase app metadata and email confirmation, not merely the presence of a bearer token. Unverified, anonymous and email-only identities are not accepted by this Google-only MVP. Keep unused sign-in providers disabled in the hosted project and verify actual Google identity fields during staging checks.
