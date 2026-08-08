"""
Centralized application configuration.

All external configuration is loaded from environment variables (see
.env.example). Nothing in this module should ever contain a real secret —
defaults are either empty strings or safe, non-sensitive values.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"
    secret_key: str = "dev-secret-change-me"

    # Database
    database_url: str = "postgresql+psycopg2://support_user:support_pass@localhost:5432/omnichannel_support"
    redis_url: str = "redis://localhost:6379/0"

    # AI
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5"
    openai_api_key: str = ""

    # RAG
    chroma_persist_dir: str = "./data/vectorstore"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    # WhatsApp
    whatsapp_phone_number_id: str = ""
    whatsapp_access_token: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""

    # Messenger
    messenger_page_access_token: str = ""
    messenger_verify_token: str = ""
    messenger_app_secret: str = ""

    # Gmail
    gmail_client_id: str = ""
    gmail_client_secret: str = ""
    gmail_refresh_token: str = ""
    gmail_support_address: str = "support@example.com"
    gmail_pubsub_topic: str = ""

    # Slack
    slack_bot_token: str = ""
    slack_signing_secret: str = ""
    slack_escalation_channel: str = "#support-escalations"

    # CRM
    crm_provider: str = "internal"
    hubspot_access_token: str = ""
    gohighlevel_api_key: str = ""

    # n8n
    n8n_webhook_base_url: str = ""
    n8n_shared_secret: str = ""

    # Website widget
    website_widget_allowed_origins: str = "http://localhost:3000"

    # Rate limiting
    rate_limit_per_minute: int = 30


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (loaded once per process)."""
    return Settings()
