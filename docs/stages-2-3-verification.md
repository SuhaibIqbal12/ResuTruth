# Stages 2 and 3 — implementation and verification

Completed 2026-10-05. Stage 1 source was inspected and extended.

## Changed files

| Area | Files |
| --- | --- |
| PDF/upload API | `backend/app/main.py`, `uploads.py`, `pdf_parser.py`, `models.py`, `errors.py`, `config.py` |
| Analysis | `backend/app/analysis/__init__.py`, `sections.py`, `rules.py` |
| Tests | `backend/tests/conftest.py`, `test_pdf_parser.py`, `test_analysis.py`, `test_upload_api.py`, `backend/pytest.ini` |
| Dependencies/settings | `backend/requirements.txt`, `requirements-dev.txt`, `requirements.lock.txt`, `.env.example`, `frontend/package.json`, `frontend/package-lock.json` |
| Upload UI | `frontend/src/app/analyze/page.tsx`, `frontend/src/components/upload-form.tsx`, `extraction-result.tsx`, `frontend/src/lib/analysis.ts`, `frontend/src/app/globals.css` |
| Current product copy | `frontend/src/app/page.tsx`, `layout.tsx` |
| Documentation | `README.md`, `docs/deterministic-rules.md`, this report, `.gitignore` |

## Implemented

- Single-PDF click/drop upload; file name/size/change/remove; frontend and backend validation of the 10 MiB limit.
- Typed target role, experience, optional JD and roast-mode choices.
- Raw multipart size bound, including requests without Content-Length; temporary spools closed after use.
- PyMuPDF page/full-text/block extraction with original source coordinates and hyperlink annotations.
- Structured errors for wrong type, oversize, corruption, password protection, zero pages, no extractable text and unexpected parser errors.
- Heading-driven probable sections and confidence, contact/link pattern extraction, canonical deterministic findings.
- Measured length/density, long bullets/blocks, empty detected sections, header-group entry estimates, delimiter-based skill estimates, quantities, repeated starting verbs, explicit reversed date ranges and repeated wording.
- No automatic future-date penalty, fabricated metrics, arbitrary scores or semantic-impact claims.
- Temporary extraction/result UI with counts, sections, findings, source quotes and a first-2,000-character debug preview.
- No AI provider, OCR, authentication, payment or JD-match implementation.

## How it works

`/analyze` sends a multipart PDF and options to `POST /api/resumes/analyze`. The server bounds and validates the upload, closes temporary form files, extracts from the PDF bytes, and applies independent deterministic rules. The response contains the original extraction model, summary metrics, probable sections, contacts/dates and findings. Roast/role/JD choices are retained but do not change findings. The app does not permanently save uploaded PDFs or send them to AI.

## Verification

- **46 backend tests passed** via `python -m pytest -q`.
- Frontend ESLint passed without errors or warnings.
- Frontend TypeScript check passed.
- `npm run build` passed using Next.js webpack, including home, analysis, sign-in and 404 routes; TypeScript validation remained enabled.
- A real Uvicorn instance accepted multipart requests sent by the compiled **actual frontend API utility**. It returned extraction and deterministic results, retained options, did not flag future expected graduation, and returned a typed `NOT_A_PDF` error for malformed input.
- Frontend file validation was exercised for valid, non-PDF and oversized files in that integration check.
- Backend tests cover CORS on frontend port 3001, cache-control, file cleanup on success/failure, streaming/declared request size, duplicate fields, multiple files and malformed forms.
- One test dependency deprecation warning was emitted by Starlette's currently supported httpx TestClient compatibility path; tests passed.

Turbopack encountered a worker-port restriction in this runtime. The build script now uses Next.js's supported webpack option. Automated browser screenshots/click tests could not run: Chromium was absent and its download returned invalid archives. Responsive CSS and form interactions need final browser review locally; no browser verification is claimed.

## How to test locally

Follow README's Windows update and two-terminal startup instructions. Upload a text-based resume. Confirm successful counts and source text; try removal/change, wrong type, >10 MB, password-protected and scanned PDFs. Include `Expected Graduation: May 2027` to verify it produces no future-date warning. Run the included backend tests and frontend commands.

## Known limitations

Heading detection and PDF reading order are heuristic; entry/skill counts are estimates. Supported quantity/date patterns are deliberately bounded. Contact URLs are candidates, not verified ownership, and links are not fetched. Similarity is textual, not semantic. Source rectangles cover whole blocks. The original-PDF annotation viewer and final results UI have not been built; the debug preview must be removed when that UI is introduced. The local-development endpoint does not yet enforce auth, public rate limits or quotas.

## Next logical step

Follow the next user-supplied prompt. These stages establish extracted evidence and canonical deterministic findings for the later verified-analysis pipeline. No next stage was started automatically.
