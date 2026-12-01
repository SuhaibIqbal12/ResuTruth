# Privacy and history verification — 1 November 2026

Release 0.13.0 builds on the existing authenticated app. Deterministic rules, section parsing, evidence/rubric verifiers, scoring, token validation and shared pricing were compared byte-for-byte with release 0.12.0 and are unchanged. Privacy minimization surrounds the provider/retry boundaries; it does not replace local evidence analysis.

| Check | Result |
| --- | --- |
| Backend pytest | 244 passed |
| FastAPI startup/import, `/health`, authentication failure-closed | Passed |
| Frontend ESLint / TypeScript | Passed |
| Frontend unit tests | 9 passed |
| PostgreSQL migration/quota/billing/history tests in PGlite | 31 passed |
| Production Next.js build | Passed |
| Chromium browser suite | 29 passed |
| Desktop/mobile history visual inspection | Passed; no mobile body overflow |
| Actual environment files / obvious real secret-pattern scan | No environment secrets included; no matching credential patterns found in source |

The dependency suite emits a Starlette HTTPX TestClient deprecation warning; startup and tests pass. Automated tests never call live AI or payment APIs. External identity/provider responses are mocked; database tests execute the real PostgreSQL functions, grants and RLS rules. Browser tests use the built frontend and actual local deterministic backend for PDF validation/rendering, while account/history/billing responses are intercepted. These checks are not a live hosted Supabase/OAuth verification or a penetration-test certification.

## Covered cases

- Outgoing AI payloads: emails, international phone numbers (including punctuation), names repeated outside headers, recognizable addresses, social links, headingless resumes, JD contact values and date-context minimization. Local project/education/date/metric evidence remains available.
- Original document/deterministic results remain intact while the temporary retry copy removes source text/contact arrays/JD and redacts narrative. Opaque UUIDs are preserved, even if their digits resemble phone numbers. Scores are unchanged.
- Known injection examples remain untrusted data, cannot act as evidence, and cannot inject arbitrary score fields. Normal grounded findings still pass the original Truth Check. No live-model resistance claim is made.
- Temporary multipart spools close on successful parsing, invalid options, malformed/unfinished parts, too many files and cancellation, including files over the spool threshold. PDF page/text/block limits, corrupted files and native diagnostic buffer cleanup are checked.
- Private exception text, email/phone/body examples and query strings do not reach application/access logs or error responses. Cleanup RPCs accept empty successful responses; the maintenance worker logs only a static failure message.
- History insertion and quota completion commit atomically; invalid history rolls back the transaction. Deterministic-only usable results save without a credit; invalid PDFs/cancellation/backend failures do not save.
- User isolation covers scoped RPC/API parameters, get/list/cursor/delete operations, RLS reads, denied browser writes and denied service-function execution. User A cannot access or delete User B's history.
- Deletion clears the summary/retry copy, retains usage and duplicate protection, survives duplicate deletion, and cannot be undone by stale completion or a later valid retry. Auth-account deletion cascades only that user's records.
- No invented Free/Plus history restriction; keyset pagination across multiple records. Browser sign-out clears visible history; loading/errors/empty/deleted states and deletion confirmation are exercised.
- Prior account quotas, Razorpay test verification/lifecycle, PDF upload/chooser/drop/change/remove, original/rotated/cropped PDF rendering, annotations, scoring, JD Match, Recruiter View and tone invariance remain covered.

## Files changed

Backend: `app/privacy.py`, `app/retention.py`, `app/history/`, provider-input/system-prompt/service boundary, temporary upload cleanup, PDF extraction limits/diagnostics, application startup/middleware/CORS, usage completion/cache minimization, isolated test fixtures and `tests/test_privacy_history.py`.

Database: `supabase/migrations/003_privacy_and_history.sql` adds minimal account history and deletion tombstones, atomic completion, scoped history functions and RLS. It purges old raw-text retry copies without resetting usage.

Frontend: history models/component; `/dashboard`, `/dashboard/[analysisId]`, `/privacy`; navigation/results history links; exact pre-analysis disclosure; PDF.js configuration; responsive history styles; FAQ/footer copy; history browser/PostgreSQL tests; release version.

Docs: README, auth/usage retention corrections, `privacy-and-history.md` and this report. The archive contains no `.env`, `.env.local`, dependencies, virtual environment, generated build output or internal screenshots.

## Required deployment step and limitations

Run migration **003 once** before starting the new backend against your existing database. Keep earlier migrations and current secrets; new databases apply migrations 001–003 in order. Configure the documented Supabase Cron purge job so temporary results are physically removed even while the app is stopped.

Redaction is heuristic, not guaranteed anonymization. Context needed for analysis can identify candidates; temporary feedback and AI-provider logs may retain such context. History intentionally preserves category summaries rather than original quoted findings or PDFs. Infrastructure/backups follow operator/provider settings. Native PDF parsing has extraction limits but is not a hard CPU/memory sandbox. Hosted auth/database configuration and live-provider behavior require verification in the user's deployment. See [privacy-and-history.md](privacy-and-history.md) for retention, deletion semantics and operational setup.
