import time

import httpx
import pytest
import respx

from app.connectors.base import ConnectorUnavailable, PlatformConnector
from app.connectors.reddit import API, TOKEN_URL, RedditConnector


def _post(id, **kw):
    base = {"id": id, "permalink": f"/r/fitness/comments/{id}/x/", "author": "u", "title": f"t{id}",
            "created_utc": time.time() - 3600, "score": 100, "num_comments": 7, "num_crossposts": 2,
            "thumbnail": "https://t/th.jpg", "url": "https://reddit.com/x"}
    return {"data": {**base, **kw}}


def _conn(**kw):
    return RedditConnector(client_id="id", client_secret="sec", user_agent="ua/1", subreddits=[], **kw)


def _token():
    return respx.post(TOKEN_URL).mock(return_value=httpx.Response(200, json={"access_token": "AT"}))


@respx.mock
async def test_search_keeps_video_and_gif():
    tok = _token()
    search = respx.get(f"{API}/search").mock(
        return_value=httpx.Response(
            200,
            json={"data": {"children": [
                _post("a", is_video=True),
                _post("b", url="https://i.imgur.com/z.gifv", score=300, thumbnail="self"),
                _post("c"),  # plain link: dropped
                _post("d", is_video=True, created_utc=time.time() - 86400 * 40),  # too old
            ]}},
        )
    )
    conn = _conn()
    assert isinstance(conn, PlatformConnector)
    clips = await conn.search("fitness", "7d", 10)
    assert [c.id for c in clips] == ["b", "a"]
    a = clips[1]
    assert (a.platform, a.likes, a.comments, a.shares, a.views, a.thumbnail) == (
        "reddit", 100, 7, 2, 0, "https://t/th.jpg")
    assert a.url == "https://www.reddit.com/r/fitness/comments/a/x/"
    assert clips[0].thumbnail is None
    assert tok.calls[0].request.headers["authorization"].startswith("Basic ")
    req = search.calls[0].request
    assert req.headers["authorization"] == "Bearer AT" and req.headers["user-agent"] == "ua/1"


@respx.mock
async def test_subreddit_search():
    _token()
    route = respx.get(f"{API}/r/fitness/search").mock(
        return_value=httpx.Response(200, json={"data": {"children": [_post("a", is_video=True)]}})
    )
    clips = await _conn_sub().search("squat", "24h", 5)
    assert [c.id for c in clips] == ["a"]
    assert route.calls[0].request.url.params["restrict_sr"] == "1"


def _conn_sub():
    return RedditConnector(client_id="id", client_secret="sec", user_agent="ua/1", subreddits=["fitness"])


@pytest.mark.parametrize("kw", [{"client_id": ""}, {"client_secret": ""}, {"user_agent": ""}])
async def test_missing_config(kw):
    args = dict(client_id="id", client_secret="sec", user_agent="ua", subreddits=[])
    args.update(kw)
    with pytest.raises(ConnectorUnavailable):
        await RedditConnector(**args).search("q", "7d", 5)


@respx.mock
async def test_auth_error_raises():
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(401, json={}))
    with pytest.raises(httpx.HTTPStatusError):
        await _conn().search("q", "7d", 5)


@respx.mock
async def test_search_error_raises():
    _token()
    respx.get(f"{API}/search").mock(return_value=httpx.Response(500))
    with pytest.raises(httpx.HTTPStatusError):
        await _conn().search("q", "7d", 5)


@respx.mock
async def test_rate_limit_raises():
    from app.connectors import ConnectorRateLimited

    _token()
    respx.get(f"{API}/search").mock(return_value=httpx.Response(429, json={}))
    with pytest.raises(ConnectorRateLimited) as e:
        await _conn().search("q", "7d", 5)
    assert e.value.retry_after is None
