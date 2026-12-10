# Frontend Phase 2

Pages: `/reports` (list + "New report" form), `/reports/[id]` (latest run), `/library` (search, filters, export). All API calls live in `frontend/lib/api/phase2.ts`; base URL is `NEXT_PUBLIC_API_URL`.

## Assumed backend endpoints

The endpoint contract was not included in my task brief, so these shapes are **assumptions** inferred from the PRD and the Phase 1 API. If the backend differs, only `lib/api/phase2.ts` (and `lib/libraryUrl.ts` for URL params) should need changes.

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/reports` | `ReportConfig[]` |
| POST | `/api/reports` | body `ReportCreate`: `name, niche, keywords[], accounts[], platforms[], frequency, recipients[]`; returns `ReportConfig` (adds `id`, `next_run_at`). FastAPI-style 422 `{detail:[{loc,msg}]}` is shown per field |
| GET | `/api/reports/{id}` | `ReportConfig` |
| DELETE | `/api/reports/{id}` | 204 |
| POST | `/api/reports/{id}/run` | run now; returns `ReportRun` |
| GET | `/api/reports/{id}/latest` | `ReportRun`: `{id, report_id, status, created_at, payload, error?}` |
| GET | `/api/reports/{id}/pdf` | PDF, used as a plain download link |
| GET | `/api/library` | query: `q, platform, min_score (0..1), tags (comma list), dna.<field>=<value>, page (1-based), page_size`; returns `{items, total, page, page_size, patterns?}`. A bare array (Phase 1) is still accepted |
| GET | `/api/library/fields` | `{fields: [{name, facets: [{value, count}]}]}` (a bare array also accepted); `name` is a dotted ContentDNA path such as `hook.type` |
| GET | `/api/library/pdf?ids=a,b` | PDF for the given saved-item ids (also used per item with one id) |
| DELETE | `/api/library/{id}` | existing Phase 1 route |
| POST | `/api/search` | response may now include optional `patterns: [{tag, count, frequency?}]` |

Other assumed values:

- `frequency`: `daily | weekly | biweekly | monthly`.
- Platforms: `tiktok, instagram, youtube, twitter, reddit`.
- `ReportRun.payload`: `{executive_summary, top_clips: SearchResult[], patterns: PatternStat[], pattern_delta?: {new, rising, fading}}`. Each delta item is `{tag, current?, previous?, change?}`, where `change` is a relative fraction (0.4 = +40%).
- `frequency` on a pattern is a 0..1 share of clips. If it is absent, the UI derives it from `count` and the number of clips.

## Frontend commands

`npm run lint`, `npm run typecheck`, `npm test` (Vitest + React Testing Library, fetch mocked, no live backend), `npm run build`.
