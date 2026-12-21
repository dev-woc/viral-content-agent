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
  userMessage,
} from "@/lib/api";

export { ApiError, userMessage };
export type { PatternStat };

export type Platform5 = "tiktok" | "instagram" | "youtube" | "twitter" | "reddit";
export const ALL_PLATFORMS: { value: Platform5; label: string }[] = [
  { value: "tiktok", label: "TikTok" },
  { value: "instagram", label: "Instagram Reels" },
  { value: "youtube", label: "YouTube Shorts" },
  { value: "twitter", label: "Twitter / X" },
  { value: "reddit", label: "Reddit" },
];

export type Frequency = "daily" | "weekly" | "monthly";
export const FREQUENCIES: Frequency[] = ["daily", "weekly", "monthly"];

/* ---------------------------------------------------------------- reports */

export interface ReportCreate {
  name: string;
  niche: string;
  keywords: string[];
  accounts: string[];
  platforms: Platform5[];
  frequency: Frequency;
  delivery: { email: string[] };
  enabled?: boolean;
}

export interface ReportConfig extends Required<Omit<ReportCreate, "enabled">> {
  id: string;
  enabled: boolean;
  next_run_at: string | null;
  last_run_at: string | null;
  created_at: string | null;
}

/** Item shape the PatternDeltaPanel renders. */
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

/** Normalised run payload (see `normalizePayload`). */
export interface ReportPayload {
  executive_summary: string;
  generated_at: string;
  top_clips: SearchResult[];
  patterns: PatternStat[];
  pattern_delta: PatternDelta;
  errors: string[];
}

export interface ReportRun {
  id: string;
  report_id: string;
  status: "ok" | "error";
  delivery_status: "pending" | "sent" | "skipped" | "failed";
  delivery_error: string | null;
  created_at: string;
  payload: ReportPayload | null;
  /** Build error message when status is "error". */
  error: string | null;
}

type Raw = Record<string, unknown>;
const num = (v: unknown): number | undefined => (typeof v === "number" ? v : undefined);

function patternTag(p: Raw): string {
  for (const k of ["tag", "pattern", "name", "label", "key", "id"]) {
    if (p[k] !== undefined && p[k] !== null) return String(p[k]);
  }
  return JSON.stringify(p);
}

function weight(p: Raw): number | undefined {
  return num(p.share) ?? num(p.frequency) ?? num(p.count) ?? num(p.score) ?? num(p.prevalence);
}

function toStat(p: Raw): PatternStat {
  const freq = num(p.frequency);
  return { tag: patternTag(p), count: num(p.count) ?? weight(p) ?? 0, ...(freq !== undefined && freq <= 1 ? { frequency: freq } : {}) };
}

function toDeltaItem(p: Raw): PatternDeltaItem {
  const current = weight(p);
  const previous = num(p.previous);
  let change: number | undefined;
  if (previous && previous !== 0 && num(p.change) !== undefined) change = (num(p.change) as number) / previous;
  return {
    tag: patternTag(p),
    ...(current !== undefined ? { current } : {}),
    ...(previous !== undefined ? { previous } : {}),
    ...(change !== undefined ? { change } : {}),
  };
}

/**
 * Convert the backend run payload (`exec_summary`, `top_clips[{rank,clip,virality_score,dna}]`,
 * `pattern_delta{new,dropped,rising,falling}`, free-form pattern dicts) into the shapes the UI
 * components consume. "Fading" combines falling and dropped patterns.
 */
export function normalizePayload(raw: Raw | null | undefined): ReportPayload | null {
  if (!raw || typeof raw.exec_summary !== "string") return null;
  const list = (v: unknown): Raw[] => (Array.isArray(v) ? (v as unknown[]).map((x) => (typeof x === "object" && x ? (x as Raw) : { pattern: String(x) })) : []);
  const delta = (raw.pattern_delta ?? {}) as Raw;
  return {
    executive_summary: raw.exec_summary,
    generated_at: String(raw.generated_at ?? ""),
    top_clips: list(raw.top_clips) as unknown as SearchResult[],
    patterns: list(raw.patterns).map(toStat),
    pattern_delta: {
      new: list(delta.new).map(toDeltaItem),
      rising: list(delta.rising).map(toDeltaItem),
      fading: [...list(delta.falling), ...list(delta.dropped)].map(toDeltaItem),
    },
    errors: Array.isArray(raw.errors) ? (raw.errors as string[]) : [],
  };
}

interface RawRun {
  id: string;
  report_id: string;
  status: "ok" | "error";
  delivery_status: ReportRun["delivery_status"];
  delivery_error: string | null;
  created_at: string;
  payload?: Raw | null;
}

function toRun(r: RawRun): ReportRun {
  const failed = r.status === "error";
  return {
    id: r.id,
    report_id: r.report_id,
    status: r.status,
    delivery_status: r.delivery_status,
    delivery_error: r.delivery_error,
    created_at: r.created_at,
    payload: failed ? null : normalizePayload(r.payload),
    error: failed ? String((r.payload as Raw | undefined)?.error ?? "Run failed") : null,
  };
}

const rp = (id: string) => `/api/reports/${encodeURIComponent(id)}`;

export function listReports(): Promise<ReportConfig[]> {
  return request<ReportConfig[]>("/api/reports");
}
export function getReport(id: string): Promise<ReportConfig> {
  return request<ReportConfig>(rp(id));
}
export function createReport(body: ReportCreate): Promise<ReportConfig> {
  return request<ReportConfig>("/api/reports", { method: "POST", body: JSON.stringify(body) });
}
export function deleteReport(id: string): Promise<void> {
  return request<void>(rp(id), { method: "DELETE" });
}
export async function runReportNow(id: string): Promise<ReportRun> {
  return toRun(await request<RawRun>(`${rp(id)}/run`, { method: "POST" }));
}
/** Run history, newest first (payload omitted by the backend). */
export function listReportRuns(id: string): Promise<Omit<RawRun, "payload">[]> {
  return request(`${rp(id)}/runs`);
}
/** Latest run with its payload, or null if the report has never run. */
export async function getLatestReportRun(id: string): Promise<ReportRun | null> {
  const runs = await listReportRuns(id);
  if (runs.length === 0) return null;
  return toRun(await request<RawRun>(`${rp(id)}/runs/${encodeURIComponent(runs[0].id)}`));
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
