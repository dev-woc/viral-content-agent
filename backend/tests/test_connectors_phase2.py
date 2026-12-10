import pytest

from app.connectors.base import PlatformConnector, get_connector, registered_platforms


@pytest.mark.parametrize("platform", ["instagram", "twitter", "reddit"])
def test_registered(platform):
    import app.connectors  # noqa: F401

    assert platform in registered_platforms()
    conn = get_connector(platform)
    assert isinstance(conn, PlatformConnector)
    assert conn.platform == platform


@pytest.mark.parametrize("platform", ["instagram", "twitter", "reddit"])
async def test_missing_credentials_raise_unavailable(monkeypatch, platform):
    from app.config import get_settings
    from app.connectors.base import ConnectorUnavailable

    for var in ("INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_USER_ID", "TWITTER_BEARER_TOKEN",
                "REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT"):
        monkeypatch.setenv(var, "")  # empty overrides any local .env
    get_settings.cache_clear()
    try:
        with pytest.raises(ConnectorUnavailable):
            await get_connector(platform).search("q", "7d", 5)
    finally:
        get_settings.cache_clear()


def test_config_fields_read_from_env(monkeypatch):
    from app.config import Settings

    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", "ig")
    monkeypatch.setenv("TWITTER_BEARER_TOKEN", "tw")
    monkeypatch.setenv("REDDIT_CLIENT_ID", "rid")
    monkeypatch.setenv("REDDIT_SUBREDDITS", "a, b")
    s = Settings()
    assert (s.instagram_access_token, s.twitter_bearer_token, s.reddit_client_id) == ("ig", "tw", "rid")
    assert s.reddit_subreddits == "a, b"
