export type Platform = "tiktok" | "youtube" | "instagram" | "twitter" | "reddit";
export type Timeframe = "24h" | "7d" | "30d" | "90d";

export interface RawClip {
  platform: Platform;
  id: string;
  url: string;
  author: string;
  caption: string;
  posted_at: string;
  views: number;
  likes: number;
  comments: number;
  shares: number | null;
  saves: number | null;
  thumbnail: string | null;
}

export interface ContentDNA {
  clip_id: string;
  source_url: string;
  platform: Platform;
  virality_score: number;
  posted_at: string;
  niche: string;
  hook: {
    type: string;
    duration_seconds: number;
    text_verbatim: string;
    delivery: string;
  };
  format: {
    type: string;
    length_seconds: number;
    pacing: string;
    cut_frequency: string;
    caption_style: string;
  };
  emotion: { primary: string; secondary: string | null; intensity: number };
  structure: {
    act_1_hook: string;
    act_2_body: string;
    act_3_close: string;
    loop_factor: boolean;
  };
  cta: { type: string; placement: string; text_verbatim: string };
  replication_notes: string;
  pattern_tags: string[];
}

export interface SearchResult {
  clip: RawClip;
  dna: ContentDNA | null;
  virality_score: number;
}

export interface SearchRequest {
  query: string;
  platforms: Platform[];
  timeframe: Timeframe;
  top_n?: number;
}

export interface PatternStat {
  tag: string;
  count: number;
  /** Share of analysed clips (0..1) carrying the tag. Optional; derived from count when absent. */
  frequency?: number;
  /** Mean virality score (0..1) of the clips carrying the tag; null/absent when unscored. */
  avg_virality?: number | null;
}

export interface SearchResponse {
  results: SearchResult[];
  errors: string[];
  /** Phase 2: cross-clip pattern aggregation. Absent on older backends. */
  patterns?: PatternStat[];
}

export interface SavedItem {
  id: string;
  clip: RawClip;
  dna: ContentDNA;
  platform: Platform;
  niche: string;
  score: number;
  created_at: string;
  note: string | null;
}

export const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

/** Error thrown for non-2xx responses. `body` is the parsed JSON body when available. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: unknown,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** User-facing message for an error caught from the API client. */
export function userMessage(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 404) return "Not found";
    if (e.status === 422) {
      if (Array.isArray(e.detail)) {
        return (e.detail as { msg?: string }[]).map((d) => d.msg).join("; ");
      }
      if (typeof e.detail === "string") return e.detail;
      return "Some of the information you entered isn't valid.";
    }
    if (e.status >= 500) return "The server had a problem. Please try again.";
    if (typeof e.detail === "string" && e.detail && !/^\d{3}:/.test(e.detail) && !/^[{[]/.test(e.detail)) {
      return e.detail;
    }
    return "Something went wrong. Please try again.";
  }
  if (e instanceof TypeError || (e instanceof Error && e.name === "TypeError")) {
    return "Can't reach the server. Check your connection and try again.";
  }
  if (e instanceof Error) return e.message;
  return "Something went wrong. Please try again.";
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    let raw: unknown = undefined;
    try {
      const body = await res.json();
      raw = body.detail ?? body;
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, raw, `${res.status}: ${detail}`);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

const DEFAULT_SEARCH_TIMEOUT_MS = 90_000;
const envSearchTimeout = Number(process.env.NEXT_PUBLIC_SEARCH_TIMEOUT_MS);

/** Client-side timeout for /api/search (ms). Override with NEXT_PUBLIC_SEARCH_TIMEOUT_MS. */
export const SEARCH_TIMEOUT_MS =
  Number.isFinite(envSearchTimeout) && envSearchTimeout > 0 ? envSearchTimeout : DEFAULT_SEARCH_TIMEOUT_MS;

/** Thrown by `search()` when the request is aborted because it exceeded its timeout. */
export class SearchTimeoutError extends Error {
  constructor(message = "Search took too long. Please try again.") {
    super(message);
    this.name = "SearchTimeoutError";
  }
}

export async function search(
  body: SearchRequest,
  opts?: { timeoutMs?: number; signal?: AbortSignal },
): Promise<SearchResponse> {
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, opts?.timeoutMs ?? SEARCH_TIMEOUT_MS);
  const external = opts?.signal;
  const onExternalAbort = () => controller.abort();
  if (external) {
    if (external.aborted) controller.abort();
    else external.addEventListener("abort", onExternalAbort, { once: true });
  }
  try {
    return await request<SearchResponse>("/api/search", {
      method: "POST",
      body: JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (e) {
    if (timedOut) throw new SearchTimeoutError("Search took too long. Please try again.");
    throw e;
  } finally {
    clearTimeout(timer);
    external?.removeEventListener("abort", onExternalAbort);
  }
}

export function saveToLibrary(result: SearchResult, note?: string): Promise<SavedItem> {
  if (!result.dna) return Promise.reject(new Error("No ContentDNA to save for this clip"));
  return request<SavedItem>("/api/library", {
    method: "POST",
    body: JSON.stringify({
      clip: result.clip,
      dna: result.dna,
      virality_score: result.virality_score,
      note: note ?? null,
    }),
  });
}

export interface LibraryResponse {
  items: SavedItem[];
  total: number;
  page: number;
  page_size: number;
  patterns?: PatternStat[];
}

/** First page of the library (server default page size). Use `searchLibrary` in lib/api/phase2 for filters. */
export async function listLibrary(): Promise<SavedItem[]> {
  const data = await request<LibraryResponse | SavedItem[]>("/api/library");
  return Array.isArray(data) ? data : data.items; // Phase 1 backends returned a bare array
}

export function deleteFromLibrary(id: string): Promise<void> {
  return request<void>(`/api/library/${encodeURIComponent(id)}`, { method: "DELETE" });
}
