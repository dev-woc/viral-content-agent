"""Platform connectors. Importing this package registers every connector."""
import httpx
from pydantic import ValidationError

from app.connectors.base import ConnectorUnavailable
from app.models.clip import RawClip


class ConnectorRateLimited(ConnectorUnavailable):
    """The platform answered HTTP 429; ``retry_after`` is seconds if the API said so."""

    def __init__(self, platform: str, retry_after: float | None = None):
        self.retry_after = retry_after
        hint = f" (retry after {retry_after:g}s)" if retry_after is not None else ""
        super().__init__(f"{platform} rate limit hit{hint}")


def check_response(r: httpx.Response, platform: str) -> None:
    """Raise ConnectorRateLimited on 429, httpx.HTTPStatusError (as YouTube/TikTok do) on other errors."""
    if r.status_code == 429:
        try:
            retry = float(r.headers.get("retry-after", ""))
        except ValueError:
            retry = None
        raise ConnectorRateLimited(platform, retry)
    r.raise_for_status()




def csv_list(value: str | None) -> list[str]:
    return [p.strip() for p in (value or "").split(",") if p.strip()]


def build_clip(**fields) -> RawClip:
    """Build a RawClip, tolerating a ``Platform`` literal that predates the new platforms.

    TODO: drop the fallback once app/models/clip.py lists instagram/twitter/reddit.
    """
    try:
        return RawClip(**fields)
    except ValidationError as e:
        if not any(err["loc"] == ("platform",) for err in e.errors()):
            raise
        clip = RawClip(**{**fields, "platform": "tiktok"})  # validates every other field
        clip.platform = fields["platform"]
        return clip


from app.connectors import instagram, reddit, twitter  # noqa: E402,F401  (registers connectors)
