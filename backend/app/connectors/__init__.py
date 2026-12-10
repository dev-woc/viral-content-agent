"""Platform connectors. Importing this package registers every connector."""
from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.models.clip import RawClip


class ConnectorSettings(BaseSettings):
    """Credentials for the Instagram/Twitter/Reddit connectors (env vars or .env).

    TODO: fold into app.config.Settings once that file is open for edits.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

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


def csv_list(value: str | None) -> list[str]:
    return [p.strip() for p in (value or "").split(",") if p.strip()]


def build_clip(**fields) -> RawClip:
    """Build a RawClip, tolerating a ``Platform`` literal that predates the new platforms.

    TODO: drop the fallback once app/models/clip.py lists instagram/twitter/reddit.
    """
    try:
        return RawClip(**fields)
    except ValidationError as e:
        if not any(err["loc"] == ("platform",) for err in e.errors()):
            raise
        clip = RawClip(**{**fields, "platform": "tiktok"})  # validates every other field
        clip.platform = fields["platform"]
        return clip


from app.connectors import instagram, reddit, twitter  # noqa: E402,F401  (registers connectors)
