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
    # Required before account-linked birth profiles can be persisted.  This is
    # a Fernet URL-safe base64 key, generated with Fernet.generate_key().
    field_encryption_key: str | None = None
    vision_llm_base_url: str | None = None
    vision_llm_model: str | None = None
    vision_llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = None
    llm_timeout_seconds: float = 90
    llm_completion_retries: int = Field(default=2, ge=0, le=5)
    llm_retry_base_delay_seconds: float = Field(default=0.5, ge=0.1, le=10)
    # A short, schema-constrained planning call runs before the answer model.
    # It enriches unfamiliar/multi-part questions but never replaces the
    # deterministic astrology calculation or safety routing when unavailable.
    llm_intent_planner_enabled: bool = True
    llm_intent_planner_max_tokens: int = Field(default=360, ge=128, le=800)
    # Normal personal astrology questions can use the local model as the
    # primary writer only after calculation and evidence scoping.  Safety,
    # remedy, medical, legal, and exact-calculation routes stay deterministic.
    # Turning this off is an immediate operational rollback to the calculated
    # response templates without affecting the planner or chart calculator.
    grounded_answer_generator_enabled: bool = True
    grounded_answer_generator_max_chart_facts: int = Field(default=3, ge=1, le=3)
    # Marriage, business, and education are the first domains in which a
    # novel question may use the grounded writer even if no legacy template
    # recognised its exact wording. The same calculation, safety, and output
    # validation gates still apply.
    grounded_answer_generator_core_domains_enabled: bool = True
    # Hindi consultations use substantially more model tokens than similarly
    # sized English prose. Reserve enough output room for a complete
    # multi-part answer rather than ending after the first clause.
    grounded_answer_generator_core_max_tokens: int = Field(default=520, ge=160, le=800)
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
    knowledge_storage_dir: Path = Path("/app/data/knowledge")
    knowledge_max_pdf_bytes: int = Field(default=55 * 1024 * 1024, ge=1_048_576, le=250 * 1024 * 1024)
    # OCR PDFs can legitimately be larger than the archive download because
    # they add a searchable layer and deskewed page images. This is private,
    # admin-only storage; the original verified download has its own tighter cap.
    knowledge_max_ocr_bytes: int = Field(default=768 * 1024 * 1024, ge=1_048_576, le=1_024 * 1024 * 1024)
    knowledge_ocr_timeout_seconds: int = Field(default=1800, ge=60, le=7200)
    # Google is the only end-user authentication provider.  Keep these unset
    # until a Google Cloud OAuth "Web application" client is configured.
    google_oauth_client_id: str | None = None
    google_oauth_client_secret: str | None = None
    google_oauth_redirect_uri: str | None = None
    # This signs short-lived OAuth state cookies.  JWT_SECRET is accepted as a
    # backwards-compatible fallback because it already exists in deployments.
    auth_session_secret: str | None = None
    jwt_secret: str | None = None
    auth_cookie_name: str = "veda_session"
    auth_cookie_secure: bool = True
    auth_session_days: int = Field(default=30, ge=1, le=90)
    # A comma-separated, server-only allow-list.  There is deliberately no
    # database-editable "admin" flag: access to decrypted birth information
    # must require a production environment change as well as a Google login.
    admin_google_emails: str = ""

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def google_auth_configured(self) -> bool:
        return bool(
            self.google_oauth_client_id
            and self.google_oauth_client_secret
            and self.google_oauth_redirect_uri
            and self.effective_auth_secret
            and len(self.effective_auth_secret) >= 32
        )

    @property
    def effective_auth_secret(self) -> str | None:
        return self.auth_session_secret or self.jwt_secret

    @property
    def admin_emails(self) -> set[str]:
        return {
            email.strip().lower()
            for email in self.admin_google_emails.split(",")
            if email.strip()
        }

    def is_admin_email(self, email: str | None) -> bool:
        return bool(email and email.strip().lower() in self.admin_emails)

@lru_cache
def get_settings() -> Settings:
    return Settings()

