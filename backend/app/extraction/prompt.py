import json

from app.models.content_dna import ContentDNA

EXAMPLE_DNA = {
    "clip_id": "abc123",
    "source_url": "https://www.tiktok.com/@coach/video/abc123",
    "platform": "tiktok",
    "virality_score": 0.91,
    "posted_at": "2026-03-22T14:30:00Z",
    "niche": "fitness",
    "hook": {
        "type": "question",
        "duration_seconds": 3,
        "text_verbatim": "Nobody talks about why your abs won't show...",
        "delivery": "text_overlay",
    },
    "format": {
        "type": "talking_head",
        "length_seconds": 47,
        "pacing": "fast",
        "cut_frequency": "high",
        "caption_style": "subtitles",
    },
    "emotion": {"primary": "curiosity", "secondary": "relatability", "intensity": 4},
    "structure": {
        "act_1_hook": "Text-overlay question over a mirror shot.",
        "act_2_body": "Three quick myths debunked with jump cuts.",
        "act_3_close": "Callback to the opening question, then a comment prompt.",
        "loop_factor": True,
    },
    "cta": {"type": "comment", "placement": "verbal", "text_verbatim": "Drop a 🔥 if this helped"},
    "replication_notes": "Open with a curiosity-gap question, then pay it off in three rapid beats.",
    "pattern_tags": ["3-second-question-hook", "myth-busting", "high-cut-frequency"],
}


def _enum_values() -> dict[str, list[str]]:
    schema = ContentDNA.model_json_schema()
    out: dict[str, list[str]] = {}

    for name, d in schema.get("$defs", {}).items():
        for prop, spec in d.get("properties", {}).items():
            if "enum" in spec:
                out[f"{name}.{prop}"] = spec["enum"]
    for prop, spec in schema.get("properties", {}).items():
        if "enum" in spec:
            out[f"ContentDNA.{prop}"] = spec["enum"]
    return out


def build_system_prompt() -> str:
    schema = json.dumps(ContentDNA.model_json_schema(), indent=2)
    enums = json.dumps(_enum_values(), indent=2)
    example = json.dumps(EXAMPLE_DNA, indent=2, ensure_ascii=False)
    return f"""You are a short-form video analyst. Given a viral clip's URL, metadata and caption, \
produce its "ContentDNA": a structured breakdown of why it works and what to replicate.

No transcript or video frames are available in this version. Infer the hook, format, emotion, structure \
and CTA from the caption, metrics and any other metadata, and be explicit in replication_notes when \
something is inferred.

Output JSON only, conforming exactly to this JSON schema (no prose, no markdown fences):

{schema}

Allowed enum values (use these exact strings):

{enums}

Rules:
- `emotion.intensity` is an integer from 1 to 5.
- `pattern_tags` is a list of short kebab-case strings.
- Copy clip_id, source_url, platform, virality_score and posted_at from the input.

Example output:

{example}
"""


SYSTEM_PROMPT = build_system_prompt()
