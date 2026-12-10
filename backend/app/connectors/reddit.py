from datetime import datetime, timezone

import httpx

from app.connectors import build_clip, check_response, csv_list
from app.connectors.base import (
    ConnectorUnavailable,
    PlatformConnector,
    register_connector,
    timeframe_delta,
)
from app.config import get_settings
from app.models.clip import RawClip

TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
API = "https://oauth.reddit.com"
_T_PARAM = {"24h": "day", "7d": "week", "30d": "month", "90d": "year"}  # 90d filtered client-side
_VIDEO_HOSTS = ("v.redd.it", "gfycat.com", "redgifs.com")
_GIF_SUFFIXES = (".gif", ".gifv", ".mp4")


# TODO(auth/access gap): Reddit requires a registered app (client id/secret) and a descriptive
# REDDIT_USER_AGENT; API terms restrict commercial/data-mining use and rate-limit client
# credentials (~100 req/min). Reddit exposes no view counts for others' posts, so `views` is 0.
class RedditConnector(PlatformConnector):
    platform = "reddit"

    def __init__(
        self,
        client_id: str | None = None,
        client_secret: str | None = None,
        user_agent: str | None = None,
        client: httpx.AsyncClient | None = None,
        subreddits: list[str] | None = None,
    ):
        s = get_settings()
        self.client_id = client_id if client_id is not None else s.reddit_client_id
        self.client_secret = client_secret if client_secret is not None else s.reddit_client_secret
        self.user_agent = user_agent if user_agent is not None else s.reddit_user_agent
        self.subreddits = subreddits if subreddits is not None else csv_list(s.reddit_subreddits)
        self._client = client

    async def search(self, query: str, timeframe: str, limit: int) -> list[RawClip]:
        if not (self.client_id and self.client_secret and self.user_agent):
            raise ConnectorUnavailable(
                "REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET and REDDIT_USER_AGENT must all be set"
            )
        cutoff = datetime.now(timezone.utc) - timeframe_delta(timeframe)
        params = {
            "q": query,
            "sort": "top",
            "t": _T_PARAM[timeframe],
            "type": "link",
            "limit": min(max(limit, 1) * 3, 100),  # over-fetch: many hits are not video
        }
        client = self._client or httpx.AsyncClient(timeout=20)
        try:
            r = await client.post(
                TOKEN_URL,
                data={"grant_type": "client_credentials"},
                auth=(self.client_id, self.client_secret),
                headers={"User-Agent": self.user_agent},
            )
            check_response(r, "reddit")
            token = r.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}", "User-Agent": self.user_agent}
            urls = [f"{API}/r/{sub}/search" for sub in self.subreddits] or [f"{API}/search"]
            posts: list[dict] = []
            for url in urls:
                p = dict(params, restrict_sr=1) if url != f"{API}/search" else params
                r = await client.get(url, params=p, headers=headers)
                check_response(r, "reddit")
                posts += [c.get("data", {}) for c in r.json().get("data", {}).get("children", [])]
        finally:
            if self._client is None:
                await client.aclose()

        clips: dict[str, RawClip] = {}
        for p in posts:
            try:
                if not _is_video(p):
                    continue
                posted = datetime.fromtimestamp(p["created_utc"], tz=timezone.utc)
                if posted < cutoff:
                    continue
                thumb = p.get("thumbnail")
                clips.setdefault(
                    p["id"],
                    build_clip(
                        platform="reddit",
                        id=str(p["id"]),
                        url=f"https://www.reddit.com{p['permalink']}",
                        author=p.get("author", ""),
                        caption=p.get("title", ""),
                        posted_at=posted,
                        views=int(p.get("view_count") or 0),
                        likes=int(p.get("score", 0)),
                        comments=int(p.get("num_comments", 0)),
                        shares=int(p["num_crossposts"]) if p.get("num_crossposts") is not None else None,
                        saves=None,
                        thumbnail=thumb if isinstance(thumb, str) and thumb.startswith("http") else None,
                    ),
                )
            except (KeyError, ValueError, TypeError):
                continue
        ranked = sorted(clips.values(), key=lambda c: c.likes, reverse=True)
        return ranked[:limit]


def _is_video(p: dict) -> bool:
    if p.get("is_video") or p.get("post_hint") in ("hosted:video", "rich:video"):
        return True
    url = (p.get("url") or "").lower().split("?")[0]
    return url.endswith(_GIF_SUFFIXES) or any(f"//{h}/" in url for h in _VIDEO_HOSTS)


register_connector("reddit", RedditConnector)
