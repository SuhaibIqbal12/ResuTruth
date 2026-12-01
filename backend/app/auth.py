"""Validate bearer tokens with Supabase Auth; never trust client user IDs or plans."""

from uuid import UUID
import httpx
from fastapi import Request, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from .config import get_settings
from .errors import ApplicationError


class User(BaseModel):
    id: UUID
    email: str | None = None


async def authenticate(token: str, settings, transport=None) -> User:
    try:
        async with httpx.AsyncClient(timeout=10, transport=transport) as client:
            response = await client.get(
                str(settings.supabase_url).rstrip("/") + "/auth/v1/user",
                headers={
                    "apikey": settings.supabase_publishable_key.get_secret_value(),
                    "Authorization": "Bearer " + token,
                },
            )
        if response.status_code in (401, 403):
            raise ApplicationError(
                "AUTHENTICATION_REQUIRED",
                "Your session expired. Please sign in again.",
                401,
            )
        response.raise_for_status()
        data = response.json()
        if data.get("is_anonymous") or data.get("aud") != "authenticated":
            raise ApplicationError(
                "AUTHENTICATION_REQUIRED",
                "Sign in with a verified account to analyze your resume.",
                401,
            )
        metadata = data.get("app_metadata") or {}
        providers = metadata.get("providers") or []
        google = metadata.get("provider") == "google" or (
            isinstance(providers, list) and "google" in providers
        )
        # This MVP advertises Google only. Frontend UI restrictions are not an auth policy.
        if not google or not data.get("email") or not data.get("email_confirmed_at"):
            raise ApplicationError(
                "AUTHENTICATION_REQUIRED",
                "Sign in with your verified Google account to use ResuTruth.",
                401,
            )
        return User(id=data["id"], email=data.get("email"))
    except ApplicationError:
        raise
    except Exception:
        raise ApplicationError(
            "AUTH_UNAVAILABLE",
            "Sign-in verification is temporarily unavailable. No analysis was charged.",
            503,
        ) from None


bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)
) -> User | None:
    settings = get_settings()
    if not settings.auth_required:
        return None  # Explicit development-only unmetered mode; never production.
    if (
        not settings.supabase_url
        or not settings.supabase_publishable_key
        or not settings.supabase_service_role_key
    ):
        raise ApplicationError(
            "AUTH_NOT_CONFIGURED",
            "Supabase sign-in and usage tracking need configuration. No analysis was charged.",
            503,
        )
    token = credentials.credentials if credentials else ""
    if not 1 <= len(token) <= 8192:
        raise ApplicationError(
            "AUTHENTICATION_REQUIRED",
            "Sign in to use your monthly resume analyses.",
            401,
        )
    return await authenticate(token, settings)
