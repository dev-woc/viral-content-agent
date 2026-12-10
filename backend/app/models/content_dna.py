"""ContentDNA schema, mirroring PRD section 6.3."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

HookType = Literal[
    "question", "controversy", "bold_claim", "pattern_interrupt", "before_after", "relatable_problem"
]
HookDelivery = Literal["text_overlay", "spoken", "visual_action"]
FormatType = Literal[
    "talking_head", "voiceover_b_roll", "text_post", "carousel", "duet", "stitch", "meme_template"
]
Pacing = Literal["slow", "medium", "fast", "variable"]
CutFrequency = Literal["low", "medium", "high"]
CaptionStyle = Literal["none", "minimal", "heavy_text", "subtitles"]
EmotionType = Literal[
    "curiosity", "anger", "inspiration", "humor", "fear", "nostalgia", "awe", "relatability"
]
CtaType = Literal["comment", "follow", "share", "link_in_bio", "none", "implicit"]
CtaPlacement = Literal["verbal", "on_screen", "caption", "none"]


class Hook(BaseModel):
    type: HookType
    duration_seconds: float = Field(ge=0)
    text_verbatim: str
    delivery: HookDelivery


class Format(BaseModel):
    type: FormatType
    length_seconds: float = Field(ge=0)
    pacing: Pacing
    cut_frequency: CutFrequency
    caption_style: CaptionStyle


class Emotion(BaseModel):
    primary: EmotionType
    secondary: str | None = None
    intensity: int = Field(ge=1, le=5)


class Structure(BaseModel):
    act_1_hook: str
    act_2_body: str
    act_3_close: str
    loop_factor: bool


class CTA(BaseModel):
    type: CtaType
    placement: CtaPlacement
    text_verbatim: str = ""


class ContentDNA(BaseModel):
    clip_id: str
    source_url: str
    platform: Literal["tiktok", "youtube"]
    virality_score: float = Field(ge=0, le=1)
    posted_at: datetime
    niche: str

    hook: Hook
    format: Format
    emotion: Emotion
    structure: Structure
    cta: CTA

    replication_notes: str
    pattern_tags: list[str]
