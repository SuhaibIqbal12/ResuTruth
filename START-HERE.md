# ResuTruth: restart on your Windows laptop

This update fixes startup, stalled account checks and the local analysis path. It does not configure a Google/Supabase project or supply an AI key. Your existing private environment files are excluded from this archive and preserved on extraction.

## 1. Install the updated source

Download the updated `ResuTruth-Launch-Audit.zip`. Close the old frontend and backend servers with Ctrl+C in each PowerShell window. Make sure the new download has the exact name below; Windows may append `(1)` if an older copy is still in Downloads. Then run:

```powershell
Expand-Archive -LiteralPath "$HOME\Downloads\ResuTruth-Launch-Audit.zip" -DestinationPath "D:\ResuTruth" -Force
Test-Path "D:\ResuTruth\ResuTruth\shared\plans.json"
```

The test must print `True`. Replace source files when asked. Do not delete or replace your existing private `.env` or `.env.local` files.

## 2. Choose local testing or real accounts

For a local test without Google, open the existing backend file:

```powershell
notepad D:\ResuTruth\ResuTruth\backend\.env
```

Make sure each of these settings appears once, with these values:

```dotenv
ENVIRONMENT=development
AUTH_REQUIRED=false
AI_PROVIDER=groq
GROQ_MODEL=openai/gpt-oss-120b
RAZORPAY_ENABLED=false
```

Keep your real `GROQ_API_KEY` in this backend file. Never paste it into chat or the frontend. Local mode has no sign-in, saved history or monthly metering. Real Google accounts are a separate setup in step 6; local mode does not verify them.

## 3. Start the backend — PowerShell window 1

```powershell
cd D:\ResuTruth\ResuTruth\backend
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Leave it running. In a different PowerShell window:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
(Invoke-RestMethod http://127.0.0.1:8001/api/config).auth_required
```

Expect `ok / ResuTruth`, then `False` for local mode. If it says `True`, stop and restart the backend in window 1 after saving the correct `.env`. Environment-file edits require a full restart. If port 8001 is occupied, close the previous ResuTruth backend before starting another; do not terminate unrelated programs.

## 4. Start the frontend — PowerShell window 2

Open `D:\ResuTruth\ResuTruth\frontend\.env.local` in Notepad. Keep existing public Supabase settings if you have them. Ensure the API line is:

```dotenv
NEXT_PUBLIC_API_URL=http://127.0.0.1:8001
```

Then run:

```powershell
cd D:\ResuTruth\ResuTruth\frontend
npm ci
npm run dev -- --port 3001
```

The terminal should show version `0.16.0` and `next dev --webpack`. Leave it running. Open http://localhost:3001/analyze and press Ctrl+Shift+R once. The website runs on 3001; port 8001 is the API. If port 3001 is occupied, stop your old frontend before restarting.

## 5. Test a PDF and the roast

1. Confirm the page says `Local development mode`.
2. Click the upload area or drag one selectable-text PDF up to 10 MB onto it. Confirm its filename appears.
3. Select your target role and experience level; optionally paste a JD.
4. Click `Analyze & Roast My Resume`.
5. Confirm the original PDF and results appear. Use `View evidence` on a finding to focus its source page. A page without a located finding can legitimately have no annotation.
6. For successful AI interpretation the results status is `Evidence checked`. If the provider fails or has no key, the page must show a warning and deterministic results, not a fabricated AI success. Groq's free limits, model availability and key permissions still apply.

Optional live AI diagnostic (makes a real Groq request; run only when you want to test your configured key):

```powershell
cd D:\ResuTruth\ResuTruth\backend
.\.venv\Scripts\python.exe -m app.ai.manual_groq_check --live
```

If analysis stays blocked, copy the visible error and the public `/api/config` response. Do not send `.env`, tokens or API keys.

## 6. Enable real Google sign-in

Your Groq key does not enable Google login. Follow `docs/auth-and-usage.md` to create/configure your dedicated Supabase project, apply only unapplied migrations 001–004, enable Google's provider with a real Google OAuth client, and set the backend's private Supabase settings. Keep `RAZORPAY_ENABLED=false` during this setup.

The frontend needs public values from the same Supabase project:

```dotenv
NEXT_PUBLIC_SUPABASE_URL=https://YOUR_PROJECT.supabase.co
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=YOUR_PUBLIC_PUBLISHABLE_KEY
```

Do not paste those placeholder strings unchanged. Never use a Supabase secret/service-role key in the frontend. In Supabase URL configuration allow `http://localhost:3001/auth/callback` and `http://127.0.0.1:3001/auth/callback`; Google's authorized redirect URI is the Supabase callback shown in your project's Google provider settings. Keep the same browser/hostname throughout sign-in.

After configuration, set backend `AUTH_REQUIRED=true`, restart both servers, and test sign-in. Confirm `FREE · 0 / 2 analyses used` appears and the analysis button enables after account verification. With auth required, missing configuration or an unavailable database intentionally blocks submission and displays a reason. It never silently bypasses quotas.

Official setup guides: https://supabase.com/docs/guides/auth/social-sign-in/auth-google and https://supabase.com/docs/guides/auth/redirect-urls.

## What was tested here

Automated tests use synthetic resumes and mock identity/AI responses. They cover real local PDF upload to FastAPI, original PDF rendering, dashboard interactions, mocked OAuth redirects/callback, account/quota enforcement, network failure, expired sessions and development startup without Supabase. This does not establish that your laptop's private key, Google OAuth client, hosted database or actual Groq model request succeeds. Those require the manual checks above.
