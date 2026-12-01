# Razorpay TEST subscriptions — setup and verification

This release implements TEST MODE only. It does not enable real payments. `rzp_live_` keys and `RAZORPAY_MODE=live` are rejected. Enabling test payments in `ENVIRONMENT=production` is also rejected, to prevent test purchases granting entitlements to a production audience. Use a dedicated Supabase test project and a development/staging backend with authenticated users.

## Prerequisites

Complete `auth-and-usage.md`: a working Supabase project, Google sign-in, the first SQL migration and the backend service key. Preserve all existing `.env`/`.env.local` contents, including the Groq key. Never send API/webhook secrets through chat, browser variables, screenshots or source control.

Run **only the new** `supabase/migrations/002_razorpay_test_billing.sql` once against the same test database where migration 001 is already installed. It creates the private billing tables/functions and adds billing-source/provider fields to subscriptions. Do not rerun migration 001 against existing tables. Both migrations are transactional.

## Exact Razorpay dashboard setup

The steps below follow the official documentation linked at the end. Dashboard availability can depend on your merchant account. If Subscriptions or an option is unavailable, check Razorpay support/your account configuration rather than selecting a different payment product.

1. Sign in to the Razorpay Payments Dashboard and select **Test Mode**. Keep Test Mode selected throughout setup and testing.
2. Go to **Account & Settings → API Keys** under Website and app settings, then **Generate Key**. Securely save the test ID (starts `rzp_test_`) and secret. Existing merchant keys may be shared by other integrations; do not regenerate/deactivate an existing set casually.
3. Go to **Subscriptions** under PAYMENT PRODUCTS → **Plans** → **+ New Plan**. Enter a descriptive name such as `ResuTruth Plus Test`, a monthly frequency with interval 1, currency **INR**, and billing amount **₹59**. No trial, upfront add-ons, discounts or extra taxes are configured by this app. Click **Create Plan**, then copy its `plan_...` identifier. The backend checks its API amount is **5900 paise**, INR, monthly interval 1 before creating a subscription. Razorpay plans cannot be edited/deleted; create a new matching test plan if a plan was entered incorrectly.
4. Prepare a **public HTTPS staging URL** that forwards to this backend, for example your own staging host's `/api/billing/webhook`. Localhost is not a deliverable webhook address. Razorpay's current validation documentation also lists several common tunnel/test domains as blocked; follow its current localhost/staging testing guide rather than assuming ngrok or webhook.site will work.
5. Go to **Accounts & Settings → Webhooks** under Website and app settings → **+ Add New Webhook**. Enter your HTTPS `/api/billing/webhook` URL. Choose a separate strong webhook secret, set the alert email, and select these Subscription events offered in the dashboard:

   ```text
   subscription.authenticated
   subscription.activated
   subscription.charged
   subscription.completed
   subscription.updated
   subscription.pending
   subscription.halted
   subscription.cancelled
   subscription.paused
   subscription.resumed
   ```

   Also select **payment.failed**, **payment.captured** and **refund.processed** for payment/refund notifications. Choose the documented event names actually listed in your account. Expired paid access is enforced by database timestamps even without an expiration webhook. Click **Create Webhook** and keep it enabled. If Test Mode asks for its documented test OTP during webhook setup, the official guide currently specifies `754081`; this is not a live banking OTP.
6. Add the following to your existing `D:\ResuTruth\ResuTruth\backend\.env`:

   ```dotenv
   ENVIRONMENT=staging
   AUTH_REQUIRED=true
   RAZORPAY_ENABLED=true
   RAZORPAY_MODE=test
   RAZORPAY_KEY_ID=rzp_test_YOUR_KEY_ID
   RAZORPAY_KEY_SECRET=YOUR_TEST_API_SECRET
   RAZORPAY_WEBHOOK_SECRET=YOUR_SEPARATE_WEBHOOK_SECRET
   RAZORPAY_PLUS_PLAN_ID=plan_YOUR_TEST_PLAN
   RAZORPAY_SUBSCRIPTION_CYCLES=12
   ```

   Use `development` instead of `staging` for a local backend reached through your approved public webhook route. Keep `SUPABASE_URL`, publishable key, backend service-role/secret key and existing AI settings. No Razorpay environment variable is needed in frontend. Checkout receives only the public key ID and subscription ID from the authenticated backend.
7. Restart backend and frontend using the root README commands. The enabled FastAPI lifespan starts a worker for the durable inbox automatically; no payment worker terminal is required. `/api/billing/config` should report `enabled: true`, `mode: test` and the configured price/allowance. It never returns secrets.
8. From the backend directory run this optional real-provider, read-only check:

   ```powershell
   .\.venv\Scripts\python.exe -m app.billing.manual_check --test
   ```

   It fetches the test plan and validates configuration; it does **not** create a subscription, charge a card, or prove a complete checkout/webhook round trip. Keep this distinction when reporting results.

## Perform the actual TEST transaction

1. In Chrome/Edge, open `http://localhost:3001/checkout` and sign in to your test account. Use the same frontend hostname you configured for Supabase redirects.
2. Confirm the page prominently says **TEST MODE ONLY** and shows the expected price and five-total allowance. Click **Upgrade to Plus — Test checkout**. The backend creates/reuses a locally owned Razorpay subscription, and official Razorpay Checkout opens with its test key.
3. Use a **Razorpay-documented subscription test card**, not a real card. The official test guide currently lists domestic Visa `4718 6091 0820 4366`, a random test CVV and a future expiry. Complete the Razorpay test authentication flow and choose its success result where offered. Consult the linked official guide if the test options change.
4. The browser callback is submitted to FastAPI. HMAC authenticity alone is not enough for a full month: the backend fetches the subscription, plan, payment and invoice. It requires a captured full-price INR payment and a paid invoice bound to that same subscription/order/payment, with a valid billing interval.
5. When those checks succeed, the database grants Plus through the verified paid period and the UI reloads the authoritative account allowance. A fresh account displays **PLUS · 0 / 5 analyses used**. An account that already used two Free analyses this calendar month displays **PLUS · 2 / 5**, preserving the five-TOTAL rule rather than accidentally granting seven.
6. Check Razorpay's test subscription/payment and webhook delivery screens. The webhook must show an accepted 2xx delivery. In the database, check a processed `billing_events` row, a verified payment row and the Plus entitlement. No raw webhook/customer/card payload is retained by this app.
7. If Checkout closed or a callback was lost, use **Refresh verified billing**. It reads authoritative provider state/invoices; it does not initiate another charge. If the first transaction only authorized a mandate, wait for the full paid invoice; the app intentionally remains Free until payment evidence is sufficient.

## Lifecycle test checklist

- **Renewal:** Razorpay's Test Subscriptions guide documents a **Charge this now** option on a test subscription for simulating a subsequent debit. Use its success path and confirm `subscription.charged`, a new verified invoice/payment and an extended paid entitlement. Usage is still counted by UTC calendar month and does not reset on every billing event.
- **Failure:** Use the documented test charge failure option; verify pending/halted status is synchronized. No unpaid period is added. Existing verified paid access remains until its own end.
- **Cancellation:** On the app's billing page select **Cancel future test renewals**, then explicitly confirm. The server calls Razorpay's cancellation API and records acknowledgement; active subscriptions request cancellation at cycle end. Repeated/concurrent requests are fenced so they do not repeat a provider cancellation blindly. Paid access is not silently refunded or reset.
- **Expiration/completion:** Access returns to Free when the verified paid period ends. Terminal provider states cannot be replaced by a delayed active/pending event. If shortening a test timeline manually in the database, do so only in the isolated test project and keep the provider event checks separate from that synthetic exercise.
- **Duplicates/out-of-order:** Use the dashboard's available webhook replay tools or a properly signed fixture against an isolated test setup. Confirm one inbox event per ID/body hash, no repeated credit grant and no shortening of a newer paid interval. Never replay a raw fixture with production keys.
- **Refunds:** Process a refund in the Razorpay test dashboard and check `refund.processed`. This MVP conservatively revokes the affected payment's entitlement for any processed refund, including a partial refund. A durable revocation tombstone prevents delayed capture evidence from restoring it. Other separately verified paid periods are recomputed normally. No refund-issuing endpoint was added to the app.

No real Razorpay credentials or hosted Supabase setup were available in the implementation environment, so the actual checkout/webhook test above remains a manual integration step. Automated tests mock the external provider/identity while executing the real quota/billing SQL in PostgreSQL.

## Reliability, persistence and recovery

`billing_intents` binds a user, request UUID, test key ID, plan/price, cycle count and provider subscription. Creation is serialized per user and reuses an existing checkout. The implementation does not assume Razorpay subscription creation supports an idempotency header. A definitive HTTP rejection can be retried explicitly; an ambiguous timeout or crash after a remote create is blocked rather than blindly creating another subscription.

To recover an uncertain creation, find the **existing** `sub_...` in your test account/API and confirm its `notes.resutruth_intent` is the saved local intent UUID. From backend:

```powershell
.\.venv\Scripts\python.exe -m app.billing.manual_check --test --intent YOUR_EXISTING_INTENT_UUID --subscription sub_YOUR_EXISTING_SUBSCRIPTION
```

This validates the remote binding, saves it when necessary and reconciles existing invoices. It cannot create a subscription or charge money. If no remote subscription exists, an administrator must verify that fact before releasing the stuck intent; do not alter billing records to pretend a payment succeeded. Configuration/key/plan changes during an open checkout require reconciliation, not automatic substitution.

`billing_events` stores event metadata/hash/IDs only. Raw-body HMAC is verified before enqueue; the endpoint limits its body and gives the database four seconds to persist before returning an error for safe provider retry. A durable worker claims each event with a five-minute lease, retries provider/database failures with backoff and dead-letters after ten attempts. This survives web-process restarts and supports multiple server instances. Inspect `billing_events` for `state='dead'` and static warning logs; configure operational alerting before any future production rollout. A webhook acknowledgement means the inbox write was accepted, not that the entitlement has already been processed.

Reconciliation fetches current provider facts rather than trusting delivery order. Version fences keep older concurrent provider snapshots from replacing newer state. Payment/invoice IDs deduplicate grants; terminal states and refund tombstones are monotonic. The `subscriptions` row represents paid access, while `billing_intents.provider_status` represents Razorpay lifecycle. No billing path clears or resets `analysis_usage`.

After correcting a test configuration/provider outage, an administrator can retry a dead-letter event by setting only that event's state to `pending`, attempts to zero and `next_attempt_at=now()` in the isolated test database. The same unique event/payment constraints still prevent a duplicate entitlement. Do not change entitlement/payment data just to make a status green.

## Limits

Only test mode is implemented. Live mode, production money, proration, coupons, tax handling, automated refunds, plan changes and card-update flows require a separate reviewed implementation. The configured subscription ends after its finite cycle count (12 by default); it is not advertised as an infinite mandate. No real-money readiness is implied by passing mock/API/database tests.

Paid invoice intervals are authoritative and cannot exceed 35 days for this monthly plan. Future-start/trial/add-on subscriptions are not created by the app. Missing invoice period data, a mismatched amount/currency/order/subscription, or an unverified provider response fails closed instead of manufacturing Plus access. Read-only reconciliation scans at most two pages of 100 invoices and checks at most three currently relevant paid invoices; older historical billing is not exposed as an account-history feature.

## Official documentation used

- API keys/authentication: https://razorpay.com/docs/api/authentication
- Checkout and subscription signature: https://razorpay.com/docs/payments/subscriptions/integration-guide
- Plans/dashboard steps: https://razorpay.com/docs/payments/subscriptions/create-plans
- Test authentication/renewal/failure flow: https://razorpay.com/docs/payments/subscriptions/test
- Webhook setup: https://razorpay.com/docs/webhooks/setup-edit-payments
- Raw signature, duplicates and ordering: https://razorpay.com/docs/webhooks/validate-test
- Invoice association/periods: https://razorpay.com/docs/api/payments/subscriptions/fetch-invoices
- Cancellation API: https://razorpay.com/docs/api/payments/subscriptions/cancel-subscription
- Refund event payloads: https://github.com/razorpay/markdown-docs/blob/master/webhooks/refunds.md

For release 0.14.0, apply all unapplied migrations 001–004 in order. Hosted staging startup checks schema version 4; do not omit privacy/history and quota-guard migrations merely because billing was introduced in migration 002.
