# app/config.py
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    stripe_secret_key: str
    stripe_webhook_secret: str
    stripe_publishable_key: str
    resend_api_key: str
    resend_from: str
    checkout_success_url: str
    checkout_cancel_url: str
    allowed_origins: list[str] = ["http://localhost:3000"]
    app_env: str = "dev"


@lru_cache
def get_settings() -> Settings:
    return Settings()
