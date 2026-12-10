"""Cross-clip pattern aggregation and pattern deltas.

Pure functions, no DB access. Inputs may be ContentDNA models, plain dicts, or
ORM-ish objects exposing a ``dna`` attribute (JSON string or dict), e.g. ``SavedClip``.
"""

import json
from typing import Any, Iterable


def normalize_tag(tag: Any) -> str | None:
    """Lowercase, trim and collapse inner whitespace. Returns None for empty/non-string tags."""
    if not isinstance(tag, str):
        return None
    t = " ".join(tag.lower().split())
    return t or None


def as_dna_dict(obj: Any) -> dict | None:
    """Adapter: ContentDNA model / dict / object with ``.dna`` (JSON str or dict) -> dict."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        # a saved-item dict ({"dna": {...}}) is accepted as well as a bare DNA dict
        if "pattern_tags" not in obj and isinstance(obj.get("dna"), (dict, str)):
            return as_dna_dict(obj["dna"])
        return obj
    if isinstance(obj, str):
        try:
            data = json.loads(obj)
        except ValueError:
            return None
        return data if isinstance(data, dict) else None
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if hasattr(obj, "dna"):
        return as_dna_dict(obj.dna)
    return None


def _score(dna: dict) -> float | None:
    v = dna.get("virality_score")
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def aggregate_patterns(dnas: Iterable[Any], min_count: int = 1, limit: int | None = None) -> list[dict]:
    """Count ``pattern_tags`` across clips.

    Each clip counts a tag at most once (duplicates inside one clip, including ones that
    only differ by case/whitespace, are collapsed). Result items::

        {"tag", "pattern", "count", "frequency", "avg_virality"}

    ``frequency`` is the share of analysed clips (0..1) carrying the tag; ``avg_virality``
    is the mean virality score of those clips (None when none of them has a score).
    Sorted by count desc, then avg_virality desc, then tag.
    """
    items = [d for d in (as_dna_dict(x) for x in dnas) if d is not None]
    total = len(items)
    counts: dict[str, int] = {}
    scores: dict[str, list[float]] = {}
    for dna in items:
        tags = dna.get("pattern_tags") or []
        if not isinstance(tags, (list, tuple, set)):
            continue
        seen = {t for t in (normalize_tag(x) for x in tags) if t}
        score = _score(dna)
        for t in seen:
            counts[t] = counts.get(t, 0) + 1
            if score is not None:
                scores.setdefault(t, []).append(score)
    out = [
        {
            "tag": t,
            "pattern": t,
            "count": n,
            "frequency": round(n / total, 4) if total else 0.0,
            "avg_virality": round(sum(scores[t]) / len(scores[t]), 4) if t in scores else None,
        }
        for t, n in counts.items()
        if n >= min_count
    ]
    out.sort(key=lambda p: (-p["count"], -(p["avg_virality"] if p["avg_virality"] is not None else -1), p["tag"]))
    return out[:limit] if limit is not None else out


def _key(p: dict) -> str | None:
    return normalize_tag(p.get("tag") or p.get("pattern") or p.get("name"))


def _weight(p: dict) -> float | None:
    for k in ("frequency", "count"):
        v = p.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(v)
    return None


def compute_pattern_delta(
    current: Iterable[dict], previous: Iterable[dict] | None, min_change: float = 0.0
) -> dict[str, list[dict]]:
    """Diff two aggregate_patterns outputs.

    - ``new``: tags only in current; ``dropped``: tags only in previous
    - ``rising`` / ``falling``: tags in both whose weight (frequency, else count) changed by
      more than ``min_change`` (relative, 0.4 = +40%)
    Items: ``{"tag", "current", "previous", "change"}`` (``change`` is relative, None for
    new/dropped). Each list is sorted by |change| desc, then tag. ``previous=None`` (no
    earlier run) yields empty lists.
    """
    empty: dict[str, list[dict]] = {"new": [], "dropped": [], "rising": [], "falling": []}
    if previous is None:
        return empty
    cur = {k: p for p in current if (k := _key(p))}
    prev = {k: p for p in previous if (k := _key(p))}
    out = empty
    for k in cur.keys() - prev.keys():
        out["new"].append({"tag": k, "current": _weight(cur[k]), "previous": None, "change": None})
    for k in prev.keys() - cur.keys():
        out["dropped"].append({"tag": k, "current": None, "previous": _weight(prev[k]), "change": None})
    for k in cur.keys() & prev.keys():
        a, b = _weight(cur[k]), _weight(prev[k])
        if a is None or b is None or a == b:
            continue
        change = (a - b) / b if b else None
        if change is not None and abs(change) <= min_change:
            continue
        item = {"tag": k, "current": a, "previous": b, "change": round(change, 4) if change is not None else None}
        out["rising" if a > b else "falling"].append(item)
    for lst in out.values():
        lst.sort(key=lambda i: (-abs(i["change"] or 0), i["tag"]))
    return out
