# Startup and sign-in recovery — frontend 0.14.1

Verified locally on 2026-11-02. This is a source update, not a verified deployment to the user's Windows laptop.

## Reproduced problems and fixes

- Public `/api/config` and `/health` requests previously waited for Supabase session restoration. A stale/unreachable auth service could keep the analysis form blocked. Public discovery now skips the auth SDK; explicitly local uploads pass no access token and never await session restoration.
- Account/session/OAuth/callback operations could wait indefinitely. SDK waits now have ten-second deadlines; HTTP discovery/account requests have fifteen-second deadlines. Analysis gets a separate three-minute HTTP budget and retains user cancellation. SDK timeout stops waiting, but cannot cancel SDK internals; refresh generations prevent stale account responses from overwriting newer state.
- A late account refresh could overwrite a newer check. Only the latest refresh can commit state; unmount invalidates pending work. Sign-out no longer assumes a configured non-null client.
- The default development bundler differed from the verified production bundler and the user's shared pricing import failed. `npm run dev` explicitly uses Webpack, matching `npm run build`. A browser suite now runs this exact dev command with no Supabase settings.
- Local mode had no direct route from sign-in to unmetered analysis. It now offers one, clearly stating that accounts/history/quotas are disabled. Missing Google configuration produces concrete setup guidance. Blocked submission includes an adjacent explanation and a programmatic accessible description.
- Auth setup documentation mentioned only migration 001. It now specifies new databases apply 001–004 in order and existing databases apply only unapplied migrations.

No backend authentication bypass was introduced. Required-auth mode still blocks unverified accounts and server-side enforcement remains authoritative. Deterministic analysis, Truth Check, scoring, quota SQL, payment entitlement logic and canonical result fields were preserved. No private environment file is packaged or overwritten.

## Final checks

| Check | Result |
| --- | --- |
| Backend pytest | 307 passed |
| Backend import | Passed |
| FastAPI startup | Passed during both browser suites |
| Frontend lint | Passed with no lint warnings |
| Frontend typecheck | Passed |
| Frontend unit tests | 15 passed |
| Database/PGlite tests | 34 passed |
| Frontend production build | Passed, Next.js Webpack |
| Production-build browser suite | 39 passed |
| Default-development browser suite, no Supabase | 3 passed |

Browser coverage includes the native PDF chooser, drag/drop, validation, real upload to the isolated AI-disabled FastAPI backend, original PDF rendering, evidence-page selection, annotations, tone invariance, mobile layout, mocked AI result display, mocked Google PKCE start/callback, authenticated usage, sign-out, quota blocking, errors, cancellation, expired sessions, public-config deadlines and stale refresh ordering. Both browser suites are in CI; the development suite no longer relies solely on production-build behavior.

Early new-test runs exposed selector assumptions (Next's extra route announcer), a page-selection assumption (located evidence was on page 2), and an extra legitimate initial auth event. Those test assumptions were corrected and final reruns passed; no assertion was skipped or removed to conceal a product failure.

The backend emits an existing Starlette/httpx TestClient deprecation warning. Test runners emit environment/console-color warnings. These did not fail the checks. This patch does not claim to resolve the previously documented development-dependency audit findings.

## Reproduction

Backend: `.venv/Scripts/python.exe -m pytest -q` on Windows, or `.venv/bin/python -m pytest -q` on Linux, from `backend`.

Frontend: `npm run lint`, `npm run typecheck`, `npm test`, `npm run test:db`, `npm run build`.

For production-build browser tests, use the synthetic public Supabase URL `https://resutruth-test.supabase.co`, publishable key `sb_publishable_synthetic_test`, and local API URL `http://127.0.0.1:8001` when building; never real credentials. Install Playwright Chromium, then `npm run test:e2e`. Stop other servers using test ports first. `npm run test:e2e:dev` starts an explicitly configured, no-Supabase development frontend and isolated AI-disabled backend.

## Still requires real configuration

Actual Google consent/login, hosted Supabase auth/database/RLS and the user's live Groq request are not verified. No real account was accessed and no live paid AI/payment request was made. A Groq key cannot substitute for Supabase/Google OAuth setup. See `START-HERE.md` for local restart, public diagnostic checks, exact setup files and the optional explicitly authorized live Groq diagnostic command.
