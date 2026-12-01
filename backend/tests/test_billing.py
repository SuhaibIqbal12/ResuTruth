import asyncio
import copy
import hashlib
import hmac
import json
import time
from uuid import uuid4
from unittest.mock import AsyncMock
import httpx
import pytest
from pydantic import ValidationError
from app.main import app
from app.auth import User, get_current_user
from app.config import Settings
from app.billing import routes, service
from app.billing.provider import RazorpayProvider, verify_signature, ProviderError
from app.billing.service import (
    get_billing_store,
    get_razorpay_provider,
    payment_proof,
    reconcile,
    process_next,
    validate_plan,
)
from app.errors import ApplicationError

UID = uuid4()
IID = str(uuid4())
START = int(time.time()) - 60
END = START + 30 * 86400
SETTINGS = Settings(
    _env_file=None,
    environment="test",
    razorpay_enabled=True,
    razorpay_key_id="rzp_test_synthetic",
    razorpay_key_secret="api-test-secret",
    razorpay_webhook_secret="hook-test-secret",
    razorpay_plus_plan_id="plan_demo",
    supabase_url="https://synthetic.supabase.co",
    supabase_publishable_key="public-test",
    supabase_service_role_key="private-test",
)
INTENT = {
    "id": IID,
    "user_id": str(UID),
    "provider_plan_id": "plan_demo",
    "provider_key_id": "rzp_test_synthetic",
    "provider_subscription_id": "sub_demo",
    "state": "ready",
    "mode": "test",
    "amount": 5900,
    "currency": "INR",
    "cycles": 12,
    "provider_status": "created",
    "cancel_state": "none",
}
PLAN = {
    "id": "plan_demo",
    "period": "monthly",
    "interval": 1,
    "item": {"amount": 5900, "currency": "INR"},
}
SUB = {
    "id": "sub_demo",
    "plan_id": "plan_demo",
    "quantity": 1,
    "total_count": 12,
    "notes": {"resutruth_intent": IID},
    "status": "active",
    "current_start": START,
    "current_end": END,
}
PAY = {
    "id": "pay_demo",
    "status": "captured",
    "captured": True,
    "amount": 5900,
    "currency": "INR",
    "invoice_id": "inv_demo",
    "order_id": "order_demo",
    "amount_refunded": 0,
}
INV = {
    "id": "inv_demo",
    "subscription_id": "sub_demo",
    "payment_id": "pay_demo",
    "order_id": "order_demo",
    "amount": 5900,
    "currency": "INR",
    "amount_paid": 5900,
    "amount_due": 0,
    "status": "paid",
    "billing_start": START,
    "billing_end": END,
}


def signature(body, secret="hook-test-secret"):
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def setup(monkeypatch):
    monkeypatch.setattr(routes, "get_settings", lambda: SETTINGS)
    monkeypatch.setattr(service, "get_settings", lambda: SETTINGS)
    store = AsyncMock()
    store.owned.return_value = copy.deepcopy(INTENT)
    store.lookup.return_value = copy.deepcopy(INTENT)
    calls = []

    async def rpc(name, params):
        calls.append((name, params))
        if name == "billing_begin":
            return {
                "action": "create",
                "intent": {
                    **INTENT,
                    "provider_subscription_id": None,
                    "state": "creating",
                },
            }
        if name == "billing_bind":
            return copy.deepcopy(INTENT)
        if name == "billing_cancel_begin":
            return {"action": "cancel", "intent": copy.deepcopy(INTENT)}
        if name == "billing_sync_begin":
            return 1
        return {"state": "applied"}

    store.rpc.side_effect = rpc
    provider = AsyncMock()
    provider.plan.return_value = copy.deepcopy(PLAN)
    provider.subscription.return_value = copy.deepcopy(SUB)
    provider.payment.return_value = copy.deepcopy(PAY)
    provider.invoice.return_value = copy.deepcopy(INV)
    provider.invoices.return_value = {"items": [copy.deepcopy(INV)]}
    provider.create.return_value = copy.deepcopy(SUB)
    provider.cancel.return_value = {**SUB, "status": "cancelled"}
    app.app.dependency_overrides[get_current_user] = lambda: User(
        id=UID, email="test@example.test"
    )
    app.app.dependency_overrides[get_billing_store] = lambda: store
    app.app.dependency_overrides[get_razorpay_provider] = lambda: provider
    return store, provider, calls


def test_live_keys_and_production_test_billing_are_blocked():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            razorpay_enabled=True,
            razorpay_key_id="rzp_live_not_allowed",
        )
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="production",
            razorpay_enabled=True,
            razorpay_key_id="rzp_test_demo",
        )
    with pytest.raises(ValidationError):
        Settings(_env_file=None, razorpay_mode="live")
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            auth_required=False,
            razorpay_enabled=True,
            razorpay_key_id="rzp_test_demo",
        )


def test_test_checkout_returns_only_public_identifiers(client, monkeypatch):
    store, provider, calls = setup(monkeypatch)
    result = client.post(
        "/api/billing/subscriptions", json={"request_id": str(uuid4())}
    )
    assert result.status_code == 200 and result.json()["mode"] == "test"
    assert result.json()["amount"] == 5900 and result.json()["key_id"].startswith(
        "rzp_test_"
    )
    assert (
        "api-test-secret" not in result.text and "hook-test-secret" not in result.text
    )
    assert provider.create.await_count == 1
    assert any(name == "billing_bind" for name, _ in calls)


def test_ambiguous_creation_is_not_repeated(client, monkeypatch):
    store, provider, _ = setup(monkeypatch)
    store.rpc.side_effect = None
    store.rpc.return_value = {
        "action": "reuse",
        "intent": {**INTENT, "provider_subscription_id": None, "state": "creating"},
    }
    result = client.post(
        "/api/billing/subscriptions", json={"request_id": str(uuid4())}
    )
    assert result.status_code == 409 and "UNCERTAIN" in result.json()["error"]["code"]
    provider.create.assert_not_awaited()


@pytest.mark.parametrize("field,value", [("amount", 5800), ("currency", "USD")])
def test_wrong_plan_price_is_rejected_before_remote_creation(
    client, monkeypatch, field, value
):
    _, provider, _ = setup(monkeypatch)
    provider.plan.return_value["item"][field] = value
    result = client.post(
        "/api/billing/subscriptions", json={"request_id": str(uuid4())}
    )
    assert result.status_code == 409
    provider.create.assert_not_awaited()


def test_checkout_signature_and_provider_invoice_both_required(client, monkeypatch):
    _, provider, calls = setup(monkeypatch)
    body = {
        "intent_id": IID,
        "razorpay_payment_id": "pay_demo",
        "razorpay_subscription_id": "sub_demo",
        "razorpay_signature": signature(b"pay_demo|sub_demo", "api-test-secret"),
    }
    result = client.post("/api/billing/verify", json=body)
    assert result.status_code == 200
    apply = next(params for name, params in calls if name == "billing_apply")
    assert apply["p_proofs"][0]["payment_id"] == "pay_demo"
    assert apply["p_proofs"][0]["amount"] == 5900
    assert apply["p_proofs"][0]["start"] and apply["p_proofs"][0]["end"]


@pytest.mark.parametrize(
    "changes",
    [{"razorpay_signature": "0" * 64}, {"razorpay_subscription_id": "sub_foreign"}],
)
def test_forged_or_foreign_checkout_signature_never_grants(
    client, monkeypatch, changes
):
    _, provider, calls = setup(monkeypatch)
    body = {
        "intent_id": IID,
        "razorpay_payment_id": "pay_demo",
        "razorpay_subscription_id": "sub_demo",
        "razorpay_signature": signature(b"pay_demo|sub_demo", "api-test-secret"),
        **changes,
    }
    assert client.post("/api/billing/verify", json=body).status_code == 400
    provider.payment.assert_not_awaited()
    assert not any(n == "billing_apply" for n, _ in calls)


def test_foreign_user_intent_is_rejected_before_signature_or_provider(
    client, monkeypatch
):
    store, provider, _ = setup(monkeypatch)
    store.owned.side_effect = ApplicationError(
        "SUBSCRIPTION_NOT_FOUND", "Not your subscription.", 404
    )
    result = client.post(
        "/api/billing/verify",
        json={
            "intent_id": IID,
            "razorpay_payment_id": "pay_demo",
            "razorpay_subscription_id": "sub_demo",
            "razorpay_signature": "0" * 64,
        },
    )
    assert result.status_code == 404
    provider.payment.assert_not_awaited()


@pytest.mark.parametrize(
    "payment,invoice",
    [
        (
            {**PAY, "status": "authorized", "captured": False},
            {**INV, "status": "issued", "payment_id": None},
        ),
        (
            {**PAY, "status": "failed", "captured": False},
            {**INV, "status": "issued", "payment_id": None},
        ),
    ],
)
def test_authorization_or_failed_payment_is_not_a_paid_period(payment, invoice):
    assert payment_proof(payment, invoice, INTENT) == (None, None)


@pytest.mark.parametrize(
    "change", [{"amount": 1}, {"currency": "USD"}, {"order_id": "order_foreign"}]
)
def test_bad_captured_payment_evidence_rejected(change):
    with pytest.raises(ApplicationError):
        payment_proof({**PAY, **change}, INV, INTENT)


def test_foreign_invoice_and_invalid_billing_period_rejected():
    with pytest.raises(ApplicationError):
        payment_proof(PAY, {**INV, "subscription_id": "sub_other"}, INTENT)
    with pytest.raises(ApplicationError):
        payment_proof(PAY, {**INV, "billing_end": START}, INTENT)


def test_mandate_without_invoice_does_not_activate_plus(client, monkeypatch):
    _, provider, calls = setup(monkeypatch)
    provider.payment.return_value = {
        **PAY,
        "invoice_id": None,
        "amount": 100,
        "status": "authorized",
        "captured": False,
    }
    result = client.post(
        "/api/billing/verify",
        json={
            "intent_id": IID,
            "razorpay_payment_id": "pay_demo",
            "razorpay_subscription_id": "sub_demo",
            "razorpay_signature": signature(b"pay_demo|sub_demo", "api-test-secret"),
        },
    )
    assert result.status_code == 200
    assert next(p for n, p in calls if n == "billing_apply")["p_proofs"] == []


def test_raw_webhook_signature_is_checked_and_only_sanitized_metadata_queued(
    client, monkeypatch
):
    _, provider, calls = setup(monkeypatch)
    raw = json.dumps(
        {
            "event": "subscription.charged",
            "created_at": START,
            "payload": {
                "subscription": {"entity": SUB},
                "payment": {
                    "entity": {**PAY, "card": {"number": "never-store-card-data"}}
                },
            },
        },
        indent=2,
    ).encode()
    headers = {
        "x-razorpay-event-id": "evt_demo",
        "x-razorpay-signature": signature(raw),
        "Content-Type": "application/json",
    }
    result = client.post("/api/billing/webhook", content=raw, headers=headers)
    assert result.status_code == 200
    metadata = next(p for n, p in calls if n == "billing_enqueue")
    assert (
        metadata["p_subscription"] == "sub_demo" and metadata["p_payment"] == "pay_demo"
    )
    assert "never-store-card-data" not in json.dumps(metadata)
    assert metadata["p_hash"] == hashlib.sha256(raw).hexdigest()
    provider.subscription.assert_not_awaited()  # ACK is not delayed by provider network calls.
    assert (
        client.post(
            "/api/billing/webhook", content=raw + b" ", headers=headers
        ).status_code
        == 400
    )


def test_bad_webhook_is_rejected_without_queue_write(client, monkeypatch):
    _, _, calls = setup(monkeypatch)
    assert (
        client.post(
            "/api/billing/webhook",
            content=b"{}",
            headers={"x-razorpay-signature": "0" * 64},
        ).status_code
        == 400
    )
    assert not any(n == "billing_enqueue" for n, _ in calls)


def test_webhook_secret_rotation_accepts_previous_secret(client, monkeypatch):
    setup(monkeypatch)
    rotated = SETTINGS.model_copy(
        update={
            "razorpay_webhook_previous_secret": __import__("pydantic").SecretStr(
                "old-test-secret"
            )
        }
    )
    monkeypatch.setattr(routes, "get_settings", lambda: rotated)
    raw = json.dumps(
        {
            "event": "subscription.pending",
            "created_at": START,
            "payload": {"subscription": {"entity": SUB}},
        }
    ).encode()
    assert (
        client.post(
            "/api/billing/webhook",
            content=raw,
            headers={
                "x-razorpay-event-id": "evt_old",
                "x-razorpay-signature": signature(raw, "old-test-secret"),
            },
        ).status_code
        == 200
    )


def test_cancellation_acknowledgement_is_persisted_and_repeat_is_idempotent(
    client, monkeypatch
):
    store, provider, calls = setup(monkeypatch)
    store.owned.return_value = {**INTENT, "provider_status": "active"}
    result = client.post("/api/billing/cancel", json={"intent_id": IID})
    assert result.status_code == 200
    provider.cancel.assert_awaited_once_with("sub_demo", True)
    assert [p["p_state"] for n, p in calls if n == "billing_cancel_state"] == [
        "scheduled"
    ]
    store.owned.return_value = {**INTENT, "cancel_state": "scheduled"}
    assert (
        client.post("/api/billing/cancel", json={"intent_id": IID}).status_code == 200
    )
    assert provider.cancel.await_count == 1


def test_failed_cancellation_is_not_reported_as_scheduled(client, monkeypatch):
    _, provider, calls = setup(monkeypatch)
    provider.cancel.side_effect = ProviderError()
    result = client.post("/api/billing/cancel", json={"intent_id": IID})
    assert result.status_code == 503
    assert not any(
        n == "billing_cancel_state" and p["p_state"] == "scheduled" for n, p in calls
    )


@pytest.mark.parametrize("status", [401, 429, 500])
def test_provider_transport_uses_test_keys_and_no_retries(status):
    calls = []

    def handler(request):
        calls.append(request)
        assert request.headers["authorization"].startswith("Basic ")
        assert str(request.url) == "https://api.razorpay.com/v1/subscriptions"
        return httpx.Response(
            status, json={"error": {"description": "private-do-not-expose"}}
        )

    with pytest.raises(ProviderError) as error:
        asyncio.run(
            RazorpayProvider(SETTINGS, httpx.MockTransport(handler)).create(INTENT)
        )
    assert len(calls) == 1 and "private-do-not-expose" not in str(error.value)


def test_provider_timeout_never_repeats_creation():
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ReadTimeout("test timeout")

    with pytest.raises(ProviderError):
        asyncio.run(
            RazorpayProvider(SETTINGS, httpx.MockTransport(handler)).create(INTENT)
        )
    assert len(calls) == 1


def test_paid_period_reconciliation_and_refund_detection(monkeypatch):
    store, provider, calls = setup(monkeypatch)
    asyncio.run(reconcile(INTENT, store, provider, SETTINGS))
    assert next(p for n, p in calls if n == "billing_apply")["p_proofs"]
    proof, revoked = payment_proof({**PAY, "amount_refunded": 5900}, INV, INTENT)
    assert proof is None and revoked == "pay_demo"


def test_pending_event_fetches_latest_provider_state_not_stale_event_order(monkeypatch):
    store, provider, calls = setup(monkeypatch)
    event = {
        "event_id": "evt_pending",
        "event_type": "subscription.pending",
        "subscription_id": "sub_demo",
        "payment_id": None,
        "lease": str(uuid4()),
    }

    async def rpc(name, params):
        calls.append((name, params))
        return (
            event
            if name == "billing_claim"
            else 2 if name == "billing_sync_begin" else {"state": "applied"}
        )

    store.rpc.side_effect = rpc
    provider.subscription.return_value = {**SUB, "status": "cancelled"}
    assert asyncio.run(process_next(store, provider, SETTINGS))
    assert next(p for n, p in calls if n == "billing_apply")["p_status"] == "cancelled"
    assert next(p for n, p in calls if n == "billing_event_finish")["p_state"] == "done"


def test_manual_check_requires_explicit_test_flag(monkeypatch):
    from app.billing.manual_check import main

    monkeypatch.setattr("sys.argv", ["manual_check"])
    with pytest.raises(SystemExit):
        main()


def test_manual_check_plan_reads_are_mocked_and_do_not_create_money_flows(monkeypatch):
    import app.billing.manual_check as manual

    provider = AsyncMock()
    provider.plan.return_value = copy.deepcopy(PLAN)
    monkeypatch.setattr(manual, "RazorpayProvider", lambda settings: provider)
    result = asyncio.run(manual.check(SETTINGS))
    assert result["mode"] == "test" and result["plan_matches"]
    assert result["money_charged_by_this_command"] is False
    provider.create.assert_not_awaited()


@pytest.mark.parametrize("definitive", [True, False])
def test_only_definitive_rejection_releases_subscription_creation(
    client, monkeypatch, definitive
):
    _, provider, calls = setup(monkeypatch)
    provider.create.side_effect = ProviderError(definitive=definitive)
    result = client.post(
        "/api/billing/subscriptions", json={"request_id": str(uuid4())}
    )
    assert result.status_code == 503
    assert any(n == "billing_create_failed" for n, _ in calls) == definitive


def test_refund_only_webhook_extracts_payment_identifier(client, monkeypatch):
    _, _, calls = setup(monkeypatch)
    raw = json.dumps(
        {
            "event": "refund.processed",
            "created_at": START,
            "payload": {
                "refund": {
                    "entity": {
                        "id": "rfnd_demo",
                        "payment_id": "pay_demo",
                        "status": "processed",
                    }
                }
            },
        }
    ).encode()
    result = client.post(
        "/api/billing/webhook",
        content=raw,
        headers={
            "x-razorpay-event-id": "evt_refund",
            "x-razorpay-signature": signature(raw),
        },
    )
    assert result.status_code == 200
    assert (
        next(p for n, p in calls if n == "billing_enqueue")["p_payment"] == "pay_demo"
    )


def test_signed_processed_refund_revokes_even_if_payment_snapshot_is_delayed(
    monkeypatch,
):
    store, provider, calls = setup(monkeypatch)
    asyncio.run(
        reconcile(
            INTENT, store, provider, SETTINGS, payment_id="pay_demo", refund_event=True
        )
    )
    applied = next(p for n, p in calls if n == "billing_apply")
    assert applied["p_proofs"] == [] and applied["p_revoked"] == ["pay_demo"]


def test_duplicate_pending_cancellation_does_not_call_provider_again(
    client, monkeypatch
):
    store, provider, calls = setup(monkeypatch)

    async def rpc(name, params):
        calls.append((name, params))
        if name == "billing_cancel_begin":
            return {
                "action": "existing",
                "intent": {**INTENT, "cancel_state": "requesting"},
            }
        return {"state": "applied"}

    store.rpc.side_effect = rpc
    assert (
        client.post("/api/billing/cancel", json={"intent_id": IID}).status_code == 409
    )
    provider.cancel.assert_not_awaited()
