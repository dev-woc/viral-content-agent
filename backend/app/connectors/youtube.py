import re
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

API = "https://www.googleapis.com/youtube/v3"
MAX_SHORT_SECONDS = 60
_DURATION_RE = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?$")


def parse_iso8601_duration(value: str) -> float:
    """Parse e.g. 'PT1M', 'PT45S', 'PT1H2M3S' into seconds."""
    m = _DURATION_RE.match(value or "")
    if not m:
        raise ValueError(f"Invalid ISO-8601 duration: {value!r}")
    d, h, mi, s = m.groups()
    return int(d or 0) * 86400 + int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0)


def _is_short(item: dict) -> bool:
    secs = parse_iso8601_duration(item.get("contentDetails", {}).get("duration", ""))
    return 0 < secs <= MAX_SHORT_SECONDS


def _has_shorts_marker(item: dict) -> bool:
    sn = item.get("snippet", {})
    text = f"{sn.get('title', '')} {sn.get('description', '')}".lower()
    return "#shorts" in text


class YouTubeConnector(PlatformConnector):
    platform = "youtube"

    def __init__(self, api_key: str | None = None, client: httpx.AsyncClient | None = None):
        self.api_key = api_key if api_key is not None else get_settings().youtube_api_key
        self._client = client

    async def search(self, query: str, timeframe: str, limit: int) -> list[RawClip]:
        if not self.api_key:
            raise ConnectorUnavailable("YOUTUBE_API_KEY is not set")
        published_after = (datetime.now(timezone.utc) - timeframe_delta(timeframe)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        client = self._client or httpx.AsyncClient(timeout=20)
        try:
            r = await client.get(
                f"{API}/search",
                params={
                    "part": "snippet",
                    "q": query,
                    "type": "video",
                    "videoDuration": "short",
                    "order": "viewCount",
                    "publishedAfter": published_after,
                    "maxResults": min(max(limit, 1), 50),
                    "key": self.api_key,
                },
            )
            r.raise_for_status()
            ids = [i["id"]["videoId"] for i in r.json().get("items", []) if i.get("id", {}).get("videoId")]
            if not ids:
                return []
            r = await client.get(
                f"{API}/videos",
                params={
                    "part": "snippet,statistics,contentDetails",
                    "id": ",".join(ids),
                    "key": self.api_key,
                },
            )
            r.raise_for_status()
            items = r.json().get("items", [])
        finally:
            if self._client is None:
                await client.aclose()

        clips: list[RawClip] = []
        for it in items:
            try:
                # Duration is the authoritative filter; #shorts is only a fallback when
                # duration is missing/unparseable.
                try:
                    ok = _is_short(it)
                except ValueError:
                    ok = _has_shorts_marker(it)
                if not ok:
                    continue
                sn, st = it["snippet"], it.get("statistics", {})
                thumbs = sn.get("thumbnails", {})
                thumb = (thumbs.get("high") or thumbs.get("default") or {}).get("url")
                clips.append(
                    RawClip(
                        platform="youtube",
                        id=it["id"],
                        url=f"https://www.youtube.com/shorts/{it['id']}",
                        author=sn.get("channelTitle", ""),
                        caption=sn.get("title", ""),
                        posted_at=datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00")),
                        views=int(st.get("viewCount", 0)),
                        likes=int(st.get("likeCount", 0)),
                        comments=int(st.get("commentCount", 0)),
                        shares=None,  # not exposed by the YouTube Data API
                        saves=None,
                        thumbnail=thumb,
                    )
                )
            except (KeyError, ValueError):
                continue
        return clips[:limit]


register_connector("youtube", YouTubeConnector)
