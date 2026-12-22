from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven application configuration with safe defaults."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # General
    app_name: str = "Smart Notice Tracker"
    app_env: str = "development"
    app_debug: bool = False
    public_base_url: str = "http://localhost:8000"
    website_base_url: str = "http://localhost:5174"
    admin_base_url: str = "http://localhost:5173"
    support_email: str = "support@example.org"
    allowed_origins: str = "http://localhost:5173,http://localhost:5174,http://localhost:3000"

    # Security & Admin
    secret_key: str = Field(default="dev-insecure-change-me-in-production")
    admin_api_key: str = Field(default="dev-admin-key-change-me")
    allow_private_network_fetch: bool = False

    # Database (defaults to local SQLite file if DATABASE_URL is unset for dev convenience)
    database_url: str = "sqlite+pysqlite:///./smart_notice_tracker.db"

    # Redis & Worker
    redis_url: str = "redis://localhost:6379/0"
    worker_mode: str = "local_scheduler"  # local_scheduler | redis_worker | manual
    embedded_scheduler: bool = False  # Opt-in for free single-service deployments without separate worker
    embedded_scheduler_interval_seconds: int = 120
    worker_concurrency: int = 4
    default_check_interval_minutes: int = 120
    min_check_interval_minutes: int = 30
    max_check_interval_minutes: int = 1440
    source_request_timeout_seconds: int = 20
    source_max_retries: int = 3
    source_rate_limit_seconds: float = 2.0
    respect_robots_txt: bool = True
    enable_playwright_rendering: bool = False
    storage_dir: str = "./storage"
    monitor_user_agent: str = (
        "SmartNoticeTracker/1.0 (+https://example.org/bot; public-notice-monitor)"
    )

    # AI Layer (provider-independent)
    ai_provider: str = "disabled"  # disabled | openai_compatible | gemini | ollama
    ai_model: str = "gemini-2.0-flash"
    ai_api_key: str = ""
    ai_base_url: str = ""
    ai_max_input_chars: int = 18000
    ai_timeout_seconds: int = 30
    ai_estimated_cost_per_1k_input_usd: float = 0.0001
    ai_estimated_cost_per_1k_output_usd: float = 0.0004
    ai_monthly_budget_usd: float = 10.0

    # OCR
    enable_ocr: bool = True
    ocr_languages: str = "eng+hin"
    tesseract_cmd: str = "tesseract"

    # Push Notifications (FCM HTTP v1)
    fcm_enabled: bool = False
    fcm_project_id: str = ""
    fcm_service_account_json_path: str = ""

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        path = Path(self.storage_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
