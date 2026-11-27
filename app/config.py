"""Configuration settings for Saans Saathi."""
from typing import Optional
import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment or .env file."""

    # Gemini AI configuration
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # Cache configuration (10 minutes = 600 seconds)
    CACHE_TTL_SECONDS: int = 600

    # Rate limiting configurations
    RATE_LIMIT_ADVISORY: str = "20/minute"
    RATE_LIMIT_AQI: str = "30/minute"

    # Environment
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
