# Platform connectors (Phase 2)

All connectors subclass `PlatformConnector`, return `RawClip`s, and are registered in
`app.connectors.base` under lowercase keys. Importing `app.connectors` registers
`instagram`, `twitter` and `reddit` (plus the existing `youtube`/`tiktok` via their modules).
Use `get_connector("reddit")` etc. Credentials come from env vars or `backend/.env`.

Settings live in `app/config.py` (`get_settings()`); see `backend/.env.example` for every variable.
HTTP 429 raises `ConnectorRateLimited` (a `ConnectorUnavailable` subclass with `.retry_after` seconds when the
API sends `Retry-After`). Other HTTP errors let `httpx.HTTPStatusError` propagate (same as YouTube/TikTok).
The search graph records either as a per-platform error without failing the other platforms.
Missing credentials raise `ConnectorUnavailable` (Instagram routes through a stubbed fallback,
like TikTok's Apify fallback).

## Instagram Reels (`instagram`)
- Env: `INSTAGRAM_ACCESS_TOKEN`, `INSTAGRAM_USER_ID`; optional `INSTAGRAM_DISCOVERY_USERNAMES` (comma list).
- Uses Graph API `ig_hashtag_search` + `top_media`, and `business_discovery` for the listed usernames
  (caption must contain the query words). Only Reels / video media kept; filtered to the timeframe client-side.
- **Gaps:** needs a Business/Creator IG account linked to a Facebook Page, a Meta app, and app review for
  Instagram Public Content Access. Hashtag search: 30 unique hashtags per user per 7 days. No view counts
  are exposed, so `views=0`; `shares`/`saves` are `None`. Apify fallback is a stub.

## Twitter/X (`twitter`)
- Env: `TWITTER_BEARER_TOKEN`; optional `TWITTER_TIMELINE_USER_IDS` (numeric ids, comma list).
- Uses v2 `tweets/search/recent` (`has:videos -is:retweet`) and `users/:id/tweets`; keeps video/animated_gif.
  `views` = media view_count (fallback impression_count), `shares` = retweets + quotes, `saves` = bookmarks.
- **Gaps:** API tier/paid access limits volume; recent search covers only 7 days (longer timeframes are clamped).

## Reddit (`reddit`)
- Env: `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT`; optional `REDDIT_SUBREDDITS` (comma list).
- OAuth client credentials, then `/search` (or `/r/<sub>/search?restrict_sr=1`). Keeps native video, GIFs
  (`.gif/.gifv/.mp4`) and v.redd.it / gfycat / redgifs links. `likes`=score, `shares`=crossposts, `views=0`.
- **Gaps:** app registration and API terms; ~100 req/min limit; no view counts.

## Integration notes
- **Ranking gap:** `app/agent/graph.py` drops clips with `views <= 0`, and Instagram/Reddit usually report
  no views, so those clips are fetched but filtered out before ranking until the ranker uses an engagement
  fallback (outside the connectors' ownership).
- Tests: `cd backend && python3 -m pytest tests/connectors tests/test_connectors_phase2.py` (HTTP mocked with respx).
- `app/models/clip.py` `Platform` literal still lists only tiktok/youtube. `app.connectors.build_clip`
  works around it; extend the literal (and `app/config.py`/`main.py` if desired) and the workaround can go.
