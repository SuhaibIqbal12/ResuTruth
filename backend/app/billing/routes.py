import asyncio
import hashlib
import json
import re
from uuid import UUID
from fastapi import APIRouter, Depends, Request, Response
from ..auth import get_current_user, User
from ..config import get_settings
from ..errors import ApplicationError
from ..plans import PLANS
from .models import CheckoutRequest, VerifyRequest, IntentRequest
from .provider import verify_signature, provider_id, ProviderError
from .service import (
    BillingStore,
    get_billing_store,
    get_razorpay_provider,
    public_billing_config,
    require_billing,
    validate_plan,
    validate_subscription,
    reconcile,
    EVENTS,
)

router = APIRouter(prefix="/api/billing", tags=["test billing"])


async def billing_user(user: User | None = Depends(get_current_user)):
    if user is None:
        raise ApplicationError(
            "AUTHENTICATION_REQUIRED", "Sign in before using test billing.", 401
        )
    return user


def checkout_response(intent):
    if not intent.get("provider_subscription_id"):
        raise ApplicationError(
            "SUBSCRIPTION_CREATION_UNCERTAIN",
            "A subscription creation is already in progress or needs reconciliation. Do not start another purchase; follow the billing reconciliation guide.",
            409,
        )
    if intent["provider_status"] not in {"created", "authenticated"}:
        raise ApplicationError(
            "SUBSCRIPTION_ALREADY_EXISTS",
            "Manage the existing subscription before attempting another purchase.",
            409,
        )
    return {
        "intent_id": intent["id"],
        "subscription_id": intent["provider_subscription_id"],
        "key_id": intent["provider_key_id"],
        "mode": "test",
        "amount": intent["amount"],
        "currency": intent["currency"],
        "cycles": intent["cycles"],
    }


def status_response(intent):
    if not intent:
        return {"subscription": None}
    return {
        "subscription": {
            key: intent.get(key)
            for key in [
                "id",
                "mode",
                "state",
                "provider_subscription_id",
                "provider_status",
                "provider_period_start",
                "provider_period_end",
                "cancel_state",
                "cycles",
            ]
        }
    }


@router.get("/config")
def config(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return public_billing_config()


@router.post("/subscriptions")
async def create(
    body: CheckoutRequest,
    response: Response,
    user: User = Depends(billing_user),
    store: BillingStore = Depends(get_billing_store),
    provider=Depends(get_razorpay_provider),
):
    settings = get_settings()
    spec = {
        "provider_plan_id": settings.razorpay_plus_plan_id,
        "amount": PLANS["plus"]["price_monthly"] * 100,
        "currency": PLANS["currency"],
    }
    validate_plan(await provider.plan(spec["provider_plan_id"]), spec)
    begun = await store.rpc(
        "billing_begin",
        {
            "p_user": str(user.id),
            "p_key": str(body.request_id),
            "p_plan": spec["provider_plan_id"],
            "p_key_id": settings.razorpay_key_id,
            "p_amount": spec["amount"],
            "p_currency": spec["currency"],
            "p_cycles": settings.razorpay_subscription_cycles,
        },
    )
    if begun["action"] == "already_plus":
        raise ApplicationError(
            "ALREADY_PLUS", "Your verified Plus access is already active.", 409
        )
    intent = begun["intent"]
    if (
        any(
            intent[key] != spec[key]
            for key in ("provider_plan_id", "amount", "currency")
        )
        or intent["provider_key_id"] != settings.razorpay_key_id
    ):
        raise ApplicationError(
            "BILLING_CONFIGURATION_CHANGED",
            "The saved checkout belongs to an older billing configuration. Reconcile it before attempting another subscription.",
            409,
        )
    if begun["action"] == "create":
        try:
            sub = await provider.create(intent)
        except ProviderError as error:
            if error.definitive:
                await store.rpc("billing_create_failed", {"p_intent": intent["id"]})
            raise
        validate_subscription(sub, intent, settings)
        intent = await store.rpc(
            "billing_bind",
            {
                "p_intent": intent["id"],
                "p_subscription": sub["id"],
                "p_plan": spec["provider_plan_id"],
                "p_key_id": settings.razorpay_key_id,
            },
        )
    response.headers["Cache-Control"] = "no-store"
    return checkout_response(intent)


@router.post("/verify")
async def verify(
    body: VerifyRequest,
    response: Response,
    user: User = Depends(billing_user),
    store: BillingStore = Depends(get_billing_store),
    provider=Depends(get_razorpay_provider),
):
    intent = await store.owned(user, body.intent_id)
    # Use our persisted provider subscription ID, never trust the browser's ID alone.
    sid = intent.get("provider_subscription_id")
    if (
        not sid
        or body.razorpay_subscription_id != sid
        or not verify_signature(
            (body.razorpay_payment_id + "|" + sid).encode(),
            body.razorpay_signature,
            get_settings().razorpay_key_secret.get_secret_value(),
        )
    ):
        raise ApplicationError(
            "INVALID_PAYMENT_SIGNATURE",
            "Payment signature verification failed. Plus was not activated.",
            400,
        )
    result = await reconcile(
        intent, store, provider, payment_id=body.razorpay_payment_id
    )
    response.headers["Cache-Control"] = "no-store"
    return status_response(result)


@router.get("/status")
async def status(
    response: Response,
    user: User = Depends(billing_user),
    store: BillingStore = Depends(get_billing_store),
):
    response.headers["Cache-Control"] = "no-store"
    return status_response(await store.lookup(user))


@router.post("/reconcile")
async def refresh(
    body: IntentRequest,
    response: Response,
    user: User = Depends(billing_user),
    store: BillingStore = Depends(get_billing_store),
    provider=Depends(get_razorpay_provider),
):
    intent = await store.owned(user, body.intent_id)
    if not intent.get("provider_subscription_id"):
        return checkout_response(intent)
    result = await reconcile(intent, store, provider)
    response.headers["Cache-Control"] = "no-store"
    return status_response(result)


@router.post("/cancel")
async def cancel(
    body: IntentRequest,
    response: Response,
    user: User = Depends(billing_user),
    store: BillingStore = Depends(get_billing_store),
    provider=Depends(get_razorpay_provider),
):
    intent = await store.owned(user, body.intent_id)
    if intent["cancel_state"] in {"scheduled", "confirmed"} or intent[
        "provider_status"
    ] in {"cancelled", "completed", "expired"}:
        return status_response(intent)
    sid = provider_id(intent.get("provider_subscription_id"), "sub")
    claim = await store.rpc(
        "billing_cancel_begin", {"p_user": str(user.id), "p_intent": intent["id"]}
    )
    if claim["action"] != "cancel":
        if claim["intent"]["cancel_state"] in {"scheduled", "confirmed"}:
            return status_response(claim["intent"])
        raise ApplicationError(
            "CANCELLATION_PENDING",
            "A cancellation is already processing or awaiting provider confirmation. Check billing status and the test dashboard before retrying.",
            409,
        )
    # Acknowledge only after the provider returns success. Cancelling never creates a new mandate.
    try:
        sub = await provider.cancel(
            sid,
            intent["provider_status"]
            in {"active", "pending", "halted", "paused", "resumed"},
        )
    except ProviderError as error:
        if error.definitive:
            await store.rpc(
                "billing_cancel_state",
                {"p_user": str(user.id), "p_intent": intent["id"], "p_state": "none"},
            )
        raise
    validate_subscription(sub, intent, get_settings())
    await store.rpc(
        "billing_cancel_state",
        {"p_user": str(user.id), "p_intent": intent["id"], "p_state": "scheduled"},
    )
    result = await reconcile(
        intent,
        store,
        provider,
        terminal_event="cancelled" if sub["status"] == "cancelled" else None,
        discover=False,
    )
    response.headers["Cache-Control"] = "no-store"
    return status_response(result)


def entity(payload, name):
    row = payload.get(name, {})
    return (
        row.get("entity", {})
        if isinstance(row, dict) and isinstance(row.get("entity", {}), dict)
        else {}
    )


@router.post("/webhook")
async def webhook(request: Request, store: BillingStore = Depends(get_billing_store)):
    require_billing()
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 512 * 1024:
            raise ApplicationError(
                "WEBHOOK_TOO_LARGE", "Webhook body exceeds the limit.", 413
            )
    settings = get_settings()
    secrets = [
        settings.razorpay_webhook_secret,
        settings.razorpay_webhook_previous_secret,
    ]
    if not any(
        verify_signature(
            bytes(raw),
            request.headers.get("x-razorpay-signature", ""),
            s.get_secret_value(),
        )
        for s in secrets
        if s
    ):
        raise ApplicationError(
            "INVALID_WEBHOOK_SIGNATURE", "Webhook signature verification failed.", 400
        )
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError()
        event = data.get("event")
        if not isinstance(event, str):
            raise ValueError()
        if event not in EVENTS:
            return {"state": "ignored"}
        identifier = request.headers.get("x-razorpay-event-id", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", identifier):
            raise ValueError()
        payload = data.get("payload", {})
        if not isinstance(payload, dict):
            raise ValueError()
        sub, payment = entity(payload, "subscription"), entity(payload, "payment")
        sid = sub.get("id")
        pid = payment.get("id") or entity(payload, "refund").get("payment_id")
        if sid:
            provider_id(sid, "sub")
        if pid:
            provider_id(pid, "pay")
        occurred = data.get("created_at")
        if type(occurred) is not int or occurred < 0:
            raise ValueError()
        if not sid and not pid:
            raise ValueError()
    except (ValueError, TypeError):
        raise ApplicationError(
            "INVALID_WEBHOOK", "Malformed webhook metadata.", 400
        ) from None
    try:
        # Persist first and ACK quickly; the lifespan worker processes the durable inbox.
        await asyncio.wait_for(
            store.rpc(
                "billing_enqueue",
                {
                    "p_id": identifier,
                    "p_hash": hashlib.sha256(raw).hexdigest(),
                    "p_type": event,
                    "p_subscription": sid,
                    "p_payment": pid,
                    "p_occurred": occurred,
                },
            ),
            timeout=4,
        )
    except asyncio.TimeoutError:
        raise ApplicationError(
            "WEBHOOK_QUEUE_UNAVAILABLE",
            "Webhook queue timed out. Delivery may be retried safely.",
            503,
        ) from None
    return {"state": "accepted"}
