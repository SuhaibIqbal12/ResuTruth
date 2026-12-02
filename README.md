# ResuTruth

**Your resume tells a story. We tell you the truth.**

Evidence-grounded resume feedback: deterministic checks, optional AI interpretations, verified quotations, documented scores and annotations on the original PDF.

[Try ResuTruth](https://resutruth.vercel.app)

### The roast, up close

These annotated résumé excerpts illustrate the editorial style behind Brutal and Nuclear mode.

![Project bullets marked up with questions about invoice volume, ownership, and impact](docs/images/roast-projects.webp)

![Technical skills marked with green checks and a challenge to demonstrate algorithm experience](docs/images/roast-skills.webp)

**Release candidate 0.16.0 — light editorial frontend redesign.** See [START-HERE.md](START-HERE.md) for the Windows restart and Google setup instructions. Live OAuth, hosted Supabase policies, actual Groq output and public-host behavior still require the [manual launch checklist](docs/deployment.md). Razorpay is TEST-only; production payment collection is disabled. No accuracy percentage or hiring-outcome guarantee is claimed.

[Launch review](docs/launch-review.md) · [Deployment](docs/deployment.md) · [Privacy and retention](docs/privacy-and-history.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

## The problem

Generic AI resume feedback can sound confident while inventing achievements, overlooking a real link, treating expected graduation as suspicious, or assigning a score with no explanation. A more entertaining roast does not make those claims reliable.

ResuTruth separates what a parser can observe from what a model interprets. A quote must be located in the resume before AI feedback can appear. Known contradictions, fabricated quotations and many unsupported numerical/entity claims are rejected or constrained. Subjective judgments remain labelled as interpretations; the system cannot independently prove that an achievement happened.

## What the app does

| Capability | Implemented behavior |
| --- | --- |
| **Truth Roast** | Constructive, Brutal and Nuclear 💀 presentation over the same canonical findings. Tone changes wording only. |
| **Truth Check** | Normalized exact/cautious fuzzy quote matching, page/block evidence, contradiction checks and numeric placeholders. |
| **Truth Score** | Local documented formulas combine deterministic signals and accepted ordinal AI rubric samples. Missing dimensions stay unscored. |
| **JD Match** | Optional required/preferred skill and keyword coverage, project/work evidence, experience alignment, cautious semantic notes and grounded practice questions. Missing evidence is not a claim that you lack a skill. |
| **Recruiter View** | “Likely first-impression signals” grounded in resume evidence; a simulation, not mind-reading. |
| **Visual roast** | PDF.js renders the original uploaded PDF; linked colored annotations use extraction coordinates. No image regeneration. |
| **Accounts and quotas** | Supabase Google OAuth/PKCE, backend token verification, RLS, atomic reservations, retries and calendar quotas. |
| **Recent Analyses** | Account-isolated score/category summaries, pagination and deletion; no original PDFs, source text, JD or original finding prose in history. |
| **Payments** | Server-verified Razorpay TEST subscription flow, durable signed webhooks and lifecycle handling. No live money. |
| **Privacy controls** | Temporary upload cleanup, best-effort identifier minimization before AI, sanitized logs and minimized short-lived retry results. |

Free: **₹0, 2 successful full analyses per UTC calendar month**. Planned Plus: **₹59/month, 5 TOTAL**, not 2 + 5. Config lives in `shared/plans.json`; both plans currently use the same history retention. Unusable AI results, invalid PDFs, authentication/backend failures and cancellation before completion do not consume a full-analysis credit. A separate security throttle limits newly started work to ten attempts per ten-minute window, including failed/cancelled attempts; it does not spend monthly credits.

## Evidence-grounded architecture

```mermaid
flowchart TD
    A["Authenticated PDF upload / quota reservation"] --> B["Parser: original text and coordinates"]
    B --> C["Deterministic rule engine"]
    C --> D["Optional AI analyzer: minimized untrusted data"]
    C --> E["Evidence verifier / Truth Check"]
    D --> E
    E --> F["Scoring engine: documented formulas"]
    E --> G["Canonical analysis findings"]
    F --> G
    G --> H["Tone transformer: wording only"]
    H --> I["Visual roast and analysis panel"]
    B --> J["Original PDF.js canvas"]
    J --> I
```

Finding models are validated before scoring; the final response assembles accepted findings, scores, JD and recruiter signals. Hosted Linux isolates the existing parser **and rule engine** in one resource-bounded ephemeral child process. It is not a separate service or a general OS security sandbox. Detailed [architecture and engineering decisions](docs/architecture.md) describe failure paths and ownership boundaries.

## Engineering Decisions

- **Deterministic + AI hybrid:** parsers/rules establish observable facts; models interpret clarity and evidence. The AI does not recalculate contacts, page counts or quotas.
- **No direct LLM scores:** accepted evidence rubric levels are normalized locally, combined with documented deterministic checks and weighted only over available dimensions. Scores are editorial estimates, not commercial ATS results or truthfulness probabilities.
- **Original PDFs:** regenerating a resume image would distort the source. Coordinates are mapped onto the original PDF, including rotation/crop handling; annotations cover text blocks, not exact glyph-level phrases.
- **Hallucination checks:** quote location is mandatory, known contradictions are rejected, suggestions use verified-value placeholders, and explicit unsupported technology/employer claims are filtered. A real quote alone still cannot prove every surrounding semantic judgment.
- **Tone after analysis:** changing how feedback sounds must not change evidence, severity, confidence or score. Tests assert that invariance.
- **Server-side quota:** browser state is editable. PostgreSQL locks, leases and idempotency enforce limits across requests/devices, with a UTC month-boundary guard and abuse throttle. History deletion never refunds usage.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 16.4.1, React, TypeScript, Tailwind CSS, PDF.js |
| Backend | FastAPI, Pydantic, HTTPX, PyMuPDF |
| Identity/data | Supabase Auth and PostgreSQL/RLS |
| AI | Groq primary (`openai/gpt-oss-120b`, configurable), optional Gemini; mock provider in tests |
| Billing | Razorpay REST/Checkout, TEST mode only |
| Verification | pytest, Node tests, PostgreSQL through PGlite, Playwright |
| Prepared hosting | Vercel frontend + Render native Python backend; no deployment is claimed |

## Local setup

Recommended: Python **3.12**, Node **24** (package engines support 22.13+), npm, Git for repository/test tooling. Local audit used Python 3.12.14 and Node 24.22.1. Install dependencies from lockfiles; the Next.js security update requires `npm ci`, not merely replacing source.

Keep the complete repository structure. Backend and frontend both read `shared/plans.json`.

For your existing Windows installation, stop both servers and extract the update:

```powershell
Expand-Archive -Path "$HOME\Downloads\ResuTruth-Launch-Audit.zip" -DestinationPath "D:\ResuTruth" -Force
```

The archive contains a `ResuTruth/` root and preserves your existing `.env`/`.env.local` by excluding them. Before restarting against an existing database, run **only unapplied migrations**, including new `004_release_guards.sql`, in Supabase SQL Editor. New databases apply 001–004 in order. Do not rerun migrations already applied. See [deployment steps](docs/deployment.md).

### Backend — PowerShell window 1

```powershell
cd D:\ResuTruth\ResuTruth\backend
# First installation only:
# python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# Edit .env privately: configure Supabase and optional Groq; keep existing secrets.
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Keep the terminal open. [Backend health](http://127.0.0.1:8001/health) returns `ok / ResuTruth`. The API root `/` is not the frontend.

### Frontend — PowerShell window 2

```powershell
cd D:\ResuTruth\ResuTruth\frontend
npm ci
if (!(Test-Path .env.local)) { Copy-Item .env.example .env.local }
# Configure the public Supabase URL/publishable key in .env.local.
npm run dev -- --port 3001
```

Open [ResuTruth](http://localhost:3001) or [Analyze](http://localhost:3001/analyze). Use the same hostname configured for the Supabase OAuth callback. Keep both terminals open. Port 8001 avoids the unrelated server previously seen on 8000.

Authentication defaults to required. Set up Google and the database using [auth-and-usage.md](docs/auth-and-usage.md). For a clearly labelled **local-only** preview, `AUTH_REQUIRED=false` with `ENVIRONMENT=development` disables accounts/quotas/history; this does not test real authentication or metering. Hosted settings reject this bypass.

`npm run dev` now explicitly uses Webpack, matching the production build and resolving the shared pricing import in this directory structure. Public backend discovery never waits for Supabase. Account/session checks have deadlines and retry messages; a stale browser session cannot block explicitly enabled local analysis.

## Environment variables

Use `backend/.env.example` and `frontend/.env.example`. Never overwrite existing secrets with examples.

| Scope | Variables | Notes |
| --- | --- | --- |
| Browser public | `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Remote HTTPS origins for cloud builds; only publishable/anon keys. Public values are bundled, not secrets. |
| Source offer | `NEXT_PUBLIC_SOURCE_URL` | Public exact-release repository URL; required for cloud builds and linked in footer. |
| Backend auth | `ENVIRONMENT`, `AUTH_REQUIRED`, `CORS_ORIGINS`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SERVICE_ROLE_KEY` | Secret/service-role key stays backend-only. Hosted environments require authentication and explicit HTTPS CORS. |
| Backend AI | `AI_PROVIDER`, `GROQ_API_KEY`, `GROQ_MODEL`, token/input/timeout settings; optional `GEMINI_API_KEY`, `GEMINI_MODEL` | No provider key in browser code; one primary request with at most one schema-correction retry. |
| Parser resource boundary | `PDF_WORKER_MEMORY_MB`, `PDF_WORKER_TIMEOUT_SECONDS` | Default 256 MiB / 15 seconds on hosted Linux, one active child and ten-second CPU cap. Local default remains in-process. |
| Backend test billing | `RAZORPAY_ENABLED`, test ID/secret, webhook secrets, plan ID/cycles | Default disabled; live keys/production collection blocked. See [test guide](docs/razorpay-test-mode.md). |

Vercel builds reject missing remote API/Auth configuration and privileged public keys. `RESUTRUTH_DEPLOYMENT=true` applies those checks on another frontend host. Production variables do not repair an already-built browser bundle; rebuild after changes.

## Testing

Automated tests use generated/synthetic resumes and mock AI/payment/identity responses. They never consume paid/live LLM calls. SQL tests execute migrations, grants and RLS in PostgreSQL/PGlite. Browser tests include original PDF rendering and real local deterministic upload; intercepted responses exercise account/provider failures.

```powershell
cd D:\ResuTruth\ResuTruth\backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -c "from app.main import app; print('Import OK')"

cd ..\frontend
npm run lint
npm run typecheck
npm test
npm run test:db
npm run build
npx playwright install --with-deps chromium
npm run test:e2e
```

Browser tests need a build with the synthetic public Supabase values documented in [QA instructions](docs/qa-matrix.md), not your real account. Stop existing servers on test ports first. CI defines those values explicitly. Optional manual Groq/Razorpay checks are separate opt-in commands and are not part of pytest.

Results, reproduced defects, dependency audits and still-pending hosted checks are in [the launch review](docs/launch-review.md). No failed test is skipped to present a green release.

## Security and privacy

PDF-only, 10 MiB maximum, bounded/time-limited streamed multipart, content/header/MIME checks, page/text/block/line/link limits and explicit cleanup. Scanned, encrypted, malformed and overly complex documents return clear errors. Hosted workers cap native resource use and do not inherit provider/service secrets directly. They are not a complete malicious-code sandbox.

Resume and JD text remain untrusted data in separate provider user payloads. System instructions forbid following embedded document instructions. Quotes are verified; arbitrary score fields are rejected. Logs omit resume content, contact values, private exception chains, query strings and client addresses at application access-log level. Hosts/proxies/APM need separate configuration.

Emails, phones, likely candidate names, recognizable addresses and social URLs are redacted before external AI where practical. This is **best-effort minimization, not guaranteed anonymization**. Necessary employment/education/project context can identify a person. A minimized private retry result is replayable for 15 minutes and requires purge maintenance. History stores only numeric scores and enumerated category summaries; deleting it clears that summary/retry copy while retaining anti-abuse/quota metadata. Provider logs and infrastructure backups have separate retention. See [the retention design](docs/privacy-and-history.md).

## Known limitations

- No OCR, independent verification of achievements, calibrated hiring predictions or commercial ATS integration.
- Section reading order, dates, skills, JD semantics and entity guards are heuristic. Tables/two columns are tested for safe extraction, not perfect reconstruction. Unknown technologies/entities and subtle contradictions can evade heuristic checks.
- Subjective AI rubric levels are not objective measurements; partial scores are provisional. A live-provider benchmark on labelled resumes has not been run.
- Recent history cannot recreate the original PDF, detailed quoted report or annotations. No raw-resume archive or public sharing is implemented.
- Production payments are disabled. Hosted Google/Supabase/Groq/Razorpay setup and real-host resource/load behavior remain unverified here.
- Runtime dependency audits are clean at audit time; moderate development-only lint-tool advisories remain documented. Audit results are time-sensitive, not perpetual guarantees.

## Future roadmap

Evaluate with consented/labelled resume fixtures, improve layout-aware evidence and unknown-skill handling, add stronger parser/container isolation and measured abuse/load controls, verify hosted flows, review accessibility across browsers, and only then consider OCR, richer history or real payments as separate scoped work. None is silently enabled in this release.

## License

Original application source: **GNU AGPLv3**, see [LICENSE](LICENSE). PyMuPDF/MuPDF are dual AGPL/commercial; no commercial license is included. Preserve [third-party notices](THIRD_PARTY_NOTICES.md) and offer the corresponding deployed source to network users. Review licensing before any proprietary redistribution.

Latest visual direction: [light editorial / cobalt blue](docs/light-theme.md).
