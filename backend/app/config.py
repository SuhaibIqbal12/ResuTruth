from functools import lru_cache
from typing import Literal
from pydantic import AnyHttpUrl, SecretStr, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ResuTruth"
    environment: Literal["development", "test", "staging", "production"] = "development"
    cors_origins: list[AnyHttpUrl] = [
        AnyHttpUrl("http://localhost:3000"),
        AnyHttpUrl("http://127.0.0.1:3000"),
        AnyHttpUrl("http://localhost:3001"),
        AnyHttpUrl("http://127.0.0.1:3001"),
    ]
    auth_required: bool = True
    upload_timeout_seconds: float = Field(default=30, ge=1, le=120)
    pdf_worker_memory_mb: int = Field(default=256, ge=128, le=1024)
    pdf_worker_timeout_seconds: float = Field(default=15, ge=1, le=30)
    supabase_url: AnyHttpUrl | None = None
    supabase_publishable_key: SecretStr | None = None
    supabase_service_role_key: SecretStr | None = None

    @model_validator(mode="after")
    def prevent_production_bypass(self):
        if self.environment in {"production", "staging"} and not self.auth_required:
            raise ValueError("AUTH_REQUIRED must be true in production")
        if self.razorpay_enabled:
            if self.environment == "production" or not self.auth_required:
                raise ValueError(
                    "Test billing requires authenticated development/test/staging; production billing is disabled"
                )
            if not self.razorpay_key_id.startswith("rzp_test_"):
                raise ValueError("Only Razorpay rzp_test_ keys are supported")
        for origin in self.cors_origins:
            if (
                origin.username
                or origin.password
                or origin.query
                or origin.fragment
                or origin.path not in (None, "", "/")
                or "*" in origin.host
            ):
                raise ValueError("CORS_ORIGINS must contain exact HTTP(S) origins only")
        if self.environment in {"staging", "production"}:
            if (
                not self.supabase_url
                or not self.supabase_publishable_key
                or not self.supabase_service_role_key
            ):
                raise ValueError(
                    "Hosted environments require Supabase URL and authentication keys"
                )
            if (
                self.supabase_url.scheme != "https"
                or self.supabase_url.username
                or self.supabase_url.password
                or self.supabase_url.query
                or self.supabase_url.fragment
                or self.supabase_url.path not in (None, "", "/")
            ):
                raise ValueError("Hosted Supabase URL must be an HTTPS origin")
            if not self.cors_origins or any(
                o.scheme != "https" or o.host in {"localhost", "127.0.0.1", "::1"}
                for o in self.cors_origins
            ):
                raise ValueError(
                    "Hosted environments require explicit HTTPS frontend CORS origins"
                )
        return self

    razorpay_enabled: bool = False
    razorpay_mode: Literal["test"] = "test"
    razorpay_key_id: str = ""
    razorpay_key_secret: SecretStr | None = None
    razorpay_webhook_secret: SecretStr | None = None
    razorpay_webhook_previous_secret: SecretStr | None = None
    razorpay_plus_plan_id: str = ""
    razorpay_subscription_cycles: int = Field(default=12, ge=1, le=120)

    ai_provider: Literal["groq", "gemini", "mock", "none"] = "groq"
    groq_api_key: SecretStr | None = None
    groq_model: str = Field(
        default="openai/gpt-oss-120b", pattern=r"^[A-Za-z0-9][A-Za-z0-9/._-]{0,119}$"
    )
    groq_max_output_tokens: int = Field(default=4096, ge=512, le=8192)
    ai_max_resume_chars: int = Field(default=18000, ge=1000, le=60000)
    ai_max_jd_chars: int = Field(default=4000, ge=0, le=12000)
    gemini_api_key: SecretStr | None = None
    gemini_model: str = Field(
        default="gemini-3.8-flash", pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$"
    )
    ai_timeout_seconds: float = Field(default=20, gt=0, le=60)
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
