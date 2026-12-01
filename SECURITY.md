# Security and privacy reporting

Please do not file public issues containing API keys, personal resumes, tokens, payment payloads or exploitable customer data. Use the repository owner's GitHub private vulnerability reporting channel **if enabled**; otherwise request a private contact without including the exploit/customer data. No dedicated monitored disclosure inbox or response SLA is claimed.

Automated release checks test authentication, ownership/RLS, quotas, idempotency, payment signatures in TEST mode, upload bounds, native-worker cleanup and evidence controls. Passing these is not a penetration-test certification or a claim of production readiness.

Keep service-role, AI, Razorpay and webhook secrets backend-only. Public Supabase publishable/anon keys are expected; RLS and server-side identity checks remain mandatory. Revoke/rotate any real credential accidentally committed, including git history, logs and CI artifacts. `.gitignore` does not remove files already tracked.

Use exact HTTPS production CORS/auth redirects, never a wildcard with credentials. CORS is not authorization. Do not turn on request-body/AI-payload logging in hosting/APM. Retention and backups must be configured by the deployment operator.

Hosted Linux runs native parsing/rules in a bounded subprocess (CPU/address-space/wall-time, one active child). This is a resource boundary, **not** an operating-system security sandbox; keep native dependencies patched, constrain containers, and consider stronger isolation/abuse protection for hostile or high-volume traffic. Memory/resource enforcement differs on local Windows; the default local path is in-process.

The AI verifier blocks matched fabricated quotes, known fact contradictions, many unsupported numeric/entity claims and known instruction evidence. It cannot prove every semantic assertion or independently validate real-world achievements. Keep interpretation/verification labels and review sensitive feedback.

Razorpay is TEST-only and blocked in production configuration. Do not accept real-money subscriptions with this release.

The release-candidate backend enforces verified Google identities using trusted Supabase app metadata and email confirmation, not merely the presence of a bearer token. Unverified, anonymous and email-only identities are not accepted by this Google-only MVP. Keep unused sign-in providers disabled in the hosted project and verify actual Google identity fields during staging checks.
