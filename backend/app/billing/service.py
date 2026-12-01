"""Validate provider facts before writing any Plus entitlement."""

import asyncio
import logging
import time
from datetime import datetime, timezone
from uuid import UUID
from ..config import get_settings
from ..errors import ApplicationError
from ..plans import PLANS
from ..usage import UsageStore
from .provider import RazorpayProvider, ProviderError, provider_id

TERMINAL = {"cancelled", "completed", "expired"}
STATES = TERMINAL | {
    "created",
    "authenticated",
    "active",
    "pending",
    "halted",
    "paused",
    "resumed",
}
EVENTS = {
    "subscription." + s
    for s in [
        "authenticated",
        "activated",
        "charged",
        "completed",
        "updated",
        "pending",
        "halted",
        "cancelled",
        "paused",
        "resumed",
        "expired",
    ]
} | {"payment.failed", "payment.captured", "payment.refunded", "refund.processed"}
logger = logging.getLogger(__name__)


def public_billing_config(settings=None):
    s = settings or get_settings()
    enabled = bool(
        s.razorpay_enabled
        and s.auth_required
        and s.environment != "production"
        and s.razorpay_key_id.startswith("rzp_test_")
        and s.razorpay_key_secret
        and s.razorpay_webhook_secret
        and s.razorpay_plus_plan_id
        and s.supabase_url
        and s.supabase_service_role_key
        and s.supabase_publishable_key
    )
    return {
        "enabled": enabled,
        "mode": "test",
        "price_monthly": PLANS["plus"]["price_monthly"],
        "currency": PLANS["currency"],
        "monthly_analyses": PLANS["plus"]["monthly_analyses"],
        "cycles": s.razorpay_subscription_cycles,
        "message": (
            "Razorpay TEST MODE. No real money."
            if enabled
            else "Test payments require backend and Razorpay dashboard setup. Live payments are disabled."
        ),
    }


def require_billing():
    if not public_billing_config()["enabled"]:
        raise ApplicationError(
            "BILLING_NOT_CONFIGURED",
            "Razorpay test billing is not configured. Follow docs/razorpay-test-mode.md.",
            503,
        )


class BillingStore(UsageStore):
    async def rpc(self, name, params):
        try:
            return await super().rpc(name, params)
        except ApplicationError:
            raise ApplicationError(
                "BILLING_DATABASE_UNAVAILABLE",
                "Billing status could not be saved or verified. Check status before attempting another purchase.",
                503,
            ) from None

    async def lookup(self, user=None, intent=None, subscription=None):
        return await self.rpc(
            "billing_lookup",
            {
                "p_user": str(user.id) if user else None,
                "p_intent": str(intent) if intent else None,
                "p_subscription": subscription,
            },
        )

    async def owned(self, user, intent):
        result = await self.lookup(user, intent)
        if not result:
            raise ApplicationError(
                "SUBSCRIPTION_NOT_FOUND",
                "This subscription does not belong to your account.",
                404,
            )
        return result


def get_billing_store():
    return BillingStore()


def get_razorpay_provider():
    require_billing()
    return RazorpayProvider(get_settings())


def validate_plan(plan, intent):
    item = plan.get("item") or {}
    if not (
        plan.get("id") == intent["provider_plan_id"]
        and plan.get("period") == "monthly"
        and plan.get("interval") == 1
        and item.get("amount") == intent["amount"]
        and item.get("currency") == intent["currency"]
        and not item.get("tax_id")
        and not item.get("tax_group_id")
    ):
        raise ApplicationError(
            "RAZORPAY_PLAN_MISMATCH",
            "The Razorpay plan must match the configured monthly Plus price/currency, with no additional taxes or add-ons.",
            409,
        )


def validate_subscription(sub, intent, settings):
    if not (
        sub.get("plan_id") == intent["provider_plan_id"]
        and sub.get("quantity") == 1
        and sub.get("total_count") == intent["cycles"]
        and (sub.get("notes") or {}).get("resutruth_intent") == intent["id"]
        and intent["provider_key_id"] == settings.razorpay_key_id
        and sub.get("status") in STATES
    ):
        raise ApplicationError(
            "SUBSCRIPTION_MISMATCH",
            "The subscription could not be matched to this account and test plan.",
            409,
        )
    provider_id(sub.get("id"), "sub")
    if (
        intent.get("provider_subscription_id")
        and sub["id"] != intent["provider_subscription_id"]
    ):
        raise ApplicationError(
            "SUBSCRIPTION_MISMATCH", "Subscription identifier mismatch.", 409
        )


def iso(value):
    if type(value) is not int:
        return None
    try:
        return datetime.fromtimestamp(value, timezone.utc).isoformat()
    except (ValueError, OverflowError, OSError):
        return None


def payment_proof(payment, invoice, intent):
    """Authorization/mandate success alone never grants an entire paid month."""
    pid = provider_id(payment.get("id"), "pay")
    if not (
        invoice.get("id") == payment.get("invoice_id")
        and invoice.get("subscription_id") == intent["provider_subscription_id"]
        and payment.get("order_id") == invoice.get("order_id")
        and payment.get("order_id")
    ):
        raise ApplicationError(
            "PAYMENT_EVIDENCE_MISMATCH",
            "Payment/invoice association could not be verified. Plus was not activated.",
            409,
        )
    refunded = payment.get("amount_refunded", 0)
    if type(refunded) is not int:
        raise ProviderError()
    if refunded > 0 or payment.get("status") == "refunded":
        return None, pid
    if (
        payment.get("status") != "captured"
        or payment.get("captured") is not True
        or invoice.get("status") != "paid"
    ):
        return None, None
    if not (
        invoice.get("payment_id") == pid
        and payment.get("amount") == intent["amount"]
        and payment.get("currency") == intent["currency"]
        and invoice.get("amount") == intent["amount"]
        and invoice.get("currency") == intent["currency"]
        and invoice.get("amount_paid") == intent["amount"]
        and invoice.get("amount_due") == 0
    ):
        raise ApplicationError(
            "PAYMENT_EVIDENCE_MISMATCH",
            "The paid amount/currency could not be verified against Plus pricing.",
            409,
        )
    start, end = invoice.get("billing_start"), invoice.get("billing_end")
    if not (
        type(start) is int
        and type(end) is int
        and 0 < end - start <= 35 * 86400
        and iso(start)
        and iso(end)
    ):
        raise ApplicationError(
            "PAYMENT_PERIOD_UNVERIFIED",
            "The paid invoice billing period is unavailable. Wait for billing verification; do not pay again.",
            409,
        )
    return {
        "payment_id": pid,
        "invoice_id": invoice["id"],
        "amount": intent["amount"],
        "currency": intent["currency"],
        "start": iso(start),
        "end": iso(end),
    }, None


async def reconcile(
    intent,
    store,
    provider,
    settings=None,
    payment_id=None,
    terminal_event=None,
    discover=True,
    refund_event=False,
):
    settings = settings or get_settings()
    version = await store.rpc("billing_sync_begin", {"p_intent": intent["id"]})
    sub = await provider.subscription(intent["provider_subscription_id"])
    validate_subscription(sub, intent, settings)
    validate_plan(await provider.plan(intent["provider_plan_id"]), intent)
    proofs, revoked = [], []
    if payment_id:
        payment = await provider.payment(payment_id)
        if payment.get("id") != payment_id:
            raise ProviderError()
        # A mandate/authentication transaction can lack a paid subscription invoice.
        if payment.get("invoice_id"):
            invoice = await provider.invoice(
                provider_id(payment.get("invoice_id"), "inv")
            )
            proof, refund = payment_proof(payment, invoice, intent)
            if refund_event:
                proof, refund = None, payment["id"]
            if proof:
                proofs.append(proof)
            if refund:
                revoked.append(refund)
    elif discover:
        # At most 120 configured cycles. Two pages cover the supported maximum.
        invoices = []
        for skip in (0, 100):
            page = await provider.invoices(sub["id"], skip)
            items = page.get("items")
            if not isinstance(items, list):
                raise ProviderError()
            invoices.extend(items)
            if len(items) < 100:
                break
        candidates = [
            i
            for i in invoices
            if i.get("status") == "paid"
            and type(i.get("billing_end")) is int
            and i["billing_end"] > time.time()
        ]
        for invoice in sorted(candidates, key=lambda i: i["billing_end"], reverse=True)[
            :3
        ]:
            payment = await provider.payment(
                provider_id(invoice.get("payment_id"), "pay")
            )
            proof, refund = payment_proof(payment, invoice, intent)
            if proof:
                proofs.append(proof)
            if refund:
                revoked.append(refund)
    state = terminal_event if terminal_event in TERMINAL else sub["status"]
    await store.rpc(
        "billing_apply",
        {
            "p_intent": intent["id"],
            "p_version": version,
            "p_status": state,
            "p_start": iso(sub.get("current_start")),
            "p_end": iso(sub.get("current_end")),
            "p_proofs": proofs,
            "p_revoked": revoked,
        },
    )
    return await store.lookup(intent=intent["id"])


async def process_next(store, provider, settings=None):
    event = await store.rpc("billing_claim", {})
    if not event:
        return False
    result = "done"
    try:
        sid = event.get("subscription_id")
        if not sid and event.get("payment_id"):
            payment = await provider.payment(event["payment_id"])
            if payment.get("invoice_id"):
                sid = (await provider.invoice(payment["invoice_id"])).get(
                    "subscription_id"
                )
        if not sid:
            result = "ignored"
        else:
            intent = await store.lookup(subscription=sid)
            if not intent:
                sub = await provider.subscription(sid)
                raw = (sub.get("notes") or {}).get("resutruth_intent")
                try:
                    identifier = UUID(raw or "")
                except (ValueError, TypeError):
                    identifier = None
                intent = await store.lookup(intent=identifier) if identifier else None
                if intent:
                    validate_subscription(sub, intent, settings or get_settings())
                    intent = await store.rpc(
                        "billing_bind",
                        {
                            "p_intent": intent["id"],
                            "p_subscription": sid,
                            "p_plan": intent["provider_plan_id"],
                            "p_key_id": intent["provider_key_id"],
                        },
                    )
            if intent:
                terminal = event["event_type"].removeprefix("subscription.")
                await reconcile(
                    intent,
                    store,
                    provider,
                    settings,
                    event.get("payment_id"),
                    terminal,
                    refund_event=event["event_type"] == "refund.processed",
                    discover=event["event_type"]
                    in {
                        "subscription.charged",
                        "subscription.activated",
                        "subscription.resumed",
                    },
                )
            else:
                result = "ignored"
    except Exception:
        result = "retry"
        logger.warning(
            "Test billing event processing deferred; inspect queue/dead letters and provider availability."
        )
    await store.rpc(
        "billing_event_finish",
        {"p_id": event["event_id"], "p_lease": event["lease"], "p_state": result},
    )
    return True


async def worker_loop():
    while True:
        try:
            store = get_billing_store()
            provider = get_razorpay_provider()
            if not await process_next(store, provider):
                await asyncio.sleep(2)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning(
                "Test billing worker unavailable; verify migration and server configuration."
            )
            await asyncio.sleep(15)
