import { buildLibraryQuery, type LibraryQuery, type Platform5 } from "@/lib/api/phase2";

export const PAGE_SIZE = 20;

/** Parse the browser URL search params into a LibraryQuery. */
export function parseLibraryParams(sp: URLSearchParams): LibraryQuery {
  const dna: Record<string, string> = {};
  sp.forEach((value, key) => {
    if (key.startsWith("dna.") && key.length > 4 && value !== "") dna[key.slice(4)] = value;
  });
  const minScore = Number(sp.get("min_score"));
  const page = Number(sp.get("page"));
  return {
    q: sp.get("q") ?? "",
    platform: (sp.get("platform") ?? "") as Platform5 | "",
    minScore: Number.isFinite(minScore) && minScore > 0 ? minScore : 0,
    tags: (sp.get("tags") ?? "").split(",").filter(Boolean),
    dna,
    page: Number.isInteger(page) && page > 1 ? page : 1,
  };
}

/** Serialise a LibraryQuery to the URL query string (no page_size: it is a fixed UI constant). */
export function serializeLibraryParams(q: LibraryQuery): string {
  return buildLibraryQuery({ ...q, pageSize: undefined });
}

export function toggleTag(tags: string[] | undefined, tag: string): string[] {
  const cur = tags ?? [];
  return cur.includes(tag) ? cur.filter((t) => t !== tag) : [...cur, tag];
}
