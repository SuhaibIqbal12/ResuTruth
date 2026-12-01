import asyncio
import importlib
import json
from uuid import uuid4
from unittest.mock import AsyncMock
import httpx
import pytest
from pydantic import SecretStr, ValidationError
from app.auth import User, authenticate, get_current_user
from app.config import Settings
from app.errors import ApplicationError
from app.usage import get_usage_store, UsageStore, until_disconnect
from app.ai.providers import get_ai_provider, MockProvider
from app.main import app
from test_ai import finding, QUOTE

main = importlib.import_module("app.main")
USER = User(id=uuid4(), email="synthetic@example.test")


def setup_account(store=None):
    store = store or AsyncMock()
    store.reserve.return_value = {"state": "reserved", "lease": str(uuid4())}

    async def finish(user, key, lease, success, result=None):
        return {"state": "complete" if success else "released"}

    store.finish.side_effect = finish
    app.app.dependency_overrides[get_current_user] = lambda: USER
    app.app.dependency_overrides[get_usage_store] = lambda: store
    return store


def upload(client, make_pdf, key=None, data=None):
    return client.post(
        "/api/resumes/analyze",
        files={
            "file": (
                "resume.pdf",
                data if data is not None else make_pdf([["PROJECTS", "- " + QUOTE]]),
                "application/pdf",
            )
        },
        headers={"Idempotency-Key": key or str(uuid4())},
    )


def test_full_verified_success_is_counted_once_and_retry_replays_without_ai(
    client, make_pdf
):
    store = setup_account()
    provider = MockProvider([json.dumps({"findings": [finding()]})])
    app.app.dependency_overrides[get_ai_provider] = lambda: provider
    key = str(uuid4())
    first = upload(client, make_pdf, key)
    assert first.status_code == 200
    assert first.json()["usage"]["counted"] is True
    assert store.finish.await_args.args[3] is True
    store.reserve.return_value = {"state": "replay", "result": first.json()}
    second = upload(client, make_pdf, key)
    assert second.json() == first.json()
    assert len(provider.calls) == 1 and store.finish.await_count == 1


@pytest.mark.parametrize(
    "response",
    [
        None,
        RuntimeError("synthetic provider outage"),
        "{bad json}",
        json.dumps({"findings": []}),
    ],
)
def test_ai_total_failure_or_no_usable_ai_is_not_counted(client, make_pdf, response):
    store = setup_account()
    provider = None if response is None else MockProvider([response, response])
    app.app.dependency_overrides[get_ai_provider] = lambda: provider
    result = upload(client, make_pdf)
    assert result.status_code == 200 and result.json()["usage"]["counted"] is False
    assert store.finish.await_args.args[3] is False


def test_invalid_pdf_releases_slot_without_success(client, make_pdf):
    store = setup_account()
    result = upload(client, make_pdf, data=b"not pdf")
    assert result.status_code == 415
    assert store.finish.await_args.args[3] is False


def test_backend_error_releases_slot(client, make_pdf, monkeypatch):
    store = setup_account()

    async def fail(*args):
        raise RuntimeError("synthetic parser error")

    monkeypatch.setattr(main, "build_analysis", fail)
    response = upload(client, make_pdf)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert store.finish.await_args.args[3] is False


def test_authenticated_calls_require_idempotency_key_before_reserving(client, make_pdf):
    store = setup_account()
    result = client.post(
        "/api/resumes/analyze",
        files={"file": ("resume.pdf", make_pdf([["Text"]]), "application/pdf")},
    )
    assert (
        result.status_code == 422
        and result.json()["error"]["code"] == "IDEMPOTENCY_REQUIRED"
    )
    store.reserve.assert_not_awaited()


def test_missing_auth_setup_fails_closed_and_health_remains_public(client, monkeypatch):
    import app.auth as auth

    app.app.dependency_overrides.pop(get_current_user)
    monkeypatch.setattr(auth, "get_settings", lambda: Settings(_env_file=None))
    assert client.get("/health").status_code == 200
    assert client.get("/api/account").status_code == 503


def test_production_cannot_disable_authentication():
    with pytest.raises(ValidationError):
        Settings(environment="production", auth_required=False, _env_file=None)


@pytest.mark.parametrize("status", [401, 403, 503])
def test_supabase_auth_failures_are_safe(status):
    settings = Settings(
        supabase_url="https://synthetic.supabase.co",
        supabase_publishable_key="public-test",
        _env_file=None,
    )

    def handler(request):
        assert request.headers["authorization"] == "Bearer synthetic-token"
        return httpx.Response(status, json={"message": "private-error-do-not-expose"})

    with pytest.raises(ApplicationError) as exc:
        asyncio.run(
            authenticate("synthetic-token", settings, httpx.MockTransport(handler))
        )
    assert exc.value.status == (401 if status in (401, 403) else 503)
    assert "private-error" not in str(exc.value)


def test_authenticated_identity_is_validated_and_client_plan_claim_ignored():
    settings = Settings(
        supabase_url="https://synthetic.supabase.co",
        supabase_publishable_key="public-test",
        _env_file=None,
    )
    result = asyncio.run(
        authenticate(
            "synthetic-token",
            settings,
            httpx.MockTransport(
                lambda r: httpx.Response(
                    200,
                    json={
                        "id": str(USER.id),
                        "aud": "authenticated",
                        "email": USER.email,
                        "email_confirmed_at": "2026-01-01T00:00:00Z",
                        "app_metadata": {"provider": "google", "providers": ["google"]},
                        "user_metadata": {"plan": "plus"},
                    },
                )
            ),
        )
    )
    assert result == USER and not hasattr(result, "plan")


def test_usage_transport_is_server_only_and_failures_do_not_expose_secrets():
    settings = Settings(
        supabase_url="https://synthetic.supabase.co",
        supabase_service_role_key="private-service-secret",
        _env_file=None,
    )

    def handler(request):
        assert request.headers["apikey"] == "private-service-secret"
        assert str(request.url).endswith("/rest/v1/rpc/resutruth_account")
        return httpx.Response(503, text="private service failure")

    with pytest.raises(ApplicationError) as exc:
        asyncio.run(UsageStore(settings, httpx.MockTransport(handler)).account(USER))
    assert exc.value.status == 503 and "private" not in str(exc.value)


def test_disconnect_cancels_work_before_completion():
    class Request:
        async def is_disconnected(self):
            return True

    async def slow():
        await asyncio.sleep(10)

    async def check():
        with pytest.raises(ApplicationError) as exc:
            await until_disconnect(Request(), slow())
        assert exc.value.code == "ANALYSIS_CANCELLED"

    asyncio.run(check())


def test_unauthenticated_request_never_reserves_or_calls_ai(
    client, make_pdf, monkeypatch
):
    import app.auth as auth

    store = setup_account()
    app.app.dependency_overrides.pop(get_current_user)
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: Settings(
            supabase_url="https://synthetic.supabase.co",
            supabase_publishable_key="public-test",
            supabase_service_role_key="private-test",
            _env_file=None,
        ),
    )
    response = upload(client, make_pdf)
    assert response.status_code == 401
    store.reserve.assert_not_awaited()


def test_server_quota_error_stops_before_ai_analysis(client, make_pdf):
    store = setup_account()
    store.reserve.side_effect = ApplicationError(
        "QUOTA_EXCEEDED", "You've used your 2 free analyses this month.", 429
    )
    provider = MockProvider([])
    app.app.dependency_overrides[get_ai_provider] = lambda: provider
    response = upload(client, make_pdf)
    assert response.status_code == 429 and not provider.calls
    store.finish.assert_not_awaited()


def test_openapi_exposes_bearer_auth_for_protected_endpoints(client):
    schema = client.get("/openapi.json").json()
    assert schema["paths"]["/api/resumes/analyze"]["post"]["security"] == [
        {"HTTPBearer": []}
    ]
    assert "security" not in schema["paths"]["/health"]["get"]


@pytest.mark.parametrize(
    "key", ["sb_secret_synthetic", "eyJsynthetic-legacy-service-role"]
)
def test_modern_and_legacy_supabase_privileged_key_headers(key):
    settings = Settings(
        supabase_url="https://synthetic.supabase.co",
        supabase_service_role_key=key,
        _env_file=None,
    )

    def handler(request):
        assert request.headers["apikey"] == key
        if key.startswith("sb_secret_"):
            assert "authorization" not in request.headers
        else:
            assert request.headers["authorization"] == "Bearer " + key
        return httpx.Response(200, json={"plan": "free", "used": 0, "limit": 2})

    assert (
        asyncio.run(UsageStore(settings, httpx.MockTransport(handler)).account(USER))[
            "used"
        ]
        == 0
    )


@pytest.mark.parametrize(
    "provider,confirmed", [("email", True), ("google", False), ("anonymous", False)]
)
def test_non_google_or_unverified_identity_cannot_obtain_resume_credits(
    provider, confirmed
):
    settings = Settings(
        supabase_url="https://synthetic.supabase.co",
        supabase_publishable_key="public-test",
        _env_file=None,
    )
    data = {
        "id": str(USER.id),
        "aud": "authenticated",
        "email": USER.email,
        "email_confirmed_at": "2026-01-01T00:00:00Z" if confirmed else None,
        "app_metadata": {"provider": provider, "providers": [provider]},
    }
    with pytest.raises(ApplicationError) as error:
        asyncio.run(
            authenticate(
                "synthetic-token",
                settings,
                httpx.MockTransport(lambda request: httpx.Response(200, json=data)),
            )
        )
    assert error.value.status == 401
