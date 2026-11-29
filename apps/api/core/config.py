"""
apps/api/core/config.py

Centralized Pydantic v2 application configuration and environment validation.
Provides dynamic fallback to local storage and SQLite when PostgreSQL/Redis/MinIO
are not running locally.
"""

import os
import json
from pathlib import Path
from typing import List, Optional, Union
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent


class Settings(BaseSettings):
    """Application configuration validated at startup."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General
    PROJECT_NAME: str = "ObjectForge AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    @field_validator("DEBUG", mode="before")
    def parse_debug(cls, v):
        if isinstance(v, str):
            return v.lower() in ("true", "1", "yes", "on", "t", "dev", "development")
        return bool(v)

    # Security & Auth
    SECRET_KEY: str = Field(
        default="objectforge_dev_secret_key_minimum_32_characters_for_jwt_signing_2026",
        description="JWT cryptographic signing secret key",
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+psycopg://objectforge:objectforge_secret@localhost:5432/objectforge_db",
        description="Primary SQLAlchemy database connection URL",
    )
    DATABASE_URL_SQLITE: str = Field(
        default=f"sqlite:///{PROJECT_ROOT / 'objectforge_local.db'}",
        description="Local fallback SQLite URL for unit testing / standalone dev",
    )

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"
    WORKER_CONCURRENCY: int = 2
    WORKER_DEVICE: str = "cpu"
    WORKER_TASK_MEMORY_MB: int = Field(default=2048, ge=256)
    WORKER_RAM_RESERVE_MB: int = Field(default=2048, ge=256)
    MAX_PENDING_JOBS_PER_PROJECT: int = Field(default=8, ge=1)
    CACHE_VERSION: str = "phase13-v1"
    CACHE_REDIS_ENABLED: bool = False
    STORAGE_BACKEND: str = "auto"

    # MinIO / S3 Object Storage
    S3_ENDPOINT: str = "localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_USE_SSL: bool = False
    S3_BUCKET_EVIDENCE: str = "objectforge-evidence"
    S3_BUCKET_ARTIFACTS: str = "objectforge-artifacts"
    STORAGE_LOCAL_FALLBACK_DIR: str = str(PROJECT_ROOT / "artifacts" / "storage")

    # CORS
    CORS_ORIGINS: Union[List[str], str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    @field_validator("CORS_ORIGINS", mode="before")
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except Exception:
                return [i.strip() for i in v.split(",") if i.strip()]
        return v

    def get_effective_db_url(self) -> str:
        """
        Returns active database URL. If running in CI or standalone test mode,
        allows graceful fallback to SQLite.
        """
        # If test mode or explicitly requested
        if os.getenv("TESTING", "").lower() in ["1", "true"]:
            return f"sqlite:///{PROJECT_ROOT / 'test_objectforge.db'}"
        return self.DATABASE_URL


settings = Settings()
