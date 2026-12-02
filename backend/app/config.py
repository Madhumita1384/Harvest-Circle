from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_name: str = "HarvestCircle API"
    environment: str = "development"
    # SQLite for local prototype; set to postgresql+psycopg2://... in production
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'harvestcircle.db').as_posix()}"
    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 12
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # If set, the API also serves the built React app from this folder (single-service deployment)
    static_dir: str = ""

    # Storage: "local" (dev) or "s3" (any S3-compatible bucket, e.g. AWS S3 / Cloudflare R2)
    storage_backend: str = "local"
    upload_dir: str = str(BACKEND_DIR / "uploads")
    max_upload_mb: int = 5
    s3_bucket: str = ""
    s3_endpoint_url: str = ""
    s3_public_base_url: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""

    # Notification channel: "console" logs SMS/email to the notification outbox; "twilio"/"smtp" need credentials
    notification_channel: str = "console"

    # Business rules
    default_search_radius_km: float = 25.0
    max_search_radius_km: float = 100.0
    agent_search_radius_km: float = 30.0
    offer_default_validity_hours: int = 12
    farmer_confirm_window_minutes: int = 120
    listing_hold_minutes: int = 120
    unanswered_request_alert_hours: int = 3
    otp_max_attempts: int = 5
    delivery_fee_base: float = 25.0
    delivery_fee_per_km: float = 4.0
    platform_commission_pct: float = 3.0

    # Ranking weights (configurable; shown to users)
    rank_w_price: float = 0.35
    rank_w_distance: float = 0.20
    rank_w_quantity: float = 0.15
    rank_w_time: float = 0.10
    rank_w_reliability: float = 0.15
    rank_w_smallholder: float = 0.05

    # Deep learning model
    model_dir: str = str(PROJECT_DIR / "ml" / "artifacts")

    background_sweep_seconds: int = 60

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    # Some hosts (e.g. Render, Heroku) give "postgres://..." which SQLAlchemy does not accept
    if s.database_url.startswith("postgres://"):
        s.database_url = "postgresql+psycopg2://" + s.database_url[len("postgres://"):]
    elif s.database_url.startswith("postgresql://"):
        s.database_url = "postgresql+psycopg2://" + s.database_url[len("postgresql://"):]
    if s.environment == "production" and (s.jwt_secret == "dev-only-change-me" or len(s.jwt_secret) < 32):
        raise RuntimeError("Set a strong JWT_SECRET (>= 32 chars) before running in production")
    return s


settings = get_settings()
