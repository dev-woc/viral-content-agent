from datetime import datetime, timedelta, timezone

import httpx
import pytest
import respx

from app.connectors.base import ConnectorUnavailable, PlatformConnector
from app.connectors.twitter import API, TwitterConnector


def _now():
    return (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _page():
    return {
        "data": [
            {"id": "1", "text": "gym clip", "author_id": "u1", "created_at": _now(),
             "attachments": {"media_keys": ["m1"]},
             "public_metrics": {"like_count": 10, "reply_count": 2, "retweet_count": 3,
                                "quote_count": 1, "bookmark_count": 4, "impression_count": 999}},
            {"id": "2", "text": "photo", "author_id": "u1", "created_at": _now(),
             "attachments": {"media_keys": ["m2"]}, "public_metrics": {}},
            {"id": "3", "text": "text only", "author_id": "u1", "created_at": _now(), "public_metrics": {}},
        ],
        "includes": {
            "users": [{"id": "u1", "username": "coach"}],
            "media": [
                {"media_key": "m1", "type": "video", "preview_image_url": "https://p/1.jpg",
                 "public_metrics": {"view_count": 5000}},
                {"media_key": "m2", "type": "photo"},
            ],
        },
    }


@respx.mock
async def test_recent_search_normalizes():
    route = respx.get(f"{API}/tweets/search/recent").mock(return_value=httpx.Response(200, json=_page()))
    conn = TwitterConnector(bearer_token="tok", timeline_user_ids=[])
    assert isinstance(conn, PlatformConnector)
    clips = await conn.search("gym", "30d", 5)
    assert len(clips) == 1
    c = clips[0]
    assert (c.platform, c.id, c.author, c.views, c.likes, c.comments, c.shares, c.saves) == (
        "twitter", "1", "coach", 5000, 10, 2, 4, 4)
    assert c.url == "https://x.com/coach/status/1"
    assert c.thumbnail == "https://p/1.jpg"
    req = route.calls[0].request
    assert req.headers["authorization"] == "Bearer tok"
    assert "has:videos" in req.url.params["query"]


@respx.mock
async def test_timeline_merged_and_deduped():
    respx.get(f"{API}/tweets/search/recent").mock(return_value=httpx.Response(200, json=_page()))
    tl = respx.get(f"{API}/users/42/tweets").mock(return_value=httpx.Response(200, json=_page()))
    clips = await TwitterConnector(bearer_token="tok", timeline_user_ids=["42"]).search("gym", "7d", 5)
    assert tl.called
    assert [c.id for c in clips] == ["1"]


async def test_missing_token():
    with pytest.raises(ConnectorUnavailable):
        await TwitterConnector(bearer_token="").search("q", "7d", 5)


@respx.mock
async def test_error_response_raises():
    respx.get(f"{API}/tweets/search/recent").mock(return_value=httpx.Response(403, json={}))
    with pytest.raises(httpx.HTTPStatusError):
        await TwitterConnector(bearer_token="tok", timeline_user_ids=[]).search("gym", "7d", 5)


@respx.mock
async def test_rate_limit_raises_with_retry_after():
    from app.connectors import ConnectorRateLimited

    respx.get(f"{API}/tweets/search/recent").mock(
        return_value=httpx.Response(429, headers={"retry-after": "30"}, json={})
    )
    with pytest.raises(ConnectorRateLimited) as e:
        await TwitterConnector(bearer_token="tok", timeline_user_ids=[]).search("gym", "7d", 5)
    assert e.value.retry_after == 30 and isinstance(e.value, ConnectorUnavailable)
