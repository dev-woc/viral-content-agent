import pytest
from pydantic import ValidationError

from app.models.content_dna import ContentDNA
from tests.conftest import dna_payload


def test_valid():
    assert ContentDNA.model_validate(dna_payload()).emotion.intensity == 4


@pytest.mark.parametrize("bad", [0, 6])
def test_intensity_range(bad):
    p = dna_payload()
    p["emotion"] = {**p["emotion"], "intensity": bad}
    with pytest.raises(ValidationError):
        ContentDNA.model_validate(p)


def test_invalid_enum():
    p = dna_payload()
    p["hook"] = {**p["hook"], "type": "nope"}
    with pytest.raises(ValidationError):
        ContentDNA.model_validate(p)
