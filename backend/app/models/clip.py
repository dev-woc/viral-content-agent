from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Platform = Literal["tiktok", "youtube"]


class RawClip(BaseModel):
    platform: Platform
    id: str
    url: str
    author: str
    caption: str = ""
    posted_at: datetime
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int | None = None  # None when the platform does not expose it (e.g. YouTube)
    saves: int | None = None
    thumbnail: str | None = None
