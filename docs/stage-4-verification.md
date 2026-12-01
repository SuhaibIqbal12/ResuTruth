# Stage 4: AI analysis and Truth Check

## Changes

New `backend/app/ai/` modules: provider interface/Gemini/mock, bounded input preparation, strict schemas, evidence matching, verifier and retry/fallback orchestration. Shared finding models, response models, settings, API pipeline, environment examples and dependencies were updated. Frontend API types, upload/result components and landing-page capability descriptions now support optional verified AI feedback. `backend/tests/test_ai.py` adds mocked and adversarial tests; test fixtures disable live providers.

## How it works

PDF extraction → unchanged deterministic analysis → minimized AI input → strict Pydantic validation → Truth Check → canonical public results.

Gemini uses a backend-only key. No key, timeouts, provider failures, schema failure after one corrective retry, or verifier errors preserve deterministic results and return a clear warning. Mock providers are explicitly injected in tests, never automatically selected. Schema correction never echoes invalid raw output.

Every displayed AI finding has matched resume evidence. Matching normalizes case, whitespace, bullets, typographic characters and extraction hyphenation, preserving original text positions. Exact block/document matches attach source page/block geometry. Cross-block matches retain contributing block IDs and choose the box with greatest overlap. Conservative fuzzy matching accepts spacing changes or one similar long-word typo at >=0.94; changed numbers and negations are rejected. Displayed quotes come from actual source text. Match scores measure text similarity, not resume quality.

AI findings remain `AI_INTERPRETATION`, with `INTERPRETATION` or `NEEDS_USER_VERIFICATION`; quote matching does not turn subjective judgments into verified facts. Credibility concerns require user verification. Existing deterministic results retain their classifications.

Known contradiction patterns reject detected contacts/skills described as missing, no metrics despite quantified bullets, incorrect page counts, future expected graduation criticism and inappropriate student experience expectations. False fake/lying accusations and categorical invented recruiter outcomes are rejected. Numeric suggestions conservatively become verified placeholders, including numbers that happen to appear elsewhere in the resume.

Discarded metadata contains only ID/category/reason/match score, remains internal and is excluded from serialization. Raw prompts, AI responses and discarded narratives are not exposed or logged by application code.

## Privacy and limitations

Gemini receives selected resume sections, deterministic context, role, experience and optional JD. Detected emails, phones and URLs are redacted. This is not complete anonymization: names, employers and identifying project details can remain, especially on headingless resumes. PDF bytes, filenames and geometry are not sent. Provider policies govern sent text. PDFs are not permanently stored by the app.

Resume input is capped at 60,000 characters and JD at 12,000; truncation is declared in the UI. At most 20 AI findings are accepted. Provider responses are bounded. The default per-attempt timeout is 20 seconds, with at most two schema attempts.

Truth Check is an evidence/known-contradiction guard, not proof of semantic truth or real-world claims. Pattern checks can miss unusual wording; parser estimates and section/skill detection remain heuristic. Conservative filtering can reject useful feedback.

Roast mode is saved, but Constructive/Brutal/Nuclear wording transformation remains a later stage. No scoring, OCR, payments or final PDF annotation viewer was added.

## Tests

88 backend tests passed, including previous parser/upload/rule regression tests, mocked Gemini HTTP transport, schema correction/failure, timeout, provider selection, input redaction/caps, cross-block/second-page provenance, exact/fuzzy matching, serialization and verifier-error fallback.

Adversarial tests cover GitHub and Python falsely missing, no metrics despite quantities, invented 40% improvement, fabricated quotes, future graduation criticism, fake/lying accusations, invented recruiter outcomes and inappropriate student expectations. Unsupported numeric suggestions become placeholders. Public API tests confirm rejected content and discarded metadata cannot reach users.

Frontend lint, type checking and production build passed. No automated tests make paid/live LLM calls. Live Gemini was not tested because no user key was supplied. Browser visual QA was unavailable in the execution environment.

Official Gemini references checked for REST and structured JSON configuration:
- https://ai.google.dev/api/generate-content
- https://ai.google.dev/gemini-api/docs/generate-content/structured-output

## Run and next step

The root README contains Windows update/start commands, backend key setup, architecture and test instructions. Wait for the user's next stage prompt.
