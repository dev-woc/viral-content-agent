import json
from typing import Any

from pydantic import ValidationError

from app.config import get_settings
from app.extraction.prompt import SYSTEM_PROMPT
from app.models.clip import RawClip
from app.models.content_dna import ContentDNA

DEFAULT_MODEL = "claude-sonnet-5-5"
TOOL_NAME = "emit_content_dna"


class ExtractionError(Exception):
    pass


def _user_message(clip: RawClip, niche: str, score: float) -> str:
    meta = {
        "clip_id": clip.id,
        "source_url": clip.url,
        "platform": clip.platform,
        "virality_score": round(score, 4),
        "posted_at": clip.posted_at.isoformat(),
        "niche": niche,
        "author": clip.author,
        "caption": clip.caption,
        "views": clip.views,
        "likes": clip.likes,
        "comments": clip.comments,
        "shares": clip.shares,
        "saves": clip.saves,
    }
    return "Analyze this clip and call the tool with its ContentDNA.\n\n" + json.dumps(
        meta, ensure_ascii=False, indent=2
    )


class ContentDNAExtractor:
    """Extracts ContentDNA via a forced tool-use call. ``client`` is any object exposing
    ``await client.messages.create(...)`` (an ``anthropic.AsyncAnthropic`` or a test fake)."""

    def __init__(self, client: Any | None = None, model: str | None = None):
        if client is None:
            from anthropic import AsyncAnthropic

            client = AsyncAnthropic(api_key=get_settings().anthropic_api_key)
        self.client = client
        self.model = model or get_settings().anthropic_model or DEFAULT_MODEL

    async def _call(self, messages: list[dict]) -> dict:
        resp = await self.client.messages.create(
            model=self.model,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            messages=messages,
            tools=[
                {
                    "name": TOOL_NAME,
                    "description": "Record the ContentDNA breakdown of the clip.",
                    "input_schema": ContentDNA.model_json_schema(),
                }
            ],
            tool_choice={"type": "tool", "name": TOOL_NAME},
        )
        for block in resp.content:
            if getattr(block, "type", None) == "tool_use":
                return dict(block.input)
        raise ExtractionError("Model returned no tool_use block")

    async def extract(self, clip: RawClip, virality_score: float, niche: str) -> ContentDNA:
        messages: list[dict] = [{"role": "user", "content": _user_message(clip, niche, virality_score)}]
        server_fields = {
            "clip_id": clip.id,
            "source_url": clip.url,
            "platform": clip.platform,
            "virality_score": min(1.0, max(0.0, virality_score)),
            "posted_at": clip.posted_at.isoformat(),
        }
        last_err: ValidationError | None = None
        for attempt in range(2):  # initial try + one retry
            data = await self._call(messages)
            data.update(server_fields)
            data.setdefault("niche", niche)
            try:
                return ContentDNA.model_validate(data)
            except ValidationError as e:
                last_err = e
                messages = [
                    messages[0],
                    {
                        "role": "user",
                        "content": "Your previous output failed validation:\n"
                        f"{e}\nCall the tool again with corrected output.",
                    },
                ]
        raise ExtractionError(f"ContentDNA validation failed after retry: {last_err}")
