"""Explicit read-only requests to real Razorpay TEST APIs; never collected by pytest."""

import argparse
import asyncio
import json
from uuid import UUID
from ..config import get_settings
from ..plans import PLANS
from ..errors import ApplicationError
from .provider import RazorpayProvider
from .service import BillingStore, validate_plan, validate_subscription, reconcile


async def check(settings, intent_id=None, subscription_id=None):
    provider = RazorpayProvider(settings)
    spec = {
        "provider_plan_id": settings.razorpay_plus_plan_id,
        "amount": PLANS["plus"]["price_monthly"] * 100,
        "currency": PLANS["currency"],
    }
    validate_plan(await provider.plan(spec["provider_plan_id"]), spec)
    result = {
        "mode": "test",
        "plan_matches": True,
        "amount": spec["amount"],
        "currency": spec["currency"],
        "money_charged_by_this_command": False,
    }
    if intent_id:
        store = BillingStore(settings)
        intent = await store.lookup(intent=intent_id)
        if not intent:
            raise ApplicationError(
                "INTENT_NOT_FOUND", "No such local billing intent.", 404
            )
        sid = subscription_id or intent.get("provider_subscription_id")
        if not sid:
            raise ApplicationError(
                "PROVIDER_ID_REQUIRED",
                "Find the existing subscription in the test dashboard by its resutruth_intent note; supply --subscription. Do not create another subscription.",
                409,
            )
        sub = await provider.subscription(sid)
        validate_subscription(sub, intent, settings)
        if not intent.get("provider_subscription_id"):
            intent = await store.rpc(
                "billing_bind",
                {
                    "p_intent": intent["id"],
                    "p_subscription": sid,
                    "p_plan": intent["provider_plan_id"],
                    "p_key_id": intent["provider_key_id"],
                },
            )
        updated = await reconcile(intent, store, provider, settings)
        result["subscription_status"] = updated["provider_status"]
        result["reconciliation_saved"] = True
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Read-only real Razorpay test plan check; optionally repair an existing billing intent. Does not create subscriptions or charge money."
    )
    parser.add_argument(
        "--test", action="store_true", help="Explicitly permit real TEST API reads."
    )
    parser.add_argument(
        "--intent",
        type=UUID,
        help="Existing local billing intent UUID to reconcile (requires Supabase service key).",
    )
    parser.add_argument(
        "--subscription",
        help="Existing test sub_ ID for an ambiguous prior creation; never creates one.",
    )
    args = parser.parse_args()
    if not args.test:
        parser.error("Pass --test to permit real Razorpay TEST API reads.")
    settings = get_settings()
    if (
        not settings.razorpay_key_id.startswith("rzp_test_")
        or not settings.razorpay_key_secret
        or not settings.razorpay_plus_plan_id
    ):
        parser.error(
            "Set Razorpay TEST key ID, secret and Plus plan ID in backend/.env. Never paste secrets into chat."
        )
    try:
        print(json.dumps(asyncio.run(check(settings, args.intent, args.subscription))))
        return 0
    except ApplicationError as error:
        print(
            json.dumps(
                {
                    "mode": "test",
                    "verified": False,
                    "code": error.code,
                    "message": error.message,
                }
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
