"use client";
import Link from "next/link";
import Script from "next/script";
import { useEffect, useState, useRef, useCallback } from "react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "./auth-provider";
import { pricing, priceLabel, plusCta } from "@/lib/plans";
import type {
  BillingConfig,
  BillingStatus,
  CheckoutIntent,
  CheckoutResult,
} from "@/lib/billing";
export function BillingCheckout() {
  const auth = useAuth();
  const [config, setConfig] = useState<BillingConfig | null>(null);
  const [status, setStatus] = useState<BillingStatus>({ subscription: null });
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [confirmCancel, setConfirmCancel] = useState(false);
  const requestId = useRef<string | null>(null);
  const refreshStatus = useCallback(async () => {
    const result = await apiRequest<BillingStatus>("/api/billing/status");
    setStatus(result);
    return result;
  }, []);
  useEffect(() => {
    let active = true;
    void apiRequest<BillingConfig>("/api/billing/config")
      .then((value) => {
        if (active) setConfig(value);
      })
      .catch(() => {
        if (active)
          setError(
            "Test billing configuration is unavailable. Keep the backend running and try again.",
          );
      });
    return () => {
      active = false;
    };
  }, []);
  useEffect(() => {
    if (!config?.enabled || !auth.session) return;
    const timer = setTimeout(
      () =>
        void refreshStatus().catch(() =>
          setError(
            "Billing status is unavailable. Do not start a duplicate purchase.",
          ),
        ),
      0,
    );
    return () => clearTimeout(timer);
  }, [config?.enabled, auth.session, refreshStatus]);
  async function check() {
    setBusy(true);
    setError("");
    try {
      const current = await refreshStatus();
      if (current.subscription?.provider_subscription_id)
        await apiRequest("/api/billing/reconcile", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ intent_id: current.subscription.id }),
        });
      await refreshStatus();
      await auth.refresh();
      setMessage(
        "Server-side billing check complete. Your current plan and usage are shown above.",
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Billing verification failed.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function verify(intent: CheckoutIntent, result: CheckoutResult) {
    setBusy(true);
    setError("");
    setMessage("Verifying the subscription and paid invoice on the server…");
    try {
      await apiRequest("/api/billing/verify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          intent_id: intent.intent_id,
          razorpay_payment_id: result.razorpay_payment_id,
          razorpay_subscription_id: result.razorpay_subscription_id,
          razorpay_signature: result.razorpay_signature,
        }),
      });
      await refreshStatus();
      await auth.refresh();
      setMessage(
        "Checkout response checked. Plus activates only when a full paid invoice is verified. Use Refresh verified billing if the payment is still pending.",
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Payment verification failed. Check billing status before retrying.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function openCheckout() {
    if (!auth.session || !config?.enabled || !window.Razorpay) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const storageKey = `resutruth-billing:${auth.session.user.id}`;
      if (
        status.subscription &&
        ["cancelled", "completed", "expired"].includes(
          status.subscription.provider_status,
        )
      )
        requestId.current = crypto.randomUUID();
      if (!requestId.current) {
        try {
          requestId.current = sessionStorage.getItem(storageKey);
        } catch {}
      }
      requestId.current ??= crypto.randomUUID();
      try {
        sessionStorage.setItem(storageKey, requestId.current);
      } catch {}
      const intent = await apiRequest<CheckoutIntent>(
        "/api/billing/subscriptions",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ request_id: requestId.current }),
        },
      );
      if (
        intent.mode !== "test" ||
        !intent.key_id.startsWith("rzp_test_") ||
        intent.amount !== pricing.plus.price_monthly * 100 ||
        intent.currency !== pricing.currency
      )
        throw new Error(
          "Unexpected billing configuration. Checkout was blocked.",
        );
      const checkout = new window.Razorpay({
        key: intent.key_id,
        subscription_id: intent.subscription_id,
        name: "ResuTruth — TEST MODE",
        description: `Plus · ${priceLabel(pricing.plus.price_monthly)}/month · ${pricing.plus.monthly_analyses} total analyses/month (test)`,
        theme: { color: "#f28b4b" },
        handler: (result) => void verify(intent, result),
        modal: {
          ondismiss: () => {
            setBusy(false);
            setMessage(
              "Checkout closed. Check billing status before retrying.",
            );
          },
        },
      });
      checkout.on("payment.failed", () => {
        setBusy(false);
        setError(
          "The test payment failed. Plus will activate only after server verification of a successful paid invoice.",
        );
      });
      checkout.open();
    } catch (err) {
      setBusy(false);
      setError(
        err instanceof Error ? err.message : "Checkout could not start.",
      );
    }
  }
  async function cancel() {
    if (!status.subscription) return;
    setBusy(true);
    setError("");
    try {
      const result = await apiRequest<BillingStatus>("/api/billing/cancel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ intent_id: status.subscription.id }),
      });
      setStatus(result);
      await auth.refresh();
      setConfirmCancel(false);
      setMessage(
        "Razorpay acknowledged the test cancellation request. Verified paid access remains until its paid period ends.",
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Cancellation could not be confirmed. Check the Razorpay test dashboard before retrying.",
      );
    } finally {
      setBusy(false);
    }
  }
  const sub = status.subscription;
  return (
    <section className="billing-panel" aria-labelledby="billing-title">
      <p className="eyebrow">PLUS / RAZORPAY TEST MODE</p>
      <h1 id="billing-title">A little more room.</h1>
      <p>
        {priceLabel(pricing.plus.price_monthly)}/month ·{" "}
        {pricing.plus.monthly_analyses} total successful full analyses per
        calendar month.
      </p>
      <p className="billing-test-notice">
        TEST MODE ONLY. No real money is collected by this integration. Live
        payment keys are blocked.
      </p>
      {auth.account && (
        <p className="billing-account" aria-live="polite">
          {auth.account.plan.toUpperCase()} · {auth.account.used} /{" "}
          {auth.account.limit} analyses used
        </p>
      )}
      {!config && !error && (
        <p role="status">Checking test billing configuration…</p>
      )}
      {config && !config.enabled && (
        <>
          <p>Payments and self-service upgrades are not available.</p>
          <p>{config.message}</p>
          <p>Follow docs/razorpay-test-mode.md to configure test billing.</p>
        </>
      )}
      {config?.enabled && (
        <>
          <p>
            This is a monthly test subscription for up to {config.cycles}{" "}
            billing cycles. Cancel future test renewals from this page. Existing
            monthly usage is retained when upgrading.
          </p>
          {!auth.session ? (
            <Link className="button button-primary" href="/sign-in">
              Sign in to test Plus
            </Link>
          ) : (
            <>
              <Script
                src="https://checkout.razorpay.com/v1/checkout.js"
                strategy="afterInteractive"
                onReady={() => setReady(true)}
                onError={() =>
                  setError(
                    "Razorpay Checkout could not load. Check your connection or content blocker.",
                  )
                }
              />
              {sub && (
                <div className="billing-subscription">
                  <p>
                    Razorpay test status: <strong>{sub.provider_status}</strong>
                  </p>
                  <p>Cancellation: {sub.cancel_state}</p>
                  {sub.state === "creating" && (
                    <p>
                      A creation needs reconciliation. Do not start another
                      purchase; use the documented recovery command.
                    </p>
                  )}
                </div>
              )}
              {auth.account?.plan !== "plus" &&
                (!sub ||
                  [
                    "created",
                    "authenticated",
                    "expired",
                    "cancelled",
                    "completed",
                  ].includes(sub.provider_status)) && (
                  <button
                    className="button button-primary"
                    disabled={busy || !ready || !!auth.error}
                    onClick={() => void openCheckout()}
                  >
                    {busy
                      ? "Checking test billing…"
                      : `${plusCta} — Test checkout`}
                  </button>
                )}
              <button
                className="button button-secondary"
                disabled={busy}
                onClick={() => void check()}
              >
                Refresh verified billing
              </button>
              {sub?.provider_subscription_id &&
                !["cancelled", "completed", "expired"].includes(
                  sub.provider_status,
                ) &&
                sub.cancel_state !== "scheduled" &&
                sub.cancel_state !== "confirmed" && (
                  <button
                    className="text-button"
                    disabled={busy}
                    onClick={() => setConfirmCancel(true)}
                  >
                    Cancel future test renewals
                  </button>
                )}
              {confirmCancel && (
                <div className="billing-confirm">
                  <p>
                    Stop future test renewals? Already-verified paid access
                    lasts until the paid period expires.
                  </p>
                  <button
                    className="button button-secondary"
                    disabled={busy}
                    onClick={() => void cancel()}
                  >
                    Confirm test cancellation
                  </button>
                  <button
                    className="text-button"
                    disabled={busy}
                    onClick={() => setConfirmCancel(false)}
                  >
                    Keep subscription
                  </button>
                </div>
              )}
            </>
          )}
        </>
      )}
      {(error || auth.error) && (
        <p className="upload-error" role="alert">
          {error || auth.error}
        </p>
      )}
      {message && <p role="status">{message}</p>}
      <p className="field-help">
        Mandate authorisation alone does not activate Plus. The server must
        verify the payment, invoice, subscription ownership, price and billing
        period. Monthly allowances reset by UTC calendar month, independently of
        Razorpay renewal dates.
      </p>
      <Link className="text-button" href="/analyze">
        Back to resume analysis →
      </Link>
    </section>
  );
}
