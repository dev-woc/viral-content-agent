# Viral Content Agent

Search TikTok and YouTube Shorts for viral clips, rank them by a virality score (views velocity, shares, comments), and use Claude to extract each clip's **ContentDNA** (hook, format, emotion, structure, CTA, replication notes, pattern tags). See [docs/PRD.md](docs/PRD.md).

- `backend/`: FastAPI + LangGraph (`START → fetch → rank → extract → END`), SQLAlchemy library storage.
- `frontend/`: Next.js (App Router, TypeScript, Tailwind).

## Run the backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env        # fill in ANTHROPIC_API_KEY, YOUTUBE_API_KEY, TIKTOK_RESEARCH_TOKEN
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Endpoints: `GET /health`, `POST /api/search`, `GET|POST /api/library`, `DELETE /api/library/{id}`.

A missing API key does not crash a search. The affected platform's error is returned in the response's `errors[]` and the other platforms still return results.

Tests (no network or LLM calls):

```bash
cd backend && .venv/bin/python -m pytest -q
```

## Run the frontend

```bash
cd frontend
cp .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:8000
npm ci
npm run dev                  # http://localhost:3000
```

## TODO(apify): TikTok fallback

TikTok Research API access needs approval (PRD §12 Q2). Until `TIKTOK_RESEARCH_TOKEN` is set, the TikTok connector falls back to a stub (`ApifyTikTokFallback` in `backend/app/connectors/tiktok.py`) that raises a clear "unavailable" error, which is reported in `errors[]`. **TODO(apify):** implement the fallback using an Apify TikTok scraper actor and `APIFY_TOKEN`.
