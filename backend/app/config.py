"""Application configuration loaded from environment variables."""

from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """HotelPulse backend configuration."""

    # App
    APP_NAME: str = "HotelPulse"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"   # development | production

    API_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://hotelpulse:hotelpulse@localhost:5432/hotelpulse"
    DATABASE_URL_SYNC: str = "postgresql+psycopg2://hotelpulse:hotelpulse@localhost:5432/hotelpulse"

    # Redis / Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"

    # LLM (for forecast explanations)
    LLM_PROVIDER: str = "openai"
    LLM_API_KEY: Optional[str] = None
    LLM_MODEL: str = "gpt-4o-mini"

    # External APIs — News
    NEWSAPI_KEY: Optional[str] = None
    GNEWS_API_KEY: Optional[str] = None
    THENEWSAPI_KEY: Optional[str] = None

    # External APIs — Trends & Social
    REDDIT_CLIENT_ID: Optional[str] = None
    REDDIT_CLIENT_SECRET: Optional[str] = None
    YOUTUBE_API_KEY: Optional[str] = None

    # External APIs — Sports & Events
    TICKETMASTER_API_KEY: Optional[str] = None

    # External APIs — Festivals & Calendars
    CALENDARIFIC_API_KEY: Optional[str] = None
    DATAGOV_API_KEY: Optional[str] = None
    DRIKPANCHANG_API_KEY: Optional[str] = None

    # External APIs — Uber
    UBER_SERVER_TOKEN: Optional[str] = None

    # Legacy (kept for backwards compat, replaced by Open-Meteo)
    OPENWEATHERMAP_KEY: Optional[str] = None
    TWITTER_BEARER_TOKEN: Optional[str] = None

    # ML Pipeline
    FORECAST_HORIZON_DAYS: int = 30
    MIN_CONFIDENCE_THRESHOLD: float = 0.6
    BASELINE_OCCUPANCY_PCT: float = 65.0
    SURGE_THRESHOLD_PCT: float = 15.0
    LSTM_ENABLED: bool = False

    # Signal ingestion
    MAX_SIGNALS_PER_POLL: int = 500         # hard cap on signals inserted per poll run
    AUTO_POLL_INTERVAL_MINUTES: int = 60    # how often the scheduler polls each source

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
