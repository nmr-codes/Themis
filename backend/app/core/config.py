from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_SECRET = "dev-only-secret-change-me-dev-only-secret"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Themis API"
    environment: str = "development"  # development | test | production
    database_url: str = "sqlite:///./themis.db"

    jwt_secret: str = _DEV_SECRET
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    refresh_token_days: int = 14

    # Shared with the Next.js app's .env (PLATFORM_COMMISSION_PERCENT).
    platform_commission_percent: int = Field(default=15, ge=0, le=100)
    cancel_free_hours: int = 2
    start_window_minutes: int = 15
    booking_lead_minutes: int = 30
    booking_horizon_days: int = 90
    dispute_window_days: int = 7

    payment_mode: str = "mock"  # only "mock" is implemented

    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_timeout_seconds: float = 25.0

    cors_origins: str = "http://localhost:3000,http://localhost:3001"
    rate_limit_enabled: bool = True

    seed_demo_data: bool = False
    admin_email: str | None = None
    admin_password: str | None = None

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def openai_enabled(self) -> bool:
        key = (self.openai_api_key or "").strip()
        return bool(key) and "your-openai" not in key and "placeholder" not in key

    def validate_for_runtime(self) -> None:
        if self.is_production:
            if self.jwt_secret == _DEV_SECRET or len(self.jwt_secret) < 32:
                raise RuntimeError("JWT_SECRET must be set to a random value of 32+ characters in production")
            if self.seed_demo_data:
                raise RuntimeError("SEED_DEMO_DATA must not be enabled in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
