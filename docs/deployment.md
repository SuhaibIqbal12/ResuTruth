# Deployment runbook — release candidate 0.14.0

**Status: configuration prepared and tested locally; no Vercel/Render/Supabase deployment has been performed or verified.** These steps require the project owner's dashboard access. Do not describe the app as production-ready until the final checklist passes against actual hosts and credentials.

## Topology and host choice

Frontend: Vercel Next.js project rooted at `frontend/`. Backend: Render native Python Web Service rooted at the **repository root**, with sibling `shared/` available. Database/Auth: existing Supabase. AI: backend-only Groq or optional Gemini. No new database host, object storage, Docker requirement or microservice architecture is introduced.

`render.yaml` selects Free explicitly for a low-cost portfolio preview. Render documents Free idle spin-down after 15 minutes, an approximately one-minute wake-up, ephemeral local files and usage limits, and advises against using Free for production applications. For a real public service, choose an appropriate paid always-on compute plan only after reviewing its current cost and resource needs; this repository does not automatically purchase one. Keep Supabase Cron enabled independently of the web process. Razorpay remains **disabled in production**; this release cannot accept real-money Plus payments.

## 1. Prepare the public repository

1. Unpack the complete source root. Keep `frontend/`, `backend/`, `shared/`, `supabase/` and `render.yaml` together. Never publish your virtual environment, `.env` files, customer resumes or browser screenshots.
2. Run `python tools/audit_source.py`. Review staged files with `git diff --cached --stat` and `git diff --cached` privately. Scan the actual repository's git history with your chosen secret-scanning tool; that history was not available for this review. `.gitignore` cannot remove secrets already committed. Rotate any discovered real keys before publication.
3. Publish the source to your own repository and retain a release tag/commit for the version you deploy. Set the source URL below to that public version. LICENSE is AGPLv3, consistent with the open-source PyMuPDF dependency; review THIRD_PARTY_NOTICES.md before proposing a proprietary distribution.
4. The supplied GitHub Actions workflow runs no live/paid AI/payment calls. Verify it in the actual repository before treating CI as proven; only local commands have been executed here.

## 2. Supabase — migrations and Auth

1. Use an isolated staging project first. Back up an existing production database and inspect its applied migrations before running SQL. Keep frontend and backend on the same Supabase project.
2. In SQL Editor, apply **only migrations not already applied**, in this order:

   - `001_auth_and_usage.sql`
   - `002_razorpay_test_billing.sql`
   - `003_privacy_and_history.sql`
   - `004_release_guards.sql`

   These are run-once SQL Editor migrations, not a claim that a hosted project has been migrated. Do not rerun 001–003 over existing tables. Migration 003 clears old raw-text retry copies; completed usage remains. Migration 004 fixes month-crossing completion and adds per-user attempt counters; it does not reset monthly usage.
3. Copy the project URL and a publishable/legacy anon key for the frontend and backend. Keep the service-role/modern secret key **only** on the backend. Do not use a secret/service-role key as a `NEXT_PUBLIC_` value.
4. Enable Google in Authentication → Sign In / Providers. Configure a Google OAuth web client in Google Cloud. Its authorized redirect URI is the **Supabase callback displayed in that provider screen**, normally `https://YOUR_PROJECT.supabase.co/auth/v1/callback`, not the frontend callback. Put the client ID/secret in Supabase, not browser code. Follow Google's app publishing/test-user requirements for your actual OAuth configuration.
5. After obtaining the final Vercel hostname in step 4, set Authentication → URL Configuration → **Site URL** to that frontend origin. Add the exact `https://YOUR_FRONTEND/auth/callback` redirect. Keep `http://localhost:3001/auth/callback` only if you still need local testing. Production redirects should be exact; do not allow arbitrary preview domains to reuse production auth/database access.
6. Enable Supabase Cron/`pg_cron` in the dashboard. If no equivalent purge job exists, schedule once:

   ```sql
   select cron.schedule('resutruth-purge-retry-results', '*/5 * * * *',
     $$select public.resutruth_purge_retry_cache();$$);
   ```

   Inspect job runs for failures. App/account cleanup is a fallback, not a replacement while Render sleeps. Backups have separate retention.
7. Validate grants/RLS in your actual project. Browser roles should only read their own profile/subscription/usage/history rows and cannot write plans, quotas, history or billing tables. They must not execute completion/reservation/entitlement RPCs. Local PostgreSQL tests cover these policies; they do not establish that your hosted database has identical settings.

## 3. Render — backend

Use New → Web Service and connect the repository. Choose native **Python**, not a static site. Alternatively import `render.yaml` as a Blueprint after reviewing it. Review costs before creating/upgrading resources.

| Dashboard setting | Exact value |
| --- | --- |
| Root Directory | Leave blank (repository root) |
| Build Command | `pip install -r backend/requirements.lock.txt` |
| Start Command | `sh backend/scripts/start.sh` |
| Health Check Path | `/health` |
| Python | `PYTHON_VERSION=3.12.14` |
| Auto-deploy | Off for this controlled release |

The start script changes into backend and binds Render's `$PORT` on `0.0.0.0`, one worker, eight concurrent requests. Request bodies have a thirty-second deadline in addition to the byte limit. Hosted parsing/rules use one ephemeral child with a 256 MiB Linux address-space limit, ten-second CPU cap and fifteen-second wall deadline. This limits resources; it is not an OS security sandbox.

Set Environment values (actual secrets go directly into the dashboard, never a commit):

```dotenv
ENVIRONMENT=production
AUTH_REQUIRED=true
SUPABASE_URL=https://YOUR_PROJECT.supabase.co
SUPABASE_PUBLISHABLE_KEY=YOUR_PUBLIC_KEY
SUPABASE_SERVICE_ROLE_KEY=YOUR_BACKEND_ONLY_SECRET
CORS_ORIGINS=["https://YOUR_FRONTEND_DOMAIN"]
AI_PROVIDER=groq
GROQ_API_KEY=YOUR_BACKEND_ONLY_GROQ_KEY
GROQ_MODEL=openai/gpt-oss-120b
RAZORPAY_ENABLED=false
PDF_WORKER_MEMORY_MB=256
PDF_WORKER_TIMEOUT_SECONDS=15
```

If the frontend hostname is not known yet, temporarily use `CORS_ORIGINS=["https://bootstrap.invalid"]`. This deliberately allows no usable browser origin while bootstrapping. Replace it with the actual Vercel domain before end-to-end testing; do not leave it as a production setting. An already-owned frontend custom domain avoids this temporary step.

Hosted startup rejects missing Supabase configuration, auth bypass and unsafe/local CORS origins. It also calls the service-only `resutruth_release_check()` RPC and refuses to boot unless database migration 004 is present and reachable. Missing AI credentials still allow deterministic fallback with a clear warning and no full-analysis credit; that fallback is not proof that live roasting works. Save/redeploy after changing settings. Record the actual `https://...onrender.com` service origin and verify `/health` returns `status: ok`. Health checks prove liveness, not successful Auth/RLS/AI/migrations.

No persistent disk is needed. Request PDFs are temporary; minimized retries/history live in Supabase. Keep server/API/body debugging disabled and configure logging/monitoring without resume contents.

## 4. Vercel — frontend

1. Add New → Project → import the repository. Framework Preset **Next.js**. Root Directory **`frontend`**. Select Node **24.x** to match the audited local runtime family (22.13+ is supported by package engines, but the local audit used Node 24).
2. In Root Directory settings, ensure **Include source files outside of the Root Directory in the Build Step** is enabled: `src/lib/plans.ts` imports `../shared/plans.json` relative to the frontend tree. Do not upload frontend alone. Keep the default Next.js output directory; this is not a static export.
3. Install command **`npm ci`**. Build command **`npm run build`**. The prebuild copies PDF.js worker/fonts/CMaps/WASM and licenses. Browser rendering has separate canvas/image budgets. `next.config.mjs` adds response headers and checks cloud environment values before bundling.
4. Set Production environment variables:

   ```dotenv
   NEXT_PUBLIC_API_URL=https://YOUR_ACTUAL_BACKEND.onrender.com
   NEXT_PUBLIC_SUPABASE_URL=https://YOUR_PROJECT.supabase.co
   NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=YOUR_PUBLIC_KEY
   NEXT_PUBLIC_SOURCE_URL=https://github.com/YOUR_ACCOUNT/YOUR_REPOSITORY/tree/YOUR_RELEASE_TAG
   NEXT_TELEMETRY_DISABLED=1
   ```

   Use the backend **origin**, without `/api`, credentials, query or fragment. Public variables are frozen into the build: redeploy after editing them. No `GROQ_API_KEY`, service-role, Razorpay secret or webhook secret belongs on Vercel. The source URL must be publicly accessible and point to the actual deployed source. For non-Vercel hosting, set `RESUTRUTH_DEPLOYMENT=true` during build to enable the same checks.
5. Deploy and record the actual frontend origin. Set the final Supabase Site URL/exact callback from step 2 and replace Render's bootstrap CORS value with this origin. Save/redeploy the backend. Include both apex/www only if both are controlled and actually used. Never use `*` or a regex matching every Vercel deployment.
6. Configure a separate staging backend/Supabase project for preview environments, or disable unreviewed previews. Do not give arbitrary public PR deployments production secrets/redirect access. Set Vercel's environment scopes deliberately.

## 5. Manual verification before any public launch

Use synthetic resumes and test accounts. Keep this checklist as **pending** until it is completed against the actual deployed URLs:

- [ ] Actual repository/CI reviewed; real git history scanned; public source offer opens without login and matches deployed version.
- [ ] Backend starts on `$PORT`; health succeeds after a restart; final CORS allows only your frontend. An unknown-origin preflight is refused. No frontend network call goes to localhost.
- [ ] Google sign-in completes PKCE on the deployed domain; sign-out clears visible data; expired/forged tokens get 401; unauthenticated analysis/history cannot run.
- [ ] All four migrations, grants/RLS and purge cron are present. Account A cannot access/delete B's records through API **or direct Supabase Data API**.
- [ ] Fresh Free account: two usable full analyses count, the third is blocked. Retry/cancel/failure/delete/history reload do not grant extra credits. Attempt throttling recovers after its window.
- [ ] Groq configured model returns real structured interpretations; Truth Check attaches real evidence and rejects synthetic fabricated quotations. Provider 429/timeouts retain deterministic results and do not consume a full-analysis credit.
- [ ] One-/two-page, tables/two-column, future graduation, no GitHub/LinkedIn, encrypted/scanned/broken and over-limit PDFs behave as documented. Annotations align on original/rotated/cropped PDFs. Resource-limit errors recover without a stuck worker.
- [ ] Scores stay unchanged when tone changes; missing evidence is not described as a candidate lacking a skill. No made-up numerical achievements are shown.
- [ ] Recent Analyses opens privacy-safe scores/categories, deletion clears summary/retry copy and keeps usage; monitoring/cron/backups follow your retention settings.
- [ ] Mobile Chrome/Safari plus desktop Chrome/Firefox tested. Loading, offline, AI/database error, long/empty JD and quota states recover without lost uploads or stale account data.
- [ ] Public production has no payment collection. If evaluating Razorpay, use a separate authenticated **staging** environment and the existing test-mode guide; complete its actual sandbox transaction/webhook checklist there.
- [ ] Decide on an always-on host and resource/load budget for a real launch; test cold starts, multiple devices, process restarts and concurrent final-credit requests. Configure alerts without body logging and review privacy/provider policies.

## Rollback

Keep a tested prior source release and database backup. Do not blindly drop history/usage/billing tables or reverse quota metadata. Migrations 001–004 are additive/compatible with earlier server-side interfaces; review the deployment/database pair before rollback. Preserve purge jobs, auth enforcement and secrets. A revert to code that caches raw text would weaken privacy, so do not do that as a casual UI rollback.

## Official references (reviewed 1 November 2026)

- [Render FastAPI](https://render.com/docs/deploy-fastapi), [Free limitations](https://render.com/docs/free), [Python version](https://render.com/docs/python-version), [Blueprint fields](https://render.com/docs/blueprint-spec).
- [Vercel monorepo root/shared files](https://vercel.com/docs/monorepos/monorepo-faq), [Node versions](https://vercel.com/docs/functions/runtimes/node-js/node-js-versions).
- [Supabase redirects](https://supabase.com/docs/guides/auth/redirect-urls), [Google Auth](https://supabase.com/docs/guides/auth/social-login/auth-google), [RLS](https://supabase.com/docs/guides/database/postgres/row-level-security), [Cron](https://supabase.com/docs/guides/cron).
