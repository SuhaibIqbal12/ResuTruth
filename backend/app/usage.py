"""Durable, atomic PostgreSQL quota reservations through service-only Supabase RPCs."""

import asyncio
from uuid import UUID
import httpx
from .config import get_settings
from .errors import ApplicationError
from .plans import FREE_LIMIT, PLUS_LIMIT
from .history.models import summarize
from .privacy import minimized_retry_result


class UsageStore:
    def __init__(self, settings=None, transport=None):
        self.settings = settings or get_settings()
        self.transport = transport

    async def rpc(self, function, params):
        key = self.settings.supabase_service_role_key
        if not key or not self.settings.supabase_url:
            raise ApplicationError(
                "USAGE_NOT_CONFIGURED",
                "Usage tracking is not configured. No analysis was charged.",
                503,
            )
        secret = key.get_secret_value()
        headers = {"apikey": secret}
        # Modern sb_secret_ keys are not JWTs; legacy service_role JWTs use Bearer.
        if not secret.startswith("sb_secret_"):
            headers["Authorization"] = "Bearer " + secret
        try:
            async with httpx.AsyncClient(
                timeout=12, transport=self.transport
            ) as client:
                response = await client.post(
                    str(self.settings.supabase_url).rstrip("/")
                    + "/rest/v1/rpc/"
                    + function,
                    headers=headers,
                    json=params,
                )
            response.raise_for_status()
            if not response.content and function in {
                "resutruth_history_delete",
                "resutruth_purge_retry_cache",
            }:
                return None
            return response.json()
        except Exception:
            raise ApplicationError(
                "USAGE_UNAVAILABLE",
                "Cannot verify your usage right now. Retry the same analysis; it will not be charged twice.",
                503,
            ) from None

    async def account(self, user):
        return await self.rpc(
            "resutruth_account",
            {
                "p_user": str(user.id),
                "p_email": user.email,
                "p_free_limit": FREE_LIMIT,
                "p_plus_limit": PLUS_LIMIT,
            },
        )

    async def reserve(self, user, key, digest):
        result = await self.rpc(
            "resutruth_reserve",
            {
                "p_user": str(user.id),
                "p_key": str(key),
                "p_digest": digest,
                "p_free_limit": FREE_LIMIT,
                "p_plus_limit": PLUS_LIMIT,
            },
        )
        code = result["state"]
        if code == "rate_limit":
            raise ApplicationError(
                "ANALYSIS_RATE_LIMIT",
                "Too many analysis attempts. Wait up to 10 minutes and retry. No analysis credit was used.",
                429,
            )
        if code == "limit":
            message = f"You've used your {result['limit']} {'free' if result['plan'] == 'free' else 'Plus'} analyses this month."
            raise ApplicationError("QUOTA_EXCEEDED", message, 429)
        if code in ("busy", "conflict", "expired"):
            messages = {
                "busy": "This analysis is already processing. Wait before retrying.",
                "conflict": "This analysis ID belongs to different input. Start a new analysis.",
                "expired": "This analysis already completed and was counted once. Its temporary retry result expired; a retry will not consume another credit.",
            }
            raise ApplicationError(
                (
                    "ANALYSIS_ALREADY_COMPLETED"
                    if code == "expired"
                    else "ANALYSIS_" + code.upper()
                ),
                messages[code],
                409,
            )
        return result

    async def finish(self, user, key, lease, success, result=None):
        summary = summarize(result) if result is not None else None
        cached = (
            minimized_retry_result(result) if success and result is not None else None
        )
        return await self.rpc(
            "resutruth_finish_with_history",
            {
                "p_user": str(user.id),
                "p_key": str(key),
                "p_lease": str(lease),
                "p_success": success,
                "p_result": cached,
                "p_summary": summary,
            },
        )


def get_usage_store():
    return UsageStore()


async def until_disconnect(request, awaitable):
    """Cancel AI processing on browser disconnect before committing a successful use."""
    stop = asyncio.Event()

    async def disconnected():
        while not stop.is_set():
            if await request.is_disconnected():
                return
            await asyncio.sleep(0.2)

    work = asyncio.create_task(awaitable)
    monitor = asyncio.create_task(disconnected())
    try:
        done, _ = await asyncio.wait(
            (work, monitor), return_when=asyncio.FIRST_COMPLETED
        )
        if monitor in done:
            raise ApplicationError(
                "ANALYSIS_CANCELLED", "Analysis cancelled. No usage was consumed.", 499
            )
        return await work
    finally:
        stop.set()
        for task in (work, monitor):
            if not task.done():
                task.cancel()
        await asyncio.gather(work, monitor, return_exceptions=True)
