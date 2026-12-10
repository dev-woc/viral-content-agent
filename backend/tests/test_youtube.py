import httpx
import pytest
import respx

from app.connectors.base import ConnectorUnavailable, PlatformConnector
from app.connectors.youtube import YouTubeConnector, parse_iso8601_duration


def test_duration_parsing():
    assert parse_iso8601_duration("PT45S") == 45
    assert parse_iso8601_duration("PT1M") == 60
    assert parse_iso8601_duration("PT1M1S") == 61
    assert parse_iso8601_duration("PT1H2M3S") == 3723


def _video(id, duration, title="t"):
    return {
        "id": id,
        "snippet": {
            "title": title,
            "description": "",
            "channelTitle": "chan",
            "publishedAt": "2026-03-22T14:30:00Z",
            "thumbnails": {"high": {"url": "http://img"}},
        },
        "statistics": {"viewCount": "1000", "likeCount": "50", "commentCount": "5"},
        "contentDetails": {"duration": duration},
    }


@respx.mock
async def test_search_filters_long_videos():
    search = respx.get("https://www.googleapis.com/youtube/v3/search").mock(
        return_value=httpx.Response(
            200, json={"items": [{"id": {"videoId": v}} for v in ("a", "b", "c")]}
        )
    )
    respx.get("https://www.googleapis.com/youtube/v3/videos").mock(
        return_value=httpx.Response(
            200, json={"items": [_video("a", "PT45S"), _video("b", "PT1M"), _video("c", "PT1M1S")]}
        )
    )
    conn = YouTubeConnector(api_key="k")
    assert isinstance(conn, PlatformConnector)
    clips = await conn.search("fitness", "7d", 10)
    assert [c.id for c in clips] == ["a", "b"]
    assert clips[0].shares is None and clips[0].views == 1000 and clips[0].platform == "youtube"
    params = search.calls[0].request.url.params
    assert params["type"] == "video" and params["videoDuration"] == "short"
    assert "publishedAfter" in params


@respx.mock
async def test_shorts_hashtag_fallback_when_duration_missing():
    respx.get("https://www.googleapis.com/youtube/v3/search").mock(
        return_value=httpx.Response(200, json={"items": [{"id": {"videoId": "a"}}, {"id": {"videoId": "b"}}]})
    )
    respx.get("https://www.googleapis.com/youtube/v3/videos").mock(
        return_value=httpx.Response(
            200, json={"items": [_video("a", "", "cool #Shorts"), _video("b", "", "plain")]}
        )
    )
    clips = await YouTubeConnector(api_key="k").search("q", "24h", 10)
    assert [c.id for c in clips] == ["a"]


async def test_missing_key():
    with pytest.raises(ConnectorUnavailable):
        await YouTubeConnector(api_key="").search("q", "7d", 5)
