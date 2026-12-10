/**
 * Typed client for the Phase 2 REST endpoints (scheduled reports, pattern
 * aggregation, library search/filter/export). See docs/frontend-phase2.md.
 */
import {
  ApiError,
  BASE,
  request,
  type ContentDNA,
  type PatternStat,
  type RawClip,
  type SearchResult,
} from "@/lib/api";

export { ApiError };
export type { PatternStat };

export type Platform5 = "tiktok" | "instagram" | "youtube" | "twitter" | "reddit";
export const ALL_PLATFORMS: { value: Platform5; label: string }[] = [
  { value: "tiktok", label: "TikTok" },
  { value: "instagram", label: "Instagram Reels" },
  { value: "youtube", label: "YouTube Shorts" },
  { value: "twitter", label: "Twitter / X" },
  { value: "reddit", label: "Reddit" },
];

export type Frequency = "daily" | "weekly" | "biweekly" | "monthly";
export const FREQUENCIES: Frequency[] = ["daily", "weekly", "biweekly", "monthly"];

/* ---------------------------------------------------------------- reports */

export interface ReportCreate {
  name: string;
  niche: string;
  keywords: string[];
  accounts: string[];
  platforms: Platform5[];
  frequency: Frequency;
  recipients: string[];
}

export interface ReportConfig extends ReportCreate {
  id: string;
  next_run_at: string | null;
  last_run_at?: string | null;
  created_at?: string;
}

export interface PatternDeltaItem {
  tag: string;
  current?: number;
  previous?: number;
  /** Relative change, e.g. 0.4 = +40%. */
  change?: number;
}

export interface PatternDelta {
  new: PatternDeltaItem[];
  rising: PatternDeltaItem[];
  fading: PatternDeltaItem[];
}

export interface ReportPayload {
  executive_summary: string;
  top_clips: SearchResult[];
  patterns: PatternStat[];
  pattern_delta?: PatternDelta | null;
}

export interface ReportRun {
  id: string;
  report_id: string;
  status: "pending" | "running" | "completed" | "failed";
  created_at: string;
  payload: ReportPayload | null;
  error?: string | null;
}

export function listReports(): Promise<ReportConfig[]> {
  return request<ReportConfig[]>("/api/reports");
}
export function getReport(id: string): Promise<ReportConfig> {
  return request<ReportConfig>(`/api/reports/${encodeURIComponent(id)}`);
}
export function createReport(body: ReportCreate): Promise<ReportConfig> {
  return request<ReportConfig>("/api/reports", { method: "POST", body: JSON.stringify(body) });
}
export function deleteReport(id: string): Promise<void> {
  return request<void>(`/api/reports/${encodeURIComponent(id)}`, { method: "DELETE" });
}
export function runReportNow(id: string): Promise<ReportRun> {
  return request<ReportRun>(`/api/reports/${encodeURIComponent(id)}/run`, { method: "POST" });
}
export function getLatestReportRun(id: string): Promise<ReportRun> {
  return request<ReportRun>(`/api/reports/${encodeURIComponent(id)}/latest`);
}
/** Absolute URL of the PDF for a report's latest run (use as an <a href>). */
export function reportPdfUrl(id: string): string {
  return `${BASE}/api/reports/${encodeURIComponent(id)}/pdf`;
}

/* ---------------------------------------------------------------- library */

export interface LibraryItem {
  id: string;
  clip: RawClip;
  dna: ContentDNA;
  platform: Platform5;
  niche: string;
  score: number;
  created_at: string;
  note: string | null;
}

export interface LibraryQuery {
  q?: string;
  platform?: Platform5 | "";
  minScore?: number;
  tags?: string[];
  /** ContentDNA field filters keyed by dotted field path, e.g. `hook.type`. */
  dna?: Record<string, string>;
  page?: number;
  pageSize?: number;
}

export interface LibraryPage {
  items: LibraryItem[];
  total: number;
  page: number;
  page_size: number;
  patterns?: PatternStat[];
}

export interface FieldFacet {
  value: string;
  count: number;
}
export interface LibraryField {
  /** Dotted path under ContentDNA, e.g. `hook.type`. Sent as `dna.<name>=`. */
  name: string;
  facets: FieldFacet[];
}

/** Build the query string for GET /api/library. Empty values are omitted. */
export function buildLibraryQuery(q: LibraryQuery): string {
  const p = new URLSearchParams();
  if (q.q?.trim()) p.set("q", q.q.trim());
  if (q.platform) p.set("platform", q.platform);
  if (q.minScore !== undefined && q.minScore > 0) p.set("min_score", String(q.minScore));
  if (q.tags?.length) p.set("tags", q.tags.join(","));
  for (const [field, value] of Object.entries(q.dna ?? {})) {
    if (field && value !== "") p.set(`dna.${field}`, value);
  }
  if (q.page && q.page > 1) p.set("page", String(q.page));
  if (q.pageSize) p.set("page_size", String(q.pageSize));
  return p.toString();
}

export async function searchLibrary(q: LibraryQuery = {}): Promise<LibraryPage> {
  const qs = buildLibraryQuery(q);
  const data = await request<LibraryPage | LibraryItem[]>(`/api/library${qs ? `?${qs}` : ""}`);
  // Backward compatible with the Phase 1 bare-array response.
  if (Array.isArray(data)) {
    return { items: data, total: data.length, page: 1, page_size: data.length };
  }
  return data;
}

export async function getLibraryFields(): Promise<LibraryField[]> {
  const data = await request<{ fields: LibraryField[] } | LibraryField[]>("/api/library/fields");
  return Array.isArray(data) ? data : data.fields;
}

/** PDF export for an explicit set of saved items (GET /api/library/pdf?ids=a,b). */
export function libraryPdfUrl(ids: string[]): string {
  return `${BASE}/api/library/pdf?${new URLSearchParams({ ids: ids.join(",") }).toString()}`;
}
/** PDF for a single saved item. */
export function libraryItemPdfUrl(id: string): string {
  return libraryPdfUrl([id]);
}

/* -------------------------------------------------------------- 422 helper */

export interface FieldErrors {
  /** field name -> messages; `_form` collects errors with no field. */
  [field: string]: string[];
}

/** Convert a FastAPI/Pydantic 422 `detail` array into per-field messages. */
export function parseValidationError(err: unknown): FieldErrors | null {
  if (!(err instanceof ApiError) || err.status !== 422) return null;
  const out: FieldErrors = {};
  const add = (k: string, m: string) => (out[k] ??= []).push(m);
  if (Array.isArray(err.detail)) {
    for (const d of err.detail as { loc?: (string | number)[]; msg?: string }[]) {
      const loc = (d.loc ?? []).filter((x) => x !== "body");
      add(loc.length ? String(loc[0]) : "_form", d.msg ?? "Invalid value");
    }
  } else {
    add("_form", typeof err.detail === "string" ? err.detail : "Validation failed");
  }
  return out;
}
