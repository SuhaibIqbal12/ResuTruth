# QA matrix and reproduction

Release candidate 0.14.0. All resumes are generated synthetic fixtures, not customer files. A passing extraction case establishes the listed invariants, not perfect section parsing, hiring quality or human-evaluated AI accuracy.

## Resume cases

| Requested case | Exercised invariant | Result |
| --- | --- | --- |
| Student | Projects/education supported; no student-only penalty | Pass |
| Fresher | Appropriate experience context; no invented employment | Pass |
| Experienced engineer | Work sections/dates and valid bounded scores | Pass |
| Backend engineer | Python/FastAPI/PostgreSQL/Docker text retained | Pass |
| Frontend engineer | React/TypeScript/accessibility evidence retained | Pass |
| AI/ML candidate | PyTorch evaluation/project context retained | Pass |
| Data analyst | SQL/Power BI analysis context retained | Pass |
| One page | Correct page count and score bounds | Pass |
| Two pages | Correct page count; hosted worker matches local parser/rules | Pass |
| No GitHub | LinkedIn remains detected; missing optional GitHub is not invented as present | Pass |
| No LinkedIn | GitHub remains detected; optional absence does not become a critical accusation | Pass |
| Future graduation | Expected 2028 retained; “incorrect because future” feedback rejected | Pass |
| Multiple date formats | Safe extraction/detection without inventing impossible chronology | Pass |
| Many numbers | Unit-bearing quantities counted; no automatic inference that numbers prove impact | Pass |
| No numbers | Zero quantified bullets; no fabricated quantities | Pass |
| Tables | Selectable text retained; hosted/local result equality | Pass, reading order remains heuristic |
| Two columns | Content retained; hosted/local result equality | Pass, section reconstruction remains heuristic |
| Minimal | Valid partial results; absent dimensions stay unscored | Pass |
| Long | Five-page fixture handled; complexity caps reject over-limit input | Pass |
| Selectable text | Extraction and original PDF rendering | Pass |
| Scanned/image only | Clear no-extractable-text/OCR-not-supported error | Pass, intentionally rejected |
| Encrypted | Password-protected error, no AI/credit | Pass, intentionally rejected |
| Broken | Safe corrupted-PDF error | Pass, intentionally rejected |

The matrix is in `backend/tests/test_qa_matrix.py`. Existing parser/analysis/AI tests add malformed multipart, empty/zero-page PDF, hidden links, repeat verbs, exact/fuzzy evidence, numeric rewrites and multiple chronology examples. Visual PDF tests cover original/rotated/cropped pages; no image regeneration is used.

## Accuracy and hostile input

`test_release_accuracy.py` adds real-quote/false-explanation attacks: invented known/unknown technology, JD-only technology claimed as experience, invented employer, worded numeric result, lying accusation and inappropriate student/future-graduation criticism. Existing suites cover actual GitHub/metrics/skills contradicted by AI, invented quotes/percentages, prohibited fake-certification/project claims and evidence-coordinate attachment.

Eight representative probes were run against the unchanged prior 0.13.0 verifier/JD source: all eight produced incorrect outcomes. The patched implementation rejected/corrected all eight. This is a reproduced regression set, **not** a general accuracy percentage or live-model benchmark.

Known injected resume and JD instructions cannot enter system instructions, add arbitrary score fields, or act as accepted evidence. The structured-output boundary, deterministic scores and existing evidence matching remain mandatory. Other semantic attacks can still evade heuristics; a quote matching is not proof that every judgment is correct.

## Security, quotas and UX

- Backend-validated identity, forged user/plan headers, unauthenticated calls, RLS reads/writes, cross-user get/list/cursor/delete and service-only functions.
- Duplicate reservation/completion, concurrent final credits, stale leases, retries, deletion tombstones, new calendar period, crossing-month completion and repeated failed same-key attempt throttling.
- Claimed Content-Length bypass, oversized/chunked body, invalid MIME despite PDF header, malformed/unfinished multipart, cancelled spool cleanup and extraction complexity limits.
- Slow-body deadline, startup error-value redaction, native/page geometry and browser pixel/image budgets.
- Native child timeout kills/waits/closes resources and releases admission capacity; provider/service keys are not directly inherited. Valid layouts are equal to the existing local parser/rules path.
- Loading/skeleton/cancel, network/API/database/AI errors, empty/max/over-limit JD, quota reached, Google PKCE simulation, sign-out clearing visible history, mobile stack and original PDF interaction.
- React string escaping against an HTML-event-handler finding and Next.js security headers; exact production CORS and build-time secret/localhost checks.
- Existing Razorpay TEST signature/ownership/paid-invoice/webhook/lifecycle/idempotency tests remain. No real transaction was executed.

## Commands

Backend: `backend/.venv/bin/python -m pytest -q backend/tests` from root (Windows: use `.venv\Scripts\python.exe` from backend with `-m pytest -q`).

Frontend from `frontend/`: `npm ci`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run test:db`. Before building for browser tests, use synthetic public config:

```powershell
$env:NEXT_PUBLIC_API_URL="http://127.0.0.1:8001"
$env:NEXT_PUBLIC_SUPABASE_URL="https://resutruth-test.supabase.co"
$env:NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY="sb_publishable_synthetic_test"
$env:NEXT_TELEMETRY_DISABLED="1"
npm run build
npx playwright install --with-deps chromium
npm run test:e2e
```

These values are deliberately synthetic. Do not confuse this local production build with a deployed or live-authenticated service. Browser tests start their own API on 8001 and Next server on 3001, so stop existing dev servers first. Constrained local runners can set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` to an installed compatible Chromium. The audit used Chromium 153 after the standard browser download returned truncated archives; this internal workaround is not an app dependency.

Cloud validation is separately exercised by Node tests and a Vercel-mode production build with synthetic HTTPS origins/public key/source URL. It tests configuration/build behavior, not DNS reachability or real hosted credentials. Run the deployment checklist for actual production verification.
