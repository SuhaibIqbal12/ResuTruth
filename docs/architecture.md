# Architecture and engineering decisions

## Request flow and trust boundaries

The browser selects a PDF, role, experience level, optional JD and tone. FastAPI validates the Supabase bearer token remotely; a client-supplied user ID or plan cannot select ownership. The server bounds the multipart body and requests a PostgreSQL reservation keyed by authenticated user, opaque analysis ID and input digest. A replay returns a minimized cached result, a duplicate pending request returns busy, and a completed expired retry cannot charge again.

Parser → Rule Engine → optional AI Analyzer → Evidence Verifier → Scoring Engine → final Canonical Analysis → Tone Transformer → Visual Roast is the conceptual pipeline. Validated Finding objects already exist before scoring; the final analysis object combines them with score/JD/recruiter results. The AI is an optional interpreter on top of local facts, not a replacement.

Development uses the existing thread-safe parser/rule path. Hosted Linux runs that same parser and rule engine in a single ephemeral subprocess with bounded input/output, one admitted child, CPU/address-space limits and a parent wall-time deadline. A timeout kills/waits/closes pipes; no source PDF is written permanently. Direct secret environment inheritance is removed. This is a resource boundary, not a privilege/network/filesystem sandbox. The API process and PostgreSQL remain unchanged services.

## Deterministic and AI layers

PyMuPDF provides normalized text, links, page dimensions and unrotated text-block coordinates. Heading parsing, dates, contact detection, bullets, repeated wording and practical format signals are heuristic. Expected future graduation is valid. Optional missing GitHub/LinkedIn is not automatically critical. Numbers alone do not prove impact.

The provider abstraction selects Groq or Gemini; mocks are injected only by tests. Input excludes PDF bytes, filename, geometry and unnecessary contact values. Redaction is conservative and imperfect. Resume/JD text is JSON user data; both provider system prompts reject embedded instructions. The service validates one bounded structured response, allows at most one corrective schema retry, and falls back locally on timeout, invalid output, outage or rate limiting.

Truth Check attempts normalized exact/block/document matching, then narrowly bounded fuzzy matching. It attaches source coordinates and rejects missing quotes, known contradictions, unsupported numeric assertions and many explicit invented technology/employer claims. It cannot prove every semantic interpretation or real-world truth. Credibility concerns require user verification, and those external judgments cannot become rubric penalties. Output remains VERIFIED / INTERPRETATION / NEEDS_USER_VERIFICATION as appropriate.

## Scores and tone

Scores are local functions documented in `scoring-and-jd.md`. Supported AI evidence grades are ordinal 0–4 and normalized locally; an LLM cannot supply arbitrary score fields. Missing dimensions are excluded from the weighted mean and the UI reports assessable weight. Structural ATS is a text/layout compatibility estimate; credibility is internal consistency, not honesty.

Canonical severity/evidence/confidence/score is finalized before tone. Constructive / Brutal / Nuclear change presentation without mutating those facts. PDF.js draws original bytes and coordinate-linked overlays; regenerating an image would compromise evidence. Rotated/cropped pages are tested, and annotations intentionally use block rectangles. At most a few high-priority visual marks are shown; side-panel findings remain available. PDF page dimensions and browser canvas/image allocations have separate bounds, so a small file cannot request an arbitrarily large preview canvas.

## JD and recruiter simulation

Known aliases and explicit lists identify JD requirements. Evidence checks now use the matching source line so an action or negation on an unrelated line cannot inflate or erase support. Wrapped text can conservatively downgrade support; the parser does not claim full document understanding. Missing resume evidence never establishes that a person lacks a skill. AI semantic notes reuse the existing request and pass evidence verification. Recruiter View is a labelled first-impression simulation with cited evidence, not a claim to know an actual recruiter.

## Quota, retries and history

PostgreSQL transaction locks serialize account/reserve/finish/delete operations across devices/workers. Reservations have leases; stale completions cannot consume another slot. Full usable AI completion consumes a calendar credit; total AI failure/invalid input/cancellation does not. A reservation crossing UTC months is released for an explicit retry, avoiding charging the wrong month or bypassing a new-month limit. Separately, per-user fixed-window attempt counters prevent unlimited failed-work retries; these are not credits.

History insertion and completion share a transaction. Long-term records contain safe enums/counts/numeric scores, never original resume/JD/finding prose. Deletion removes history and its retry copy but preserves usage and a tombstone; a delayed finish cannot resurrect it. The fifteen-minute minimized retry cache can still contain identifying narrative context, so service-only access, expiry checks, maintenance and database Cron are required. RLS restricts reads; browser writes to quotas, plans, history and payment state are denied.

## Test payments and deployment

Razorpay TEST subscriptions bind locally owned intent/provider IDs. Server HMAC plus captured full-price payment and associated paid-invoice validation is required before granting Plus. Signed webhooks enter a durable deduplicated inbox; leased workers reconcile provider facts, handle retries, terminal states and refund tombstones. Production configuration blocks payment collection and live keys. No raw card data is stored.

Vercel builds the frontend with explicit public service origins and a source offer. Render runs one native Python API worker from the repository root layout; Supabase owns durable data and OAuth. Secrets stay on the backend. No Docker migration or separate queue service is needed for this release candidate. Host/account configuration, real integration tests, load measurements and an always-on plan decision are still manual launch gates.
