from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "TraceLens AI"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # LLM / Groq Provider (backend-only secret)
    llm_provider: str = "groq"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: int = 20

    # Database & Ingestion
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'tracelens.db').as_posix()}"
    ephemeral_storage: bool = False
    max_upload_size_mb: int = 10
    max_log_entries_per_file: int = 10000
    auto_seed_demo_data: bool = True

    # Public Demo Safeguards (disabled by default for local dev)
    demo_protect_destructive: bool = False
    demo_admin_token: str = ""
    rate_limit_ai_per_minute: int = 30
    rate_limit_write_per_minute: int = 30

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def resolved_database_url(self) -> str:
        """Ensure relative SQLite paths resolve relative to backend/ directory."""
        url = self.database_url.strip()
        if url.startswith("sqlite:///") and not url.startswith("sqlite:////") and url != "sqlite:///:memory:":
            raw_path = url[len("sqlite:///") :]
            if raw_path.startswith("./") or raw_path.startswith(".\\") or not Path(raw_path).is_absolute():
                resolved = (BACKEND_DIR / raw_path).resolve()
                return f"sqlite:///{resolved.as_posix()}"
        return url

    @property
    def groq_key_configured(self) -> bool:
        return bool(self.groq_api_key and self.groq_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
