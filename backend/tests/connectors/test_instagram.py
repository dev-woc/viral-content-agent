from datetime import datetime, timedelta, timezone

import httpx
import pytest
import respx

from app.connectors.base import ConnectorUnavailable, PlatformConnector
from app.connectors.instagram import GRAPH, InstagramConnector


def _ts(hours=2):
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%S+0000")


def _conn(**kw):
    return InstagramConnector(access_token="tok", user_id="17841", discovery_usernames=[], **kw)


@respx.mock
async def test_hashtag_search_normalizes():
    respx.get(f"{GRAPH}/ig_hashtag_search").mock(return_value=httpx.Response(200, json={"data": [{"id": "H1"}]}))
    top = respx.get(f"{GRAPH}/H1/top_media").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {"id": "m1", "media_type": "VIDEO", "permalink": "https://instagram.com/reel/a/",
                     "caption": "hi #fit", "timestamp": _ts(), "like_count": 40, "comments_count": 3,
                     "thumbnail_url": "https://t/x.jpg"},
                    {"id": "m2", "media_type": "IMAGE", "permalink": "https://instagram.com/p/b/",
                     "timestamp": _ts()},
                    {"id": "m3", "media_type": "VIDEO", "permalink": "https://instagram.com/reel/old/",
                     "timestamp": _ts(24 * 40)},
                ]
            },
        )
    )
    conn = _conn()
    assert isinstance(conn, PlatformConnector)
    clips = await conn.search("#fit ness", "7d", 10)
    assert [c.id for c in clips] == ["m1"]
    c = clips[0]
    assert (c.platform, c.likes, c.comments, c.shares, c.thumbnail) == ("instagram", 40, 3, None, "https://t/x.jpg")
    assert top.calls[0].request.url.params["access_token"] == "tok"


@respx.mock
async def test_business_discovery_filters_reels_and_query():
    respx.get(f"{GRAPH}/ig_hashtag_search").mock(return_value=httpx.Response(200, json={"data": []}))
    respx.get(f"{GRAPH}/17841").mock(
        return_value=httpx.Response(
            200,
            json={
                "business_discovery": {
                    "username": "coach",
                    "media": {
                        "data": [
                            {"id": "r1", "media_product_type": "REELS", "media_type": "VIDEO",
                             "permalink": "https://instagram.com/reel/r1/", "caption": "Fitness tips",
                             "timestamp": _ts(), "like_count": 9, "comments_count": 1},
                            {"id": "r2", "media_product_type": "FEED", "media_type": "VIDEO",
                             "permalink": "u", "caption": "fitness", "timestamp": _ts()},
                            {"id": "r3", "media_product_type": "REELS", "permalink": "u",
                             "caption": "cooking", "timestamp": _ts()},
                        ]
                    },
                }
            },
        )
    )
    clips = await InstagramConnector(
        access_token="tok", user_id="17841", discovery_usernames=["coach"]
    ).search("fitness", "7d", 10)
    assert [(c.id, c.author) for c in clips] == [("r1", "coach")]


async def test_missing_config_uses_unavailable_fallback():
    with pytest.raises(ConnectorUnavailable):
        await InstagramConnector(access_token="", user_id="").search("q", "7d", 5)


@respx.mock
async def test_error_response_raises():
    respx.get(f"{GRAPH}/ig_hashtag_search").mock(return_value=httpx.Response(400, json={"error": {}}))
    with pytest.raises(httpx.HTTPStatusError):
        await _conn().search("fitness", "7d", 5)


@respx.mock
async def test_rate_limit_raises():
    from app.connectors import ConnectorRateLimited

    respx.get(f"{GRAPH}/ig_hashtag_search").mock(return_value=httpx.Response(429, headers={"retry-after": "5"}))
    with pytest.raises(ConnectorRateLimited):
        await _conn().search("fitness", "7d", 5)
