from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str | None = None
    youtube_api_key: str | None = None
    tiktok_research_token: str | None = None
    apify_token: str | None = None
    instagram_access_token: str | None = None
    instagram_user_id: str | None = None
    # Optional comma-separated usernames for business discovery.
    instagram_discovery_usernames: str | None = None
    twitter_bearer_token: str | None = None
    # Optional comma-separated numeric user ids whose timelines are also fetched.
    twitter_timeline_user_ids: str | None = None
    reddit_client_id: str | None = None
    reddit_client_secret: str | None = None
    reddit_user_agent: str | None = None
    # Optional comma-separated subreddit names to restrict search to.
    reddit_subreddits: str | None = None
    database_url: str = "sqlite+aiosqlite:///./viral_content.db"
    anthropic_model: str = "claude-sonnet-5-5"
    cron_secret: str | None = None
    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
