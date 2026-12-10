import pytest

from app.extraction.extractor import DEFAULT_MODEL, ContentDNAExtractor, ExtractionError
from app.extraction.prompt import SYSTEM_PROMPT
from tests.conftest import FakeAnthropic, dna_payload, make_clip


def test_default_model_and_prompt():
    assert DEFAULT_MODEL == "claude-sonnet-5-5"
    assert "JSON only" in SYSTEM_PROMPT and "pattern_tags" in SYSTEM_PROMPT and "talking_head" in SYSTEM_PROMPT


async def test_happy_path_injects_server_fields():
    llm = FakeAnthropic([dna_payload(clip_id="WRONG", virality_score=0.1)])
    clip = make_clip("real")
    dna = await ContentDNAExtractor(llm).extract(clip, 0.77, "fitness")
    assert dna.clip_id == "real" and dna.virality_score == 0.77 and dna.source_url == clip.url
    call = llm.calls[0]
    assert call["model"] == "claude-sonnet-5-5"
    assert call["tool_choice"]["type"] == "tool"
    assert "hook" in call["tools"][0]["input_schema"]["properties"]


async def test_retry_on_validation_error():
    bad = dna_payload()
    bad["emotion"] = {"primary": "curiosity", "secondary": None, "intensity": 9}
    llm = FakeAnthropic([bad, dna_payload()])
    dna = await ContentDNAExtractor(llm).extract(make_clip(), 0.5, "x")
    assert dna.emotion.intensity == 4 and len(llm.calls) == 2


async def test_fails_after_one_retry():
    bad = dna_payload(hook={"type": "bogus"})
    llm = FakeAnthropic([bad, bad])
    with pytest.raises(ExtractionError):
        await ContentDNAExtractor(llm).extract(make_clip(), 0.5, "x")
    assert len(llm.calls) == 2
