import os
from functools import lru_cache
from urllib.parse import urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False, extra="ignore"
    )

    # App
    environment: str = "development"
    api_port: int = 8000

    # Cloudflare R2
    cloudflare_r2_endpoint_url: str = ""
    cloudflare_r2_access_key_id: str = ""
    cloudflare_r2_secret_access_key: str = ""
    cloudflare_r2_bucket_name: str = ""
    cloudflare_r2_public_url: str = ""

    # Database
    database_url: str
    sql_echo: bool = False

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # ML Model
    model_path: str = "./ml/models/pneumonia_classifier_v1.pt"

    # Storage
    storage_path: str = "./storage/images"
    max_upload_size: int = 5242880  # 5MB

    # CORS
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origins_list(self) -> list[str]:
        # Browsers send origins without a trailing slash, so strip it to keep matching exact
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_redis_url(self) -> str:
        """Point the docker-compose "cache" host at localhost when running outside Docker."""
        parts = urlsplit(self.redis_url)
        if parts.hostname != "cache" or os.path.exists("/.dockerenv"):
            return self.redis_url
        credentials, at, host = parts.netloc.rpartition("@")
        netloc = credentials + at + host.replace("cache", "127.0.0.1", 1)
        return urlunsplit(parts._replace(netloc=netloc))


@lru_cache
def get_settings() -> Settings:
    return Settings()
