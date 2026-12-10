from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.extraction.prompt import EXAMPLE_DNA
from app.models.clip import RawClip


def make_clip(id="c1", platform="tiktok", views=1000, likes=100, comments=10, shares=50, hours=10, **kw):
    return RawClip(
        platform=platform,
        id=id,
        url=f"https://example.com/{id}",
        author="a",
        caption="cap",
        posted_at=datetime.now(timezone.utc) - timedelta(hours=hours),
        views=views,
        likes=likes,
        comments=comments,
        shares=shares,
        **kw,
    )


def dna_payload(**overrides) -> dict:
    d = dict(EXAMPLE_DNA)
    d.update(overrides)
    return d


class FakeAnthropic:
    """Mimics AsyncAnthropic: messages.create returns a tool_use block from queued payloads."""

    def __init__(self, payloads=None):
        self.payloads = list(payloads or [])
        self.calls = []
        self.messages = SimpleNamespace(create=self._create)

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        payload = self.payloads.pop(0) if self.payloads else dna_payload()
        if isinstance(payload, Exception):
            raise payload
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=payload)])


@pytest.fixture
def fake_llm():
    return FakeAnthropic()
