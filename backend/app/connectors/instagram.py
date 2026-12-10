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

GRAPH = "https://graph.facebook.com/v21.0"
MEDIA_FIELDS = (
    "id,caption,media_type,media_product_type,media_url,thumbnail_url,permalink,"
    "timestamp,like_count,comments_count"
)


class InstagramFallback(PlatformConnector):
    """Fallback used when Instagram Graph API credentials are not configured.

    TODO(apify): implement via an Apify Instagram scraper actor (e.g. "apify/instagram-hashtag-scraper")
    using APIFY_TOKEN, mirroring ApifyTikTokFallback.
    """

    platform = "instagram"

    async def search(self, query: str, timeframe: str, limit: int) -> list[RawClip]:
        raise ConnectorUnavailable(
            "Instagram is unavailable: INSTAGRAM_ACCESS_TOKEN / INSTAGRAM_USER_ID are not set "
            "and the Apify fallback is not implemented yet."
        )


# TODO(auth/access gap): the Graph API needs an Instagram Business/Creator account linked to a
# Facebook Page, a Meta app, and app review for "Instagram Public Content Access" (hashtag
# search / business discovery). Hashtag search is limited to 30 unique hashtags per user per
# rolling 7 days and exposes no view/play counts, so `views` is 0 unless a source provides it.
class InstagramConnector(PlatformConnector):
    platform = "instagram"

    def __init__(
        self,
        access_token: str | None = None,
        user_id: str | None = None,
        client: httpx.AsyncClient | None = None,
        fallback: PlatformConnector | None = None,
        discovery_usernames: list[str] | None = None,
    ):
        s = get_settings()
        self.access_token = access_token if access_token is not None else s.instagram_access_token
        self.user_id = user_id if user_id is not None else s.instagram_user_id
        self.discovery_usernames = (
            discovery_usernames if discovery_usernames is not None else csv_list(s.instagram_discovery_usernames)
        )
        self._client = client
        self.fallback = fallback or InstagramFallback()

    async def search(self, query: str, timeframe: str, limit: int) -> list[RawClip]:
        if not (self.access_token and self.user_id):
            return await self.fallback.search(query, timeframe, limit)

        cutoff = datetime.now(timezone.utc) - timeframe_delta(timeframe)
        client = self._client or httpx.AsyncClient(timeout=20)
        try:
            items = await self._hashtag_media(client, query, limit)
            for username in self.discovery_usernames:
                items += await self._business_discovery(client, username, query, limit)
        finally:
            if self._client is None:
                await client.aclose()

        clips: list[RawClip] = []
        seen: set[str] = set()
        for m in items:
            try:
                if m["id"] in seen or not _is_reel(m):
                    continue
                posted = datetime.fromisoformat(m["timestamp"].replace("Z", "+00:00").replace("+0000", "+00:00"))
                if posted < cutoff:
                    continue
                seen.add(m["id"])
                clips.append(
                    build_clip(
                        platform="instagram",
                        id=str(m["id"]),
                        url=m["permalink"],
                        author=m.get("username", ""),
                        caption=m.get("caption") or "",
                        posted_at=posted,
                        views=int(m.get("video_views") or m.get("play_count") or 0),
                        likes=int(m.get("like_count", 0)),
                        comments=int(m.get("comments_count", 0)),
                        shares=None,
                        saves=None,
                        thumbnail=m.get("thumbnail_url") or None,
                    )
                )
            except (KeyError, ValueError, TypeError):
                continue
        return clips[:limit]

    async def _get(self, client: httpx.AsyncClient, path: str, params: dict) -> dict:
        r = await client.get(f"{GRAPH}/{path}", params={**params, "access_token": self.access_token})
        check_response(r, "instagram")
        return r.json()

    async def _hashtag_media(self, client: httpx.AsyncClient, query: str, limit: int) -> list[dict]:
        tag = "".join(ch for ch in query.lower() if ch.isalnum() or ch == "_")
        if not tag:
            return []
        found = await self._get(client, "ig_hashtag_search", {"user_id": self.user_id, "q": tag})
        data = found.get("data", [])
        if not data:
            return []
        media = await self._get(
            client,
            f"{data[0]['id']}/top_media",
            {"user_id": self.user_id, "fields": MEDIA_FIELDS, "limit": min(max(limit, 1), 50)},
        )
        return media.get("data", [])

    async def _business_discovery(
        self, client: httpx.AsyncClient, username: str, query: str, limit: int
    ) -> list[dict]:
        n = min(max(limit, 1), 50)
        fields = "business_discovery.username(%s){username,media.limit(%d){%s}}" % (username, n, MEDIA_FIELDS)
        data = await self._get(client, self.user_id, {"fields": fields})
        bd = data.get("business_discovery", {})
        words = query.lower().lstrip("#").split()
        out = []
        for m in bd.get("media", {}).get("data", []):
            if all(w in (m.get("caption") or "").lower() for w in words):
                out.append({**m, "username": bd.get("username", username)})
        return out


def _is_reel(m: dict) -> bool:
    # Hashtag media omits media_product_type; VIDEO is the closest signal there.
    return m.get("media_product_type") == "REELS" or (
        m.get("media_product_type") is None and m.get("media_type") == "VIDEO"
    )


register_connector("instagram", InstagramConnector)
