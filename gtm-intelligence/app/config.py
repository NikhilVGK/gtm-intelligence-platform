from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "GTM Intelligence API"
    database_url: str = "sqlite:///./gtm.db"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    crm_adapter: str = "log"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
