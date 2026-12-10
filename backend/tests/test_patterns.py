import json
from types import SimpleNamespace

from app.models.content_dna import ContentDNA
from app.services.patterns import aggregate_patterns, compute_pattern_delta, normalize_tag
from tests.conftest import dna_payload


def d(tags, score=None):
    p = dna_payload(pattern_tags=tags)
    if score is not None:
        p["virality_score"] = score
    return p


def by_tag(res):
    return {p["tag"]: p for p in res}


def test_normalize_tag():
    assert normalize_tag("  Myth-Busting ") == "myth-busting"
    assert normalize_tag("Before   After") == "before after"
    assert normalize_tag("   ") is None and normalize_tag("") is None
    assert normalize_tag(None) is None and normalize_tag(5) is None


def test_counts_and_sorting():
    res = aggregate_patterns([d(["a", "b"]), d(["a"]), d(["a", "c"]), d(["c"])])
    assert [(p["tag"], p["count"]) for p in res] == [("a", 3), ("c", 2), ("b", 1)]
    assert by_tag(res)["a"]["frequency"] == 0.75


def test_normalization_merges_case_and_whitespace():
    res = aggregate_patterns([d(["Myth-Busting"]), d([" myth-busting "]), d(["MYTH-BUSTING"])])
    assert len(res) == 1 and res[0]["tag"] == "myth-busting" and res[0]["count"] == 3


def test_duplicate_tags_within_one_clip_count_once():
    res = aggregate_patterns([d(["a", "A", " a "]), d(["b"])])
    assert by_tag(res)["a"]["count"] == 1
    assert by_tag(res)["a"]["frequency"] == 0.5


def test_empty_and_blank_inputs():
    assert aggregate_patterns([]) == []
    assert aggregate_patterns([d([]), d(["", "  "])]) == []
    assert aggregate_patterns([{"no": "tags"}, {"pattern_tags": None}]) == []
    assert aggregate_patterns([None, 5, "not json"]) == []


def test_avg_virality_optional():
    res = by_tag(aggregate_patterns([d(["a"], 0.9), d(["a"], 0.5), d(["b"])]))
    assert res["a"]["avg_virality"] == 0.7
    res2 = aggregate_patterns([{"pattern_tags": ["x"]}])  # no virality_score at all
    assert res2[0]["avg_virality"] is None and res2[0]["frequency"] == 1.0


def test_virality_breaks_count_ties():
    res = aggregate_patterns([d(["low"], 0.2), d(["high"], 0.9)])
    assert [p["tag"] for p in res] == ["high", "low"]


def test_min_count_and_limit():
    clips = [d(["a", "b"]), d(["a", "c"]), d(["a"])]
    assert [p["tag"] for p in aggregate_patterns(clips, min_count=2)] == ["a"]
    assert len(aggregate_patterns(clips, limit=2)) == 2


def test_accepts_models_dicts_and_orm_like_objects():
    model = ContentDNA.model_validate(d(["a"]))
    orm = SimpleNamespace(dna=json.dumps(d(["a", "b"])))
    saved_dict = {"id": "1", "dna": d(["a"])}
    res = by_tag(aggregate_patterns([model, orm, saved_dict, d(["a"])]))
    assert res["a"]["count"] == 4 and res["b"]["count"] == 1


def test_accepts_generator():
    assert aggregate_patterns(x for x in [d(["a"])])[0]["count"] == 1


# ------------------------------------------------------------------ delta
def P(tag, count, freq=None):
    p = {"tag": tag, "count": count}
    if freq is not None:
        p["frequency"] = freq
    return p


EMPTY = {"new": [], "dropped": [], "rising": [], "falling": []}


def test_delta_no_previous_is_empty():
    assert compute_pattern_delta([P("a", 1)], None) == EMPTY


def test_delta_new_dropped_rising_falling():
    cur = [P("new", 2), P("up", 6), P("down", 1), P("same", 3)]
    prev = [P("gone", 4), P("up", 3), P("down", 4), P("same", 3)]
    res = compute_pattern_delta(cur, prev)
    assert [i["tag"] for i in res["new"]] == ["new"]
    assert [i["tag"] for i in res["dropped"]] == ["gone"]
    assert res["rising"] == [{"tag": "up", "current": 6.0, "previous": 3.0, "change": 1.0}]
    assert res["falling"] == [{"tag": "down", "current": 1.0, "previous": 4.0, "change": -0.75}]


def test_delta_prefers_frequency_over_count():
    res = compute_pattern_delta([P("a", 3, 0.6)], [P("a", 3, 0.3)])
    assert res["rising"][0]["change"] == 1.0


def test_delta_min_change_threshold():
    cur, prev = [P("a", 11)], [P("a", 10)]
    assert compute_pattern_delta(cur, prev)["rising"]
    assert compute_pattern_delta(cur, prev, min_change=0.2)["rising"] == []


def test_delta_normalizes_keys_and_accepts_pattern_key():
    res = compute_pattern_delta([{"pattern": "Hook ", "count": 2}], [{"tag": "hook", "count": 1}])
    assert res["rising"][0]["tag"] == "hook" and res["new"] == []


def test_delta_empty_lists_and_sort_order():
    assert compute_pattern_delta([], []) == EMPTY
    res = compute_pattern_delta([P("a", 2), P("b", 9)], [P("a", 1), P("b", 3)])
    assert [i["tag"] for i in res["rising"]] == ["b", "a"]  # +200% before +100%


def test_delta_zero_previous_weight_has_no_change():
    res = compute_pattern_delta([P("a", 2)], [P("a", 0)])
    assert res["rising"][0]["change"] is None


def test_delta_roundtrip_from_aggregate():
    prev = aggregate_patterns([d(["a"]), d(["b"])])
    cur = aggregate_patterns([d(["a"]), d(["a"]), d(["c"])])
    res = compute_pattern_delta(cur, prev)
    assert [i["tag"] for i in res["new"]] == ["c"]
    assert [i["tag"] for i in res["dropped"]] == ["b"]
    assert [i["tag"] for i in res["rising"]] == ["a"]
