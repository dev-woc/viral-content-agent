import type { Platform } from "@/lib/api";

/** Human-readable platform names, used in user-facing messages. */
export const PLATFORM_LABELS: Record<Platform, string> = {
  tiktok: "TikTok",
  youtube: "YouTube Shorts",
  instagram: "Instagram",
  twitter: "Twitter / X",
  reddit: "Reddit",
};

export type ParsedSourceError =
  | { kind: "source"; platform: Platform }
  | { kind: "extract"; platform: string }
  | { kind: "unknown" };

// Formats produced by backend/app/agent/graph.py:
//   "<platform>: <ErrorClass>: <msg>"             (fetch failure for a source)
//   "extract <platform>:<id>: <ErrorClass>: <msg>" (per-clip analysis failure)
const SOURCE_RE = /^(tiktok|youtube|instagram|twitter|reddit): /;
const EXTRACT_RE = /^extract (\w+):/;

export function parseSourceError(raw: string): ParsedSourceError {
  const src = SOURCE_RE.exec(raw);
  if (src) return { kind: "source", platform: src[1] as Platform };
  const ext = EXTRACT_RE.exec(raw);
  if (ext) return { kind: "extract", platform: ext[1] };
  return { kind: "unknown" };
}

export const EXTRACT_MESSAGE = "Some clips couldn't be analysed.";
export const UNKNOWN_MESSAGE = "A source had a problem. Please try again later.";

/**
 * Map raw backend error strings to de-duplicated, user-facing messages.
 * Raw strings are only ever sent to console.warn, never returned.
 */
export function friendlySourceErrors(errors: string[]): string[] {
  const out: string[] = [];
  const add = (msg: string) => {
    if (!out.includes(msg)) out.push(msg);
  };
  for (const raw of errors) {
    console.warn("[search] source error:", raw);
    const parsed = parseSourceError(raw);
    if (parsed.kind === "source") add(`${PLATFORM_LABELS[parsed.platform]} isn't available right now.`);
    else if (parsed.kind === "extract") add(EXTRACT_MESSAGE);
    else add(UNKNOWN_MESSAGE);
  }
  return out;
}

/** Platforms whose fetch failed outright (extract/unknown errors are ignored). */
export function failedPlatforms(errors: string[]): Platform[] {
  const out: Platform[] = [];
  for (const raw of errors) {
    const parsed = parseSourceError(raw);
    if (parsed.kind === "source" && !out.includes(parsed.platform)) out.push(parsed.platform);
  }
  return out;
}
