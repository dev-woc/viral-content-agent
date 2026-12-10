import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.conftest import dna_payload, make_clip


def save(client, id, platform="tiktok", score=0.5, note=None, caption="cap", **dna):
    payload = dna_payload(clip_id=id, platform=platform, **dna)
    clip = make_clip(id, platform).model_copy(update={"caption": caption})
    r = client.post(
        "/api/library",
        json={
            "clip": clip.model_dump(mode="json"),
            "dna": payload,
            "virality_score": score,
            "note": note,
        },
    )
    assert r.status_code == 201, r.text


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(database_url=f"sqlite+aiosqlite:///{tmp_path}/t.db"))) as c:
        yield c


@pytest.fixture
def seeded(client):
    save(client, "a", "tiktok", 0.9, niche="fitness", pattern_tags=["Myth-Busting", "loop"],
         hook={**dna_payload()["hook"], "type": "question", "duration_seconds": 3},
         caption="Abs myth", note="great opener")
    save(client, "b", "youtube", 0.4, niche="Cooking", pattern_tags=["loop"],
         hook={**dna_payload()["hook"], "type": "bold_claim", "duration_seconds": 6},
         format={**dna_payload()["format"], "type": "voiceover_b_roll", "pacing": "slow"},
         caption="Pasta in 5%")
    save(client, "c", "tiktok", 0.2, niche="fitness", pattern_tags=["other"],
         hook={**dna_payload()["hook"], "type": "question", "duration_seconds": 10},
         structure={**dna_payload()["structure"], "loop_factor": False})
    return client


def ids(resp):
    assert resp.status_code == 200, resp.text
    return sorted(i["clip"]["id"] for i in resp.json()["items"])


def get(client, **params):
    return client.get("/api/library", params=params)


def test_no_filters_returns_all_with_envelope(seeded):
    body = get(seeded).json()
    assert body["total"] == 3 and body["page"] == 1 and body["page_size"] == 20
    assert {p["tag"] for p in body["patterns"]} == {"myth-busting", "loop", "other"}


def test_platform_niche_score(seeded):
    assert ids(get(seeded, platform="tiktok")) == ["a", "c"]
    assert ids(get(seeded, niche="COOKING")) == ["b"]
    assert ids(get(seeded, min_score=0.5)) == ["a"]
    assert ids(get(seeded, max_score=0.4)) == ["b", "c"]
    assert ids(get(seeded, min_score=0.3, max_score=0.5)) == ["b"]
    assert ids(get(seeded, min_score=0.4, max_score=0.4)) == ["b"]  # inclusive


def test_text_search(seeded):
    assert ids(get(seeded, q="ABS")) == ["a"]
    assert ids(get(seeded, q="opener")) == ["a"]  # note
    assert ids(get(seeded, q="myth-busting")) == ["a"]  # tag
    assert ids(get(seeded, q="5%")) == ["b"]  # LIKE wildcard chars are literal
    assert ids(get(seeded, q="nope")) == []
    assert len(ids(get(seeded, q="  "))) == 3  # blank q ignored
    assert ids(get(seeded, q="hook")) == []  # JSON field names are not searchable


def test_tags_normalized_and_all_required(seeded):
    assert ids(get(seeded, tags="MYTH-BUSTING")) == ["a"]
    assert ids(get(seeded, tags=" loop , myth-busting ")) == ["a"]
    assert ids(get(seeded, tags="loop")) == ["a", "b"]
    assert ids(get(seeded, tags="loop,other")) == []


def test_dna_enum_filters(seeded):
    assert ids(get(seeded, **{"dna.hook.type": "question"})) == ["a", "c"]
    assert ids(get(seeded, **{"dna.hook.type": "question,bold_claim"})) == ["a", "b", "c"]
    assert ids(get(seeded, **{"dna.format.pacing": "slow"})) == ["b"]
    assert ids(get(seeded, **{"dna.platform": "youtube"})) == ["b"]


def test_dna_numeric_bool_and_string_filters(seeded):
    assert ids(get(seeded, **{"dna.hook.duration_seconds": "3"})) == ["a"]
    assert ids(get(seeded, **{"dna.hook.duration_seconds": "<=6"})) == ["a", "b"]
    assert ids(get(seeded, **{"dna.hook.duration_seconds": ">3"})) == ["b", "c"]
    assert ids(get(seeded, **{"dna.emotion.intensity": ">=4"})) == ["a", "b", "c"]
    assert ids(get(seeded, **{"dna.structure.loop_factor": "false"})) == ["c"]
    assert ids(get(seeded, **{"dna.structure.loop_factor": "TRUE"})) == ["a", "b"]
    assert ids(get(seeded, **{"dna.niche": "cook"})) == ["b"]
    assert ids(get(seeded, **{"dna.cta.text_verbatim": "🔥"})) == ["a", "b", "c"]


def test_combinations(seeded):
    assert ids(get(seeded, platform="tiktok", **{"dna.hook.type": "question"}, min_score=0.5)) == ["a"]
    assert ids(get(seeded, platform="tiktok", tags="loop", **{"dna.hook.type": "bold_claim"})) == []
    assert ids(get(seeded, niche="fitness", **{"dna.structure.loop_factor": "true", "dna.hook.duration_seconds": "<5"})) == ["a"]
    assert ids(get(seeded, q="myth", platform="youtube")) == []


def test_patterns_reflect_filtered_set_not_just_page(seeded):
    body = get(seeded, platform="tiktok", page_size=1).json()
    assert len(body["items"]) == 1 and body["total"] == 2
    assert {p["tag"] for p in body["patterns"]} == {"myth-busting", "loop", "other"}
    body = get(seeded, platform="youtube").json()
    assert [(p["tag"], p["count"]) for p in body["patterns"]] == [("loop", 1)]


def test_pagination(seeded):
    p1 = get(seeded, page=1, page_size=2).json()
    p2 = get(seeded, page=2, page_size=2).json()
    p3 = get(seeded, page=3, page_size=2).json()
    assert [len(p["items"]) for p in (p1, p2, p3)] == [2, 1, 0]
    assert p1["total"] == p3["total"] == 3
    seen = [i["id"] for i in p1["items"] + p2["items"]]
    assert len(set(seen)) == 3


def test_empty_library(client):
    body = get(client).json()
    assert body == {"items": [], "total": 0, "page": 1, "page_size": 20, "patterns": []}


@pytest.mark.parametrize(
    "params",
    [
        {"platform": "myspace"},
        {"min_score": 1.5},
        {"min_score": -0.1},
        {"max_score": "abc"},
        {"min_score": 0.9, "max_score": 0.1},
        {"page": 0},
        {"page_size": 0},
        {"page_size": 101},
        {"page": "x"},
        {"tags": " , "},
        {"dna.hook.type": "nonsense"},
        {"dna.hook.type": "question,nonsense"},
        {"dna.hook.type": ""},
        {"dna.hook.type": " , "},
        {"dna.bogus.field": "x"},
        {"dna.": "x"},
        {"dna.hook": "question"},
        {"dna.hook.duration_seconds": "abc"},
        {"dna.hook.duration_seconds": ">=nan"},
        {"dna.emotion.intensity": "2.5"},
        {"dna.structure.loop_factor": "maybe"},
    ],
)
def test_bad_params_422(seeded, params):
    r = get(seeded, **params)
    assert r.status_code == 422, r.text
    assert r.json()["detail"]


def test_422_detail_names_the_param(seeded):
    detail = get(seeded, **{"dna.hook.type": "nope"}).json()["detail"]
    assert detail[0]["loc"] == ["query", "dna.hook.type"] and "question" in detail[0]["msg"]


def test_sql_injection_like_values_are_inert(seeded):
    assert ids(get(seeded, niche="x' OR '1'='1")) == []
    assert ids(get(seeded, q="'; DROP TABLE saved_clips; --")) == []
    assert len(ids(get(seeded))) == 3


def test_fields_endpoint_and_facets(seeded):
    body = seeded.get("/api/library/fields").json()
    fields = {f["name"]: f for f in body["fields"]}
    assert {"hook.type", "format.pacing", "cta.type", "emotion.primary", "structure.loop_factor", "niche"} <= fields.keys()
    assert fields["hook.type"]["facets"] == [{"value": "question", "count": 2}, {"value": "bold_claim", "count": 1}]
    assert fields["structure.loop_factor"]["facets"] == [{"value": "true", "count": 2}, {"value": "false", "count": 1}]
    assert "question" in fields["hook.type"]["choices"]


def test_fields_endpoint_empty_library(client):
    fields = client.get("/api/library/fields").json()["fields"]
    assert fields and all(f["facets"] == [] for f in fields)


def test_every_field_is_filterable(seeded):
    for f in seeded.get("/api/library/fields").json()["fields"]:
        sample = {"enum": f["choices"][:1] or ["x"], "bool": ["true"], "int": ["1"], "float": ["1"], "str": ["x"]}[f["kind"]]
        assert get(seeded, **{f"dna.{f['name']}": sample[0]}).status_code == 200, f["name"]
