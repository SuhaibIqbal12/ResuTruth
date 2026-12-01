# Prompts 6, 7 and 8 — implementation and verification

## Completed scope

**Prompt 6:** responsive results dashboard with original PDF on the left and a finding panel on the right; mobile stacks the columns. Header includes ResuTruth branding, role, score and analysis status. Seven score cards expose calculation details, confidence/verification badges, grouped findings, requested filters, skeleton loading, cancellation and graceful network/older-backend errors. The temporary debug text preview was removed.

**Prompt 7:** PDF.js renders the original browser File with local worker/font/WASM assets, page navigation and zoom. Source-coordinate overlays use red/orange/green/blue markers and handwritten-style callouts. At most three priority nonduplicate blocks are annotated per page (fewer on short viewports); every finding stays in the panel. Selecting a lower-priority finding makes its mark visible. Annotation/panel selection works in both directions. Missing items never get made-up source coordinates. Annotations toggle and current-view printing are included. Tone changes pure presentation strings; canonical facts, quotes, confidence, severity, verification, suggestions and score data remain intact. No AI call is made when changing tone.

**Prompt 8:** optional local JD extraction normalizes a documented technical vocabulary and aliases, required/preferred grouping, title, experience expectations, responsibility lines and keywords. Matched terms receive four evidence statuses. Five JD metrics use formulas rather than AI percentages. JD feedback is blue and uses conditional truthful suggestions. Interview practice questions come from detected mismatches and resume evidence. No new provider request is made for JD metrics or interview templates.

The product name remains ResuTruth, following the established project branding. No later stage, account/payment system, public sharing service or OCR was added.

## Architecture and changed files

| Files | Purpose |
|---|---|
| `backend/app/report_models.py` | Public score/JD models and verified rubric evidence |
| `backend/app/scoring.py` | Score formulas, available-weight coverage and missing-score handling |
| `backend/app/jd.py` | Local JD extraction, match statuses, coverage, evidence findings and interview templates |
| `backend/app/ai/schemas.py` | Optional ordinal rubric response schema; canonical findings remain intact |
| `backend/app/ai/rubric_verifier.py` | Existing Truth Check gates applied to every scoring sample |
| `backend/app/ai/providers.py`, `ai/groq.py`, `ai/service.py` | Concise rubric instructions in the same request, schema support and post-verification orchestration |
| `backend/app/models.py`, `responses.py`, `main.py` | Additive results fields, probable section metadata, score/JD pipeline integration and stable unique public finding IDs |
| `backend/requirements.lock.txt` | Exact tested runtime versions |
| `backend/tests/test_dashboard.py` | Scoring/JD/rubric/unique-anchor regression and adversarial tests |
| `backend/tests/make_dashboard_fixture.py` | Synthetic browser fixtures generated through the real pipeline with explicit mock AI |
| `frontend/src/components/results-dashboard.tsx` | Scores, grouped/filterable findings, JD panels, tone and linked selection |
| `frontend/src/components/pdf-viewer.tsx` | Original PDF, coordinates, pagination, zoom and interactive overlays |
| `frontend/src/lib/results.ts` | Pure tone/filter/priority/rotation/callout functions |
| `frontend/src/components/upload-form.tsx` | Results integration, loading skeleton and preserved file on failure |
| `frontend/src/lib/analysis.ts`, `api.ts`, `env.ts` | New typed response fields, version mismatch/network error handling and port 8001 default |
| `frontend/src/app/layout.tsx`, `page.tsx`, `globals.css` | Smooth-scroll metadata, current capabilities and responsive dashboard design |
| `frontend/scripts/pdf-assets.mjs`, package/lock files, ESLint config | Local worker assets, PDF.js/Playwright/test dependencies and scripts |
| `frontend/tests`, `playwright.config.ts` | Unit/browser tests, synthetic normal/rotated/cropped PDFs, isolated AI-disabled backend |
| Frontend `.env.example`, root README, `.gitignore`, this report and `scoring-and-jd.md` | Configuration, update/run/test instructions, formulas and limitations |

The previous extraction-result component was removed. The existing parser, deterministic rule/section files, evidence matcher and Truth Check verifier were checked against the prior delivered archive and are preserved byte-for-byte. Rubric evaluations reuse Truth Check rather than bypassing or replacing it.

## Validation results

- **143 backend tests passed.** Existing parser/upload/AI/Truth Check regression tests remain. New tests cover exact JD formula results, aliases/negations, required/preferred classification, unknown/no JD, overlapping and ongoing work dates, future graduation, bounds, unavailable dimensions, accepted/rejected/duplicate rubric evidence, invented metrics/quotes, tone independence and unique multi-page click targets.
- **7 frontend unit tests passed.** Pure tone invariance, all quarter-turn rotations, priority selection, duplicate-box handling, document-level/no-anchor handling, filters and callout spacing.
- **7 browser tests passed** against a production frontend and an isolated FastAPI test server. Tests cover desktop rendering, filters, original PDF, tone/score/quote invariance with one analysis request, annotation toggles, page focus, zoom, mobile stack/no body overflow, network error/file preservation/retry, real local PDF upload with JD and AI disabled, rotated/cropped PDF alignment and helpful handling of an older backend response.
- **Frontend lint, TypeScript typecheck and production build passed.**
- **Backend import/startup, `/health` and real analysis upload passed** as part of API/browser verification.
- Desktop/mobile screenshots were inspected internally. No screenshot containing personal/payment information was saved as a deliverable; browser fixtures contain a clearly labeled synthetic resume.
- No paid/live AI requests were made. Automated backend providers are mocked or disabled. Browser tests start a separate backend with `AI_PROVIDER=none`, refuse unknown running servers, and whitelist the local API for the real-upload case. A custom frontend API URL will safely fail this test instead of sending a live request; build with `NEXT_PUBLIC_API_URL=http://127.0.0.1:8001` for E2E.
- One upstream Starlette/TestClient httpx deprecation warning remains. There are no test failures.

The browser environment used a compatible Chromium binary after the standard download failed in this container. Users can install the normal Playwright browser using the README command. Windows launcher commands are documented; Windows execution itself was not available for testing here.

## Score and accuracy limits

See `scoring-and-jd.md` for every formula, weight, threshold, rubric anchor and evidence status. Score cards also expose their formula in the interface.

A model supplies constrained ordinal judgments, not arbitrary percentages. Every usable rubric quote is checked before local normalization. Confidence is not a resume quality score. Missing dimensions are unavailable, never secretly scored zero. Partial overall scores disclose their assessed weight. Credibility describes internal consistency, not truthfulness or verification of credentials.

JD extraction uses a finite vocabulary and heuristic heading/negation/action patterns. It can miss unfamiliar skills, nuanced requirements and semantic relationships. Experience alignment relies on recognized work-date ranges; missing ranges do not prove lack of experience. Education and future expected graduation are excluded from negative work-date inference. Evidence means text supports a claimed example, not independently verified proficiency.

AI rubric output can be absent, rejected, rate-limited or truncated by provider budgets; deterministic results remain usable. No new live Groq integration run was possible because the user's key remains in their local .env. The existing optional live command is documented, requires --live and consumes quota only when explicitly run.

PDF boxes represent whole extracted blocks. Rotated/cropped pages were tested, but exotic PDF layouts may still misalign; findings remain available if rendering fails. Original PDFs are not permanently stored by the backend. Print view includes the current PDF page and analysis, not a public share link or an exported annotated PDF.

## Run

Use the root README's Windows commands. Backend uses **127.0.0.1:8001** and frontend **localhost:3001** to avoid the previous port-8000 collision. `npm ci` is required after this update for PDF.js and local worker assets. Node **22.13+** is required. Existing `.env`/`.env.local` secrets are excluded from the archive and preserved on update. The frontend command can explicitly set the API address for the current process without changing the saved file.

Reference: https://mozilla.github.io/pdf.js/examples/ and https://mozilla.github.io/pdf.js/api/draft/module-pdfjsLib-PDFPageProxy.html .
