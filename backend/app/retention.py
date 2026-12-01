"""Best-effort in-process cleanup plus required database cron (see privacy docs)."""

import asyncio
import logging
from .config import get_settings
from .usage import UsageStore


async def retention_loop():
    settings = get_settings()
    if (
        settings.environment == "test"
        or not settings.supabase_url
        or not settings.supabase_service_role_key
    ):
        return
    while True:
        try:
            await UsageStore(settings).rpc("resutruth_purge_retry_cache", {})
        except Exception:
            logging.getLogger(__name__).warning(
                "Temporary retry cleanup unavailable; check database maintenance"
            )
        await asyncio.sleep(60)
