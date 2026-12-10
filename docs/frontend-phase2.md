# Frontend Phase 2

Pages: `/reports` (list + "New report" form), `/reports/[id]` (latest run), `/library` (search, filters, export). All API calls live in `frontend/lib/api/phase2.ts`; base URL is `NEXT_PUBLIC_API_URL`.

## Reports API (implemented in `backend/app/api/reports.py`)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/reports` | list of report configs |
| POST | `/api/reports` | body `ReportCreate`: `name, niche, keywords[], accounts[], platforms[], frequency (daily/weekly/monthly), delivery: {email: []}, enabled`. At least one platform and one keyword or account; emails validated. FastAPI 422 is shown per field |
| GET / PATCH / DELETE | `/api/reports/{id}` | PATCH is partial |
| POST | `/api/reports/{id}/run` | run now; returns the run (with payload) |
| GET | `/api/reports/{id}/runs` | run history, newest first, without payload |
| GET | `/api/reports/{id}/runs/{run_id}` | one run with payload |

Raw run payload: `{exec_summary, generated_at, top_clips: [{rank, clip, virality_score, dna}], patterns, pattern_delta: {new, dropped, rising, falling}, errors}`. `status` is `ok | error` (an error run's payload is `{error}`), `delivery_status` is `pending | sent | skipped | failed`. `normalizePayload` in `phase2.ts` converts this to the shapes `PatternPanel` and `PatternDeltaPanel` expect (`tag`/`count`; `fading` = falling + dropped; `change` as a relative fraction). There is no `/latest` or PDF endpoint for reports: the client takes the first entry of `/runs`.

## Other assumed endpoints (library; not part of the reports backend)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/library` | query: `q, platform, min_score (0..1), tags (comma list), dna.<field>=<value>, page (1-based), page_size`; returns `{items, total, page, page_size, patterns?}`. A bare array (Phase 1) is still accepted |
| GET | `/api/library/fields` | `{fields: [{name, facets: [{value, count}]}]}` (a bare array also accepted); `name` is a dotted ContentDNA path such as `hook.type` |
| GET | `/api/library/pdf?ids=a,b` | PDF for the given saved-item ids (also used per item with one id) |
| DELETE | `/api/library/{id}` | existing Phase 1 route |
| POST | `/api/search` | response may now include optional `patterns: [{tag, count, frequency?}]` |

Other assumed values:

- Platforms: `tiktok, instagram, youtube, twitter, reddit`.
- `frequency` on a pattern is a 0..1 share of clips. If it is absent, the UI derives it from `count` and the number of clips.

## Frontend commands

`npm run lint`, `npm run typecheck`, `npm test` (Vitest + React Testing Library, fetch mocked, no live backend), `npm run build`.
