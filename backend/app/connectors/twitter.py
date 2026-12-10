from datetime import datetime, timedelta, timezone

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

API = "https://api.twitter.com/2"
VIDEO_TYPES = {"video", "animated_gif"}
PARAMS = {
    "tweet.fields": "created_at,public_metrics,attachments,author_id",
    "expansions": "author_id,attachments.media_keys",
    "media.fields": "type,preview_image_url,public_metrics,duration_ms",
    "user.fields": "username",
}


# TODO(auth/access gap): X API tier limits data volume. Free tier has no recent search; Basic is
# paid with a small monthly read cap, and recent search only reaches back 7 days (so 30d/90d
# timeframes are clamped to 7d). Larger volume needs Pro/Enterprise.
class TwitterConnector(PlatformConnector):
    platform = "twitter"

    def __init__(
        self,
        bearer_token: str | None = None,
        client: httpx.AsyncClient | None = None,
        timeline_user_ids: list[str] | None = None,
    ):
        s = get_settings()
        self.bearer_token = bearer_token if bearer_token is not None else s.twitter_bearer_token
        self.timeline_user_ids = (
            timeline_user_ids if timeline_user_ids is not None else csv_list(s.twitter_timeline_user_ids)
        )
        self._client = client

    async def search(self, query: str, timeframe: str, limit: int) -> list[RawClip]:
        if not self.bearer_token:
            raise ConnectorUnavailable("TWITTER_BEARER_TOKEN is not set")
        now = datetime.now(timezone.utc)
        # Recent search only covers the last 7 days; stay just inside the window.
        start = max(now - timeframe_delta(timeframe), now - timeframe_delta("7d") + timedelta(minutes=5))
        start_s = start.strftime("%Y-%m-%dT%H:%M:%SZ")
        n = min(max(limit, 10), 100)  # API allows 10-100 for recent search
        client = self._client or httpx.AsyncClient(timeout=20)
        try:
            search_page = await self._get(
                client,
                "tweets/search/recent",
                {"query": f"{query} has:videos -is:retweet", "start_time": start_s, "max_results": n},
            )
            timelines = []
            for uid in self.timeline_user_ids:
                timelines.append(
                    await self._get(
                        client,
                        f"users/{uid}/tweets",
                        {"start_time": start_s, "max_results": n, "exclude": "retweets,replies"},
                    )
                )
        finally:
            if self._client is None:
                await client.aclose()

        clips: dict[str, RawClip] = {}
        for c in _normalize(search_page, None):
            clips.setdefault(c.id, c)
        for page in timelines:
            for c in _normalize(page, query):
                clips.setdefault(c.id, c)
        return sorted(clips.values(), key=lambda c: c.views + c.likes, reverse=True)[:limit]

    async def _get(self, client: httpx.AsyncClient, path: str, params: dict) -> dict:
        r = await client.get(
            f"{API}/{path}",
            params={**PARAMS, **params},
            headers={"Authorization": f"Bearer {self.bearer_token}"},
        )
        check_response(r, "twitter")
        return r.json()


def _normalize(page: dict, text_filter: str | None) -> list[RawClip]:
    inc = page.get("includes", {})
    media = {m["media_key"]: m for m in inc.get("media", [])}
    users = {u["id"]: u["username"] for u in inc.get("users", [])}
    words = (text_filter or "").lower().split()
    out: list[RawClip] = []
    for t in page.get("data", []):
        try:
            vids = [
                media[k]
                for k in t.get("attachments", {}).get("media_keys", [])
                if k in media and media[k].get("type") in VIDEO_TYPES
            ]
            text = t.get("text", "")
            if not vids or not all(w in text.lower() for w in words):
                continue
            pm = t.get("public_metrics", {})
            author = users.get(t.get("author_id"), "")
            views = vids[0].get("public_metrics", {}).get("view_count") or pm.get("impression_count", 0)
            out.append(
                build_clip(
                    platform="twitter",
                    id=str(t["id"]),
                    url=f"https://x.com/{author or 'i'}/status/{t['id']}",
                    author=author,
                    caption=text,
                    posted_at=datetime.fromisoformat(t["created_at"].replace("Z", "+00:00")),
                    views=int(views),
                    likes=int(pm.get("like_count", 0)),
                    comments=int(pm.get("reply_count", 0)),
                    shares=int(pm.get("retweet_count", 0)) + int(pm.get("quote_count", 0)),
                    saves=int(pm["bookmark_count"]) if "bookmark_count" in pm else None,
                    thumbnail=vids[0].get("preview_image_url"),
                )
            )
        except (KeyError, ValueError, TypeError):
            continue
    return out


register_connector("twitter", TwitterConnector)
