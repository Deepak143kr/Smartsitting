from __future__ import annotations

import json
from typing import List, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./SmartSitting.db"

    # Server
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    CORS_ORIGINS: List[str] = ["http://localhost:5173"]
    APP_PIN: Optional[str] = None
    APP_PASSWORD: Optional[str] = None
    AUTH_COOKIE_SECURE: bool = False

    # Posture
    POSTURE_WARNING_DURATION_SEC: int = 10
    POSTURE_ALERT_COOLDOWN_SEC: int = 60

    # Eye / Blink
    EAR_THRESHOLD: float = 0.25
    EYE_FATIGUE_LOW_BLINK_RATE: int = 15   # blinks/min — below this is low, potentially dry
    EYE_FATIGUE_HIGH_RISK_BLINK_RATE: int = 8   # blinks/min — below this is high risk

    # Distance
    DISTANCE_WARNING_MAX_CM: float = 55.0
    DISTANCE_TOO_CLOSE_MIN_CM: float = 40.0

    # Session / Breaks
    BREAK_INTERVAL_MIN: int = 45
    ALERT_COOLDOWN_SEC: int = 60

    # Camera
    FRAME_WIDTH: int = 640
    FRAME_HEIGHT: int = 480
    TARGET_FPS: int = 15

    # Persistence
    METRIC_SAVE_INTERVAL_SEC: int = 30

    # Wellness thresholds
    WELLNESS_GOOD_THRESHOLD: int = 80
    WELLNESS_ATTENTION_THRESHOLD: int = 60

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return [origin.strip() for origin in v.split(",")]
        return v

    @field_validator("APP_PIN")
    @classmethod
    def validate_app_pin(cls, value):
        if value and (not value.isascii() or not value.isdecimal() or not 8 <= len(value) <= 12):
            raise ValueError("APP_PIN must contain 8 to 12 digits.")
        return value

    @field_validator("APP_PASSWORD")
    @classmethod
    def validate_legacy_app_password(cls, value):
        if value and len(value) < 20:
            raise ValueError("APP_PASSWORD must contain at least 20 characters.")
        return value


settings = Settings()
