# ResuTruth launch review — 1 November 2026

**Verdict: release candidate 0.14.0. Local QA and preparation are complete; a real public launch is not verified.** No new showcase feature was added. Work focused on reproduced defects, resource/security guards, tests, deployment and public-repository documentation. Do not advertise this as production-ready or as independently validated AI accuracy.

## Evidence and final checks

| Check | Final result |
| --- | --- |
| Backend complete pytest suite | **307 passed**, zero skipped/xfail; one TestClient dependency deprecation warning |
| Frontend lint / TypeScript | Passed |
| Frontend unit tests | **13 passed** |
| PostgreSQL/PGlite migrations, RLS, quota, billing and history | **34 passed** |
| Chromium browser suite against built app | **33 passed** |
| Clean `npm ci`, fresh Next production build | Passed |
| Vercel-mode production build with synthetic HTTPS config | Passed; not a deployment/reachability test |
| Hosted-config import/startup/schema-gate/health/auth-denial test | Passed with external services mocked |
| Runtime npm audit | No known advisories reported at audit time |
| Locked Python runtime audit (Linux) | No known advisories reported at audit time |
| Full npm audit including development | **16 moderate affected package entries remain**, from the development lint-tool minimatch advisory chain; no high/critical findings remain |
| Source credential-pattern scan and environment-file exclusion | Passed for present source; actual git history unavailable |

Environment: Python 3.12.14, Node 24.22.1, Next.js 16.4.1, Chromium 153. Standard Playwright Chromium download returned truncated archives in this environment; a compatible isolated Chromium binary was used instead. No tests were skipped to hide that provisioning failure. CI is configured to install the standard Playwright browser, but GitHub-hosted CI itself has not been run here.

All 23 requested resume types are covered by the [QA matrix](qa-matrix.md). Fixtures are synthetic; image-only/encrypted/broken documents intentionally return supported errors. Table/two-column passing means safe extraction and tested invariants, not flawless layout understanding. Eight regression probes against unchanged 0.13.0 source reproduced eight incorrect outcomes; the patched code corrected/rejected all eight. This is a small adversarial regression set, not an accuracy percentage or live-model evaluation.

### Test-run transparency

The initial adversarial run exposed an accepted false JD-only technology claim; it was fixed by checking prose fields independently rather than letting unrelated cautious wording legitimize a factual assertion. During later test editing, a fixture-copy mistake temporarily overwrote the matrix and produced two `BASE` NameErrors with a reduced collection count. The complete matrix was restored and rerun; no matrix tests were dropped or marked skip/xfail. A build-helper typing issue was corrected with an explicit JavaScript environment parameter type. Final counts above include all restored and newly added cases.

## Findings register

| Severity | Issue / risk | Resolution and verification |
| --- | --- | --- |
| **BLOCKER** | Installed Next 16.3.8 was within current critical advisory ranges | Pinned Next and matching ESLint config to **16.4.1**, refreshed lock with compatible fixes, clean install/build/browser checks and runtime audit. [Maintainer advisory](https://github.com/vercel/next.js/security/advisories/GHSA-2464-fhr4-w9xw). |
| **HIGH** | A real resume quote could accompany invented technology/employer claims in explanation | Added conservative known/explicit-novel technology and employment-entity guards, JD-vs-resume distinction, per-field checks and regression tests. Unknown semantic paraphrases remain a limitation. |
| **HIGH** | Worded quantities or additional lying/student/future-date accusations could evade narrow wording checks | Added targeted word-quantity/prohibited-claim/context checks and tests. Suggestions use placeholders. This is not a universal factuality classifier. |
| **HIGH** | JD action/negation in an unrelated line of one PDF block changed another skill's evidence status | Source-line matching, line-local action/uncertainty checks and accurate line quotes; old/new regression probes and full JD suite pass. Wrapped-line evidence may conservatively downgrade. |
| **HIGH** | Native parsing/rules could occupy the API process without a hard execution boundary | Hosted Linux uses one ephemeral child, 256 MiB address-space and ten-second CPU limits, fifteen-second parent wall deadline, bounded input/output, kill/wait/pipe cleanup and no direct provider-secret inheritance. Existing parser/rules are reused unchanged. Not an OS privilege sandbox. |
| **HIGH** | Tiny PDFs can declare huge/narrow page geometry or induce enormous browser raster allocation | Page-geometry rejection, bounded canvas DPR/pixels/dimensions and PDF.js image/canvas budgets. Malicious geometry, pixel-budget and original/rotated/cropped rendering tests pass. |
| **HIGH** | Cloud frontend could silently use localhost or bundle a misconfigured privileged public key | Cloud build gate requires explicit HTTPS API/Auth and source URL; rejects private public variable names and privileged Supabase keys. Node tests and Vercel-mode build pass. |
| **HIGH** | Hosted auth/CORS misconfiguration or missing quota migration could silently weaken the release | Hosted settings require Supabase/auth/exact HTTPS origins and a service-only schema-version-4 startup RPC. Missing schema fails boot. Unknown-origin CORS, missing/forged auth and real PostgreSQL grant tests pass. |
| **HIGH** | Frontend-only Google sign-in restriction did not enforce provider/confirmation on the backend | Backend now requires trusted Google app metadata and confirmed email. Anonymous, unverified and email-only identities are rejected by the Google-only MVP. Actual hosted Google response/configuration still needs verification. |
| **HIGH** | Unlimited released/failing same-key analyses could consume parser/provider resources without monthly credits | Per-user PostgreSQL attempt window, ten starts per ten minutes, shared across instances and including same-key retries. Busy/replay requests do not create extra work. Separate from successful-credit counting. |
| **HIGH** | Slow multipart bodies retained resources indefinitely; size bounds alone were insufficient | Thirty-second configurable upload-body deadline plus byte/spool cleanup, tested slow-body and false Content-Length cases. Edge/global abuse controls remain operational work. |
| **HIGH** | `.gitignore` missed `.env.production`/other environment variants | Broad environment ignore with example exceptions, tested using Git. No real environment file/credential pattern in shipped source. Past commits still need the owner's history scan. |
| **HIGH** | Startup model-validation errors could include supplied configuration values | Pydantic `hide_input_in_errors=True`; invalid hosted-config test proves synthetic private values are absent from error strings. Existing safe application/access/native logging remains. |
| **MEDIUM** | UTC month-crossing reservation could charge the wrong period or bypass a new-period allowance | Completion releases a crossing-month slot for explicit re-reservation. PostgreSQL boundary test passes; no credit is charged by the expired-period attempt. |
| **MEDIUM** | Legacy base finisher's nullable lease comparison was ambiguous | `IS DISTINCT FROM` fencing; direct null-lease PostgreSQL completion is rejected. |
| **MEDIUM** | Existing slash-separated skill aliases could be falsely called missing | Known alias contradiction checks across normalized source text; Pandas/NumPy regression tests pass. |
| **MEDIUM** | Development dependency advisory chain remains | Compatible npm fixes removed the high Zod finding. Sixteen moderate development package entries remain around minimatch; forcing the suggested major tooling downgrade was not low-risk. They are not in the production dependency audit. Revisit compatible upstream fixes; run lint only on reviewed/trusted inputs. |
| **LOW** | OAuth error in URL fragment was not explicitly handled | Generic safe error handling accepts query or fragment errors without echoing provider text. |
| **LOW** | Copied PDF.js static assets lacked the package-root license copy | Asset preparation now copies the license along with existing font/CMap/WASM notices. Clean install/build passes. |
| **HIGH for public distribution** | No clear application/dependency license/source offer | AGPLv3 LICENSE, third-party notices, source-offer footer and required cloud source URL. Owner must verify the actual public corresponding-source link and review distribution policy before launch. No Artifex commercial license is claimed. |
| **BLOCKER for public launch — pending manual** | Actual hosted configuration, credentials, policy/data state and integrations have not been verified | Follow [deployment.md](deployment.md). No tool access to the owner's configured Vercel/Render/Supabase/Groq/Razorpay environment was used. Local mocks cannot close this gate. |

No known local release-blocking/high-priority defect found in this scoped review is intentionally left without a mitigation. That statement is not a proof that all vulnerabilities have been discovered.

## 1. Final architecture summary

Next.js browser UI → authenticated/bounded FastAPI upload → durable PostgreSQL reservation → original parser/rules in a hosted resource-limited child → minimized optional Groq/Gemini call → evidence/contradiction verification → local scoring and canonical results → wording-only tone transformation → original PDF.js annotations. Supabase owns Auth/durable metadata; Razorpay TEST events use an idempotent signed inbox. No Docker/queue/database architecture rewrite was introduced.

## 2. Completed features

Original PDF upload/extraction, deterministic checks, optional AI provider abstraction, Truth Check, Truth Score, JD Match, recruiter simulation, linked PDF annotations, three tones, Google accounts, server quotas/retries, minimal history/deletion, privacy disclosure/redaction, centralized two-plan pricing and TEST-only billing. This pass added hardening/QA/deployment/repository support, not new showcase functionality.

## 3. Remaining limitations

- Parsing/sections/dates/skills, JD semantics and entity checks are heuristic. No OCR or independent real-world claim verification. Subjective grades are not hiring predictions; no representative labelled/live-LLM benchmark was run.
- Resource caps are not a complete OS sandbox or full internet-scale denial-of-service defense. Native zero-days, multi-account abuse, strict CSP/session-hardening review and global/IP/edge/load controls need continuing work. Windows local mode differs from hosted Linux limits.
- No real hosted OAuth/Supabase/Groq/payment transaction or actual free-host cold-start/load test was executed. Health alone cannot establish those properties.
- History cannot reconstruct the original PDF/full quoted report. Redaction may miss identifiers, and retained context/provider logs/backups can identify candidates.
- Real-money payments remain disabled. Commercial readiness, operator policy/terms/source availability and long-running monitoring are manual decisions.
- Development lint advisories and a TestClient deprecation warning remain reported. GitHub CI configuration is prepared, not verified in the user's repository. Firefox/Safari and additional assistive-technology testing are still manual.

## 4. Security notes

Bearer identity is checked against Supabase, trusted Google provider/confirmation is enforced, browser user/plan headers are ignored, and RLS/service-only RPCs constrain data access. Quota/history/payment operations remain locked/idempotent. Upload bounds now include time, geometry and native/browser resource caps. React renders feedback as text; no custom unsafe HTML/eval was found. Secrets stay backend-only and startup/public-build errors avoid values. The source scan covers present files, not unavailable Git history or host logs. Runtime audit results are time-sensitive.

## 5. Privacy notes

No permanent raw PDF storage. Temporary spools/native resources are cleaned; AI sees minimized text with best-effort identifier redaction. Active browser results and short-lived minimized retries can retain identifying context. Long-term history uses safe numeric/enumerated summaries, not original prose. Deleting history clears its retry copy but leaves usage/anti-abuse/billing metadata, with backup/provider retention separate. Configure and monitor purge Cron; do not promise guaranteed anonymization, zero third-party retention or secure memory erasure.

## 6. Deployment status

Prepared `render.yaml`, native Python start script, cloud environment validation, examples, security headers, CI, license/source offer and detailed dashboard runbook. **No public deployment, live link, hosted migration or real provider transaction is claimed.** Render Free is configured as a portfolio preview; decide on an appropriate always-on plan/resources for a public service. Production billing is blocked.

## 7. Manual production verification checklist

The authoritative exact dashboard steps and checkboxes are [deployment.md](deployment.md): publish reviewed source and scan history; back up/apply only missing migrations 001–004; configure/verify RLS and purge Cron; set backend-only secrets and exact CORS; deploy backend with `$PORT`; deploy Vercel with sibling shared source and correct public origins/source offer; configure exact Google/Supabase callbacks; verify two-user isolation, successful/failed/retried/cancelled/quota cases, real Groq evidence output, mobile/browser rendering and monitoring. Sandbox billing verification belongs in separate staging. Keep every hosted item pending until observed on the actual domains/accounts.

## 8. Future improvements

Representative consented accuracy evaluation, better layout/unknown-entity evidence, stronger OS isolation and measured edge abuse/load controls, monitoring and privacy/provider review, compatible lint-tool updates, browser/accessibility coverage and hosted integration evidence. OCR, richer history and real payments require separate approval/scope; none is silently started here.

## Repository and configuration changes

- Backend resource worker/runtime, parser/upload/config/auth/AI/JD guards, startup schema check and targeted tests; original deterministic rule and score formula modules are retained.
- Migration `004_release_guards.sql`; PostgreSQL boundary/attempt/lease/release-check tests.
- Next.js/ESLint patch and compatible lock updates; cloud checks, headers, canvas/image budgets, source-offer and OAuth error handling; unit/browser tests.
- Render/CI configuration, expanded `.gitignore`, examples, README, architecture/QA/deployment reports, LICENSE, CONTRIBUTING, SECURITY, third-party notices and a source scanner.
- No actual `.env`, user resume, private screenshot, dependency directory, virtual environment, generated build or secret is included in the release archive.
