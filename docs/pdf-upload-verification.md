# PDF upload follow-up verification

## Changes

- Visible, labeled native file input below the drag/drop area, instead of relying solely on a hidden input triggered by JavaScript.
- Selected filename retained in the native input as well as the file summary. Removing a file resets the input for reselecting the same PDF.
- Guidance to use the browser directly if an embedded app preview blocks file selection.
- Optional live Groq command now reports safe diagnostic codes, an actionable next step and whether a verified AI finding was produced. It can test a local PDF explicitly with `--pdf`.
- No deterministic rules, Truth Check decisions, provider API format or application response contracts changed.

## Tested

- 148 backend tests: PDF parsing/errors/size limits, extraction geometry, deterministic checks, Groq transport with mocked responses, AI validation/Truth Check, adversarial evidence and numeric safety, JD matching/scoring, manual diagnostic safety.
- 7 frontend unit tests: tone invariance, filters, annotation selection/coordinates and layout logic.
- 11 Chromium browser tests using a production frontend: native file chooser event, upload-area chooser event, change/remove/reselect, real File/DataTransfer drag/drop, invalid/empty/oversize selection errors, real multipart upload to an isolated FastAPI backend, real corrupted-PDF backend error, original PDF rendering, page/zoom/annotation interactions, mobile layout, API failure/retry, old API contract error and mocked AI finding presentation/tone invariance.
- Frontend lint/typecheck/production build, backend import, health route and actual server startup passed.

The browser's file chooser event and file selection were automated; the Windows operating-system picker itself was not manually operated. AI transport and guardrails used mock responses. The real upload browser test used AI_PROVIDER=none, so no automated test consumed Groq quota.

## Not verified here

The user's local PDF, Windows installation, browser preview restrictions, network configuration and live Groq key were unavailable in this environment. The original picker failure could not be reproduced here; the visible native control supplies a direct alternative. No claim is made that this establishes the root cause on the user's computer. Live Groq must be checked there using the README command before claiming that their real AI configuration works. Scanned/image-only PDFs still require OCR and are intentionally rejected with guidance.
