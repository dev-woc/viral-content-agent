import httpx
import pytest
import respx

from app.connectors.base import ConnectorUnavailable, PlatformConnector
from app.connectors.tiktok import RESEARCH_URL, TikTokConnector


@respx.mock
async def test_research_api():
    route = respx.post(RESEARCH_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "videos": [
                        {
                            "id": 123,
                            "username": "coach",
                            "video_description": "hi #fyp",
                            "create_time": 1774190000,
                            "view_count": 5000,
                            "like_count": 400,
                            "comment_count": 30,
                            "share_count": 70,
                        }
                    ]
                }
            },
        )
    )
    conn = TikTokConnector(token="tok")
    assert isinstance(conn, PlatformConnector)
    clips = await conn.search("fitness", "7d", 10)
    assert len(clips) == 1
    c = clips[0]
    assert (c.id, c.shares, c.views, c.author) == ("123", 70, 5000, "coach")
    assert route.calls[0].request.headers["authorization"] == "Bearer tok"


async def test_fallback_without_token():
    with pytest.raises(ConnectorUnavailable):
        await TikTokConnector(token="").search("q", "7d", 5)
