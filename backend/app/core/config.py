from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional root .env file."""

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE) if DEFAULT_ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "IntentShield Arena"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    frontend_url: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = "sqlite:///./intent_shield.db"

    @property
    def sqlalchemy_database_url(self) -> str:
        # Hosted PostgreSQL providers may return the legacy postgres:// scheme.
        for scheme in ("postgres://", "postgresql://"):
            if self.database_url.startswith(scheme):
                return "postgresql+pg8000://" + self.database_url[len(scheme):]
        return self.database_url

    intent_hmac_secret: str = Field(
        default="dev-local-only-change-before-deploy-intentguard-hmac-secret",
        min_length=16,
    )
    demo_admin_token: str = ""

    # AI provider settings
    ai_provider: Literal["auto", "gemini", "groq", "fixture"] = "auto"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    ai_timeout_seconds: float = 35.0
    ai_rate_limit_per_minute: int = 30

    # PayPal Sandbox settings (sandbox only)
    paypal_environment: Literal["sandbox"] = "sandbox"
    paypal_client_id: str = ""
    paypal_client_secret: str = ""
    paypal_webhook_id: str = ""
    paypal_return_url: str = "http://localhost:5173/arena?paypal=return"
    paypal_cancel_url: str = "http://localhost:5173/arena?paypal=cancel"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def paypal_base_url(self) -> str:
        # Strictly sandbox-only for hackathon security boundary.
        return "https://api-m.sandbox.paypal.com"

    @property
    def paypal_credentials_configured(self) -> bool:
        return bool(self.paypal_client_id.strip() and self.paypal_client_secret.strip())

    @property
    def effective_ai_provider(self) -> Literal["gemini", "groq", "fixture"]:
        if self.ai_provider == "fixture":
            return "fixture"
        if self.ai_provider == "gemini":
            return "gemini" if self.gemini_api_key.strip() else "fixture"
        if self.ai_provider == "groq":
            return "groq" if self.groq_api_key.strip() else "fixture"
        # auto
        if self.gemini_api_key.strip():
            return "gemini"
        if self.groq_api_key.strip():
            return "groq"
        return "fixture"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
