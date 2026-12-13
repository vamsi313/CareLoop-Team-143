from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[3] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "CareLoop"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "sqlite:///./careloop.db"

    JWT_SECRET_KEY: str = "dev-only-change-me-in-production-careloop-secret-key-32bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]

    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_FROM: str = "careloop-noreply@university.edu.example"
    SMTP_ENABLED: bool = False

    DATA_RETENTION_MONTHS: int = 12
    PARENT_INVITE_EXPIRY_DAYS: int = 7

    # Feature flags for extended rules (classic ruleset is deterministic default)
    FEATURE_EXTENDED_RULES: bool = False
    FEATURE_PARENT_SIGNAL: bool = False
    FEATURE_BEHAVIOUR_RHYTHM: bool = False
    FEATURE_TEXT_SENTIMENT: bool = False
    FEATURE_BASELINE_DEVIATION: bool = False
    FEATURE_ISOLATION_FOREST: bool = False

    SERVICENOW_MODE: str = "mock"
    SERVICENOW_INSTANCE_URL: str = ""
    SERVICENOW_USERNAME: str = ""
    SERVICENOW_PASSWORD: str = ""

    SEED_DIR: str = str(Path(__file__).resolve().parents[3] / "seed")

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v: object) -> list[str]:
        if isinstance(v, str):
            return [x.strip() for x in v.split(",") if x.strip()]
        if isinstance(v, list):
            return v
        return ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
