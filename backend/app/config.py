"""Application configuration."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """App settings (env vars or .env)."""

    app_name: str = "Radiology Critical Findings API"
    debug: bool = False
    # Default ordering physician for demo when not in report
    default_ordering_physician_id: str = "physician-1"
    # Senior physician for automatic time-based escalation (do not change ordering physician logic)
    default_senior_physician_id: str = "physician-senior-1"
    # SLA in minutes: tasks still "requested" after this are escalated to senior
    escalation_sla_minutes: int = 15
    # Phase 2: Postgres (Supabase). If set, use DB store instead of in-memory.
    database_url: str | None = None
    # Phase 2: API key(s) comma-separated. If set, require X-API-Key or Authorization: Bearer <key>.
    api_keys: str | None = None
    # Phase 2: Webhook URL for notifications (task created / escalated).
    notification_webhook_url: str | None = None

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
