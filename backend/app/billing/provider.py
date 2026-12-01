"""Official Razorpay REST transport; keys and raw payment data stay server-side."""

import hashlib
import hmac
import re
import httpx
from ..errors import ApplicationError


class ProviderError(ApplicationError):
    def __init__(
        self, code="PAYMENT_PROVIDER_UNAVAILABLE", status=503, definitive=False
    ):
        self.definitive = definitive
        super().__init__(
            code,
            "Razorpay test billing could not be verified. Do not repeat a purchase; check billing status first.",
            status,
        )


def verify_signature(message: bytes, received: str, secret: str) -> bool:
    return bool(
        re.fullmatch(r"[0-9a-fA-F]{64}", received or "")
    ) and hmac.compare_digest(
        hmac.new(secret.encode(), message, hashlib.sha256).hexdigest(), received.lower()
    )


def provider_id(value: str, prefix: str) -> str:
    if not re.fullmatch(prefix + r"_[A-Za-z0-9]{1,80}", value or ""):
        raise ApplicationError(
            "INVALID_PAYMENT_ID", "Invalid payment provider identifier.", 422
        )
    return value


class RazorpayProvider:
    def __init__(self, settings, transport=None):
        if not settings.razorpay_key_id.startswith("rzp_test_"):
            raise ProviderError("TEST_KEYS_REQUIRED")
        self.settings, self.transport = settings, transport

    async def request(self, method, path, *, data=None, params=None):
        try:
            async with httpx.AsyncClient(
                timeout=15, transport=self.transport
            ) as client:
                # No automatic POST retries: subscription creation is not assumed idempotent.
                async with client.stream(
                    method,
                    "https://api.razorpay.com/v1" + path,
                    auth=(
                        self.settings.razorpay_key_id,
                        self.settings.razorpay_key_secret.get_secret_value(),
                    ),
                    json=data,
                    params=params,
                ) as response:
                    if response.status_code >= 400:
                        raise ProviderError(
                            (
                                "RAZORPAY_AUTH_FAILED"
                                if response.status_code in (401, 403)
                                else "PAYMENT_PROVIDER_UNAVAILABLE"
                            ),
                            definitive=400 <= response.status_code < 500,
                        )
                    raw = bytearray()
                    async for part in response.aiter_bytes():
                        raw.extend(part)
                        if len(raw) > 1024 * 1024:
                            raise ProviderError()
            import json

            body = json.loads(raw)
            if not isinstance(body, dict):
                raise ProviderError()
            return body
        except ProviderError:
            raise
        except Exception:
            raise ProviderError() from None

    async def plan(self, identifier):
        return await self.request("GET", "/plans/" + provider_id(identifier, "plan"))

    async def subscription(self, identifier):
        return await self.request(
            "GET", "/subscriptions/" + provider_id(identifier, "sub")
        )

    async def payment(self, identifier):
        return await self.request("GET", "/payments/" + provider_id(identifier, "pay"))

    async def invoice(self, identifier):
        return await self.request("GET", "/invoices/" + provider_id(identifier, "inv"))

    async def invoices(self, identifier, skip=0):
        return await self.request(
            "GET",
            "/invoices",
            params={
                "subscription_id": provider_id(identifier, "sub"),
                "count": 100,
                "skip": skip,
            },
        )

    async def create(self, intent):
        return await self.request(
            "POST",
            "/subscriptions",
            data={
                "plan_id": intent["provider_plan_id"],
                "total_count": intent["cycles"],
                "quantity": 1,
                "customer_notify": True,
                "notes": {"resutruth_intent": intent["id"]},
            },
        )

    async def cancel(self, identifier, cycle_end):
        return await self.request(
            "POST",
            "/subscriptions/" + provider_id(identifier, "sub") + "/cancel",
            data={"cancel_at_cycle_end": 1 if cycle_end else 0},
        )
