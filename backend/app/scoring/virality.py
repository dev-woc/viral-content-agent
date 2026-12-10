from datetime import datetime, timezone

from app.models.clip import RawClip
from app.scoring.weights import DEFAULT_WEIGHTS, WEIGHTS


def _age_hours(clip: RawClip, now: datetime) -> float:
    posted = clip.posted_at
    if posted.tzinfo is None:
        posted = posted.replace(tzinfo=timezone.utc)
    return (now - posted).total_seconds() / 3600


def views_velocity(clip: RawClip, now: datetime | None = None) -> float:
    now = now or datetime.now(timezone.utc)
    return clip.views / max(_age_hours(clip, now), 1)


def shares_ratio(clip: RawClip) -> float | None:
    if clip.shares is None:
        return None
    return clip.shares / max(clip.views, 1)


def _minmax(values: list[float]) -> list[float]:
    """Min-max normalize. A constant batch (incl. a single clip) maps to 0.5 (0.0 if all zero)."""
    lo, hi = min(values), max(values)
    if hi - lo <= 0:
        return [0.5 if hi > 0 else 0.0] * len(values)
    return [(v - lo) / (hi - lo) for v in values]


def score_clips(clips: list[RawClip], now: datetime | None = None) -> list[float]:
    """Return a virality score in [0,1] per clip, normalized within this batch (per-niche)."""
    if not clips:
        return []
    now = now or datetime.now(timezone.utc)
    velocity = _minmax([views_velocity(c, now) for c in clips])
    comments = _minmax([c.comments / max(c.views, 1) for c in clips])
    # Shares signal: shares/views, or likes/views when shares are unavailable.
    share_vals = [
        r if (r := shares_ratio(c)) is not None else c.likes / max(c.views, 1) for c in clips
    ]
    shares = _minmax(share_vals)

    scores: list[float] = []
    for i, c in enumerate(clips):
        w = dict(WEIGHTS.get(c.platform, DEFAULT_WEIGHTS))
        signals = {"shares": shares[i], "velocity": velocity[i], "comments": comments[i]}
        if c.shares is None:
            # No shares: reweight onto likes (proxy, already in `shares`) and comments by
            # shifting part of the shares weight to comments; sum stays 1 after renormalization.
            w["comments"] += w["shares"] / 2
            w["shares"] = w["shares"] / 2
        total = sum(w.values())
        s = sum(w[k] * signals[k] for k in w) / total if total else 0.0
        scores.append(min(1.0, max(0.0, s)))
    return scores


def rank(clips: list[RawClip], top_n: int = 10, now: datetime | None = None) -> list[tuple[RawClip, float]]:
    scores = score_clips(clips, now)
    ordered = sorted(zip(clips, scores), key=lambda p: p[1], reverse=True)
    return ordered[: max(top_n, 0)]
