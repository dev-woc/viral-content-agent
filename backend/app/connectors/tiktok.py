from datetime import datetime, timezone

import httpx

from app.config import get_settings
from app.connectors.base import (
    ConnectorUnavailable,
    PlatformConnector,
    register_connector,
    timeframe_delta,
)
from app.models.clip import RawClip

RESEARCH_URL = "https://open.tiktokapis.com/v2/research/video/query/"
FIELDS = (
    "id,video_description,create_time,region_code,share_count,view_count,"
    "like_count,comment_count,music_id,hashtag_names,username,video_duration"
)


class ApifyTikTokFallback(PlatformConnector):
    """Fallback used when no TikTok Research API token is configured.

    TODO(apify): implement via an Apify TikTok scraper actor (e.g. "clockworks/tiktok-scraper")
    using APIFY_TOKEN. Blocked on PRD section 12, Q2 (TikTok Research API access vs. Apify).
    """

    platform = "tiktok"

    async def search(self, query: str, timeframe: str, limit: int) -> list[RawClip]:
        raise ConnectorUnavailable(
            "TikTok is unavailable: TIKTOK_RESEARCH_TOKEN is not set and the Apify fallback "
            "is not implemented yet (see PRD section 12 Q2)."
        )


class TikTokConnector(PlatformConnector):
    platform = "tiktok"

    def __init__(
        self,
        token: str | None = None,
        client: httpx.AsyncClient | None = None,
        fallback: PlatformConnector | None = None,
    ):
        self.token = token if token is not None else get_settings().tiktok_research_token
        self._client = client
        self.fallback = fallback or ApifyTikTokFallback()

    async def search(self, query: str, timeframe: str, limit: int) -> list[RawClip]:
        if not self.token:
            return await self.fallback.search(query, timeframe, limit)

        end = datetime.now(timezone.utc)
        start = end - timeframe_delta(timeframe)
        # Research API limits query windows to 30 days.
        start = max(start, end - timeframe_delta("30d"))
        body = {
            "query": {"and": [{"operation": "IN", "field_name": "keyword", "field_values": [query]}]},
            "start_date": start.strftime("%Y%m%d"),
            "end_date": end.strftime("%Y%m%d"),
            "max_count": min(max(limit, 1), 100),
        }
        client = self._client or httpx.AsyncClient(timeout=20)
        try:
            r = await client.post(
                RESEARCH_URL,
                params={"fields": FIELDS},
                json=body,
                headers={"Authorization": f"Bearer {self.token}"},
            )
            r.raise_for_status()
            videos = r.json().get("data", {}).get("videos", [])
        finally:
            if self._client is None:
                await client.aclose()

        clips: list[RawClip] = []
        for v in videos:
            try:
                user = v.get("username", "")
                clips.append(
                    RawClip(
                        platform="tiktok",
                        id=str(v["id"]),
                        url=f"https://www.tiktok.com/@{user}/video/{v['id']}",
                        author=user,
                        caption=v.get("video_description", ""),
                        posted_at=datetime.fromtimestamp(v["create_time"], tz=timezone.utc),
                        views=int(v.get("view_count", 0)),
                        likes=int(v.get("like_count", 0)),
                        comments=int(v.get("comment_count", 0)),
                        shares=int(v.get("share_count", 0)),
                        saves=None,
                        thumbnail=None,
                    )
                )
            except (KeyError, ValueError, TypeError):
                continue
        return clips[:limit]


register_connector("tiktok", TikTokConnector)
