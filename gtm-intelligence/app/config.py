from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "GTM Intelligence API"
    database_url: str = "sqlite:///./gtm.db"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # CRM: "log" (default, no external calls) or "hubspot"
    crm_adapter: str = "log"
    hubspot_access_token: str = ""

    # Webhook receiver: HMAC-SHA256 secret used to verify X-Signature
    webhook_secret: str = ""

    # Idempotency store for webhook events: "redis" or "memory" (tests/local only)
    idempotency_backend: str = "redis"

    # Optional AI enrichment. Empty key means rule-based enrichment only.
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
