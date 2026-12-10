from app.scoring.virality import rank, score_clips
from tests.conftest import make_clip


def test_higher_shares_ratio_scores_higher():
    lo = make_clip("lo", shares=5)
    hi = make_clip("hi", shares=500)
    s = score_clips([lo, hi])
    assert s[1] > s[0]


def test_higher_velocity_scores_higher():
    # Same shares/comments ratios; only views velocity differs.
    slow = make_clip("slow", views=1000, hours=100, shares=10, comments=10, likes=50)
    fast = make_clip("fast", views=100000, hours=2, shares=1000, comments=1000, likes=5000)
    s = score_clips([slow, fast])
    assert s[1] > s[0]


def test_missing_shares_and_bounds():
    clips = [
        make_clip("a", platform="youtube", shares=None, likes=10),
        make_clip("b", platform="youtube", shares=None, likes=900, comments=100),
        make_clip("c", platform="tiktok", shares=20),
    ]
    scores = score_clips(clips)
    assert all(0.0 <= s <= 1.0 for s in scores)
    assert scores[1] > scores[0]


def test_single_clip_no_division_error():
    assert 0.0 <= score_clips([make_clip()])[0] <= 1.0
    assert score_clips([make_clip(views=0, likes=0, comments=0, shares=0)]) == [0.0]
    assert score_clips([]) == []


def test_rank_sorted_and_limited():
    clips = [make_clip(str(i), shares=i * 10) for i in range(1, 8)]
    out = rank(clips, top_n=3)
    assert len(out) == 3
    scores = [s for _, s in out]
    assert scores == sorted(scores, reverse=True)
    assert out[0][0].id == "7"
