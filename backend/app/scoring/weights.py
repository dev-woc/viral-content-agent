"""Per-platform signal weights. Keys: shares, velocity, comments. Renormalized when a signal is missing."""

WEIGHTS: dict[str, dict[str, float]] = {
    "tiktok": {"shares": 0.5, "velocity": 0.3, "comments": 0.2},
    # YouTube does not expose shares; the scorer reweights onto likes/comments.
    "youtube": {"shares": 0.4, "velocity": 0.35, "comments": 0.25},
}
DEFAULT_WEIGHTS = {"shares": 0.4, "velocity": 0.35, "comments": 0.25}

# When shares are unavailable, the "shares" weight is re-expressed via likes ratio.
# (likes/views is used as a proxy signal in place of shares/views.)
