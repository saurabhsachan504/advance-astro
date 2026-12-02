from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "Advance Astro API"
    api_prefix: str = "/v1"
    allowed_origins: str = "http://localhost:3000"
    ephemeris_path: Path = Path("/app/data/ephemeris")
    engine_version: str = "0.1.0"
    max_upload_bytes: int = Field(default=10 * 1024 * 1024)
    image_retention_hours: int = 1
    database_url: str = "sqlite:///./advance_astro.db"
    vision_llm_base_url: str | None = None
    vision_llm_model: str | None = None
    vision_llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = None
    llm_timeout_seconds: float = 90
    llm_completion_retries: int = Field(default=2, ge=0, le=5)
    llm_retry_base_delay_seconds: float = Field(default=0.5, ge=0.1, le=10)
    # Keep requests below the configured local model's context window.  These
    # settings are intentionally explicit because the self-hosted model is
    # currently configured with a 10k-token maximum context.
    llm_context_window_tokens: int = Field(default=10_000, ge=1_000)
    llm_max_output_tokens: int = Field(default=360, ge=64, le=2_000)
    llm_context_safety_tokens: int = Field(default=400, ge=64, le=2_000)
    feedback_worker_secret: str | None = None
    twilio_account_sid: str | None = None
    twilio_auth_token: str | None = None
    twilio_whatsapp_from: str | None = None
    qdrant_url: str = "http://qdrant:6333"
    embedding_base_url: str | None = None
    embedding_model: str | None = None
    embedding_api_key: str | None = None
    knowledge_admin_secret: str | None = None
    knowledge_min_score: float = Field(default=0.52, ge=0, le=1)

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

@lru_cache
def get_settings() -> Settings:
    return Settings()

