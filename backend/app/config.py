from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str | None = None
    youtube_api_key: str | None = None
    tiktok_research_token: str | None = None
    apify_token: str | None = None
    database_url: str = "sqlite+aiosqlite:///./viral_content.db"
    anthropic_model: str = "claude-sonnet-5-5"
    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
