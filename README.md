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

## Phase 2 status: PDF export

PDF export is implemented with `fpdf2` (pure Python, no system dependencies):

- `GET /api/reports/{id}/pdf` renders the latest successful run (404 for an unknown report; a report with no runs yet still yields a valid PDF).
- `GET /api/library/pdf` exports saved clips; `ids=a,b` selects items, and `q`, `platform`, `min_score`, `tags`, `dna.<path>=<value>` filter the collection. An empty result is still a valid PDF.
- Frontend: `components/ExportButton.tsx` (loading and error states) and `lib/api/exports.ts` (`exportUrl`).

Other Phase 2 items are tracked in `docs/PRD.md`.

## TODO(apify): TikTok fallback

TikTok Research API access needs approval (PRD §12 Q2). Until `TIKTOK_RESEARCH_TOKEN` is set, the TikTok connector falls back to a stub (`ApifyTikTokFallback` in `backend/app/connectors/tiktok.py`) that raises a clear "unavailable" error, which is reported in `errors[]`. **TODO(apify):** implement the fallback using an Apify TikTok scraper actor and `APIFY_TOKEN`.

## Deploy (Vercel + Neon)

The backend deploys to Vercel as a single serverless FastAPI function, with Neon Postgres as the database.

1. Create a Neon database and copy its connection string (`postgres://...?sslmode=require`). The app rewrites it for asyncpg automatically.
2. Import the repo in Vercel and set the project **Root Directory** to `backend/`.
3. Set these environment variables:
   - `DATABASE_URL`: the Neon connection string
   - `CRON_SECRET`: a long random string; Vercel Cron sends it as `Authorization: Bearer <secret>`
   - `CORS_ORIGINS`: a JSON list, e.g. `["https://viral-content-agent-devwocs-projects.vercel.app"]`
   - `ANTHROPIC_API_KEY`
   - `YOUTUBE_API_KEY`
   - `TIKTOK_RESEARCH_TOKEN` (optional)
4. Deploy. Tables are created lazily on first database use.

The in-process APScheduler is disabled on Vercel (unless `SCHEDULER_ENABLED` is set explicitly). Scheduled reports instead run from a Vercel Cron job that calls `GET /api/cron/run-due-reports` once a day (`0 6 * * *`, the most frequent schedule the Hobby plan allows), so reports are generated daily at that time.
