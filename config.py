from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):

    # Postgres
    postgres_host: str
    postgres_port: int
    postgres_user: str
    postgres_password: str
    postgres_db: str

    # Redis
    redis_host: str
    redis_port: int
    cache_ttl: int

    # Weather API
    weather_api_key: str
    weather_api_url: str

    # Webhooks
    webhook_secret: str

    # Exchange API
    exchange_api_key: str
    exchange_api_url: str

    # Graphana
    GF_SECURITY_ADMIN_USER: str
    GF_SECURITY_ADMIN_PASSWORD: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_prefix="",
        populate_by_name=True, 
        extra="ignore",
    )

settings = Settings()
