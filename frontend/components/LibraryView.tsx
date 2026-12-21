"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import ContentDNACard from "@/components/ContentDNACard";
import LibraryFilters from "@/components/LibraryFilters";
import PatternPanel from "@/components/PatternPanel";
import { deleteFromLibrary } from "@/lib/api";
import {
  getLibraryFields,
  libraryItemPdfUrl,
  libraryPdfUrl,
  searchLibrary,
  type LibraryField,
  type LibraryPage,
  type LibraryQuery,
} from "@/lib/api/phase2";
import { PAGE_SIZE, parseLibraryParams, serializeLibraryParams, toggleTag } from "@/lib/libraryUrl";

/** Whether any filter (other than pagination) is currently applied to the library query. */
export function hasActiveFilters(query: LibraryQuery): boolean {
  return Boolean(
    query.q?.trim() ||
      query.platform ||
      (query.minScore ?? 0) > 0 ||
      query.tags?.length ||
      Object.keys(query.dna ?? {}).length,
  );
}

/** "1 saved clip" / "N saved clips". */
export function pluralizeClips(n: number): string {
  return n === 1 ? "1 saved clip" : `${n} saved clips`;
}

/**
 * Library browser. State lives in the URL: `search` is the current query string
 * and `onNavigate` replaces it (the page wires this to the Next router).
 */
export default function LibraryView({
  search,
  onNavigate,
}: {
  search: string;
  onNavigate: (qs: string) => void;
}) {
  const query = useMemo(() => parseLibraryParams(new URLSearchParams(search)), [search]);
  const [data, setData] = useState<LibraryPage | null>(null);
  const [fields, setFields] = useState<LibraryField[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string[]>([]);

  useEffect(() => {
    getLibraryFields()
      .then(setFields)
      .catch(() => setFields([])); // filter builder is optional; the list still works
  }, []);

  useEffect(() => {
    let cancelled = false;
    setError(null);
    setData(null);
    searchLibrary({ ...query, pageSize: PAGE_SIZE })
      .then((d) => !cancelled && setData(d))
      .catch((e) => !cancelled && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      cancelled = true;
    };
  }, [query]);

  const update = (patch: Partial<LibraryQuery>, keepPage = false) =>
    onNavigate(serializeLibraryParams({ ...query, ...patch, page: keepPage ? patch.page : 1 }));

  const remove = async (id: string) => {
    try {
      await deleteFromLibrary(id);
      setData((d) => (d ? { ...d, items: d.items.filter((i) => i.id !== id), total: d.total - 1 } : d));
      setSelected((s) => s.filter((x) => x !== id));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / (data.page_size || PAGE_SIZE))) : 1;
  const page = query.page ?? 1;
  const filtersActive = hasActiveFilters(query);

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Library</h1>
      <LibraryFilters query={query} fields={fields} onChange={(p) => update(p)} />
      <PatternPanel
        patterns={data?.patterns}
        title="Patterns in results"
        selectedTags={query.tags}
        onTagClick={(tag) => update({ tags: toggleTag(query.tags, tag) })}
        totalClips={data?.total}
      />

      {error && (
        <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}
      {data === null && !error && <p className="text-sm text-gray-600">Loading…</p>}

      {data && (
        <>
          {data.total === 0 && !filtersActive ? (
            <p className="text-sm text-gray-600">
              Your library is empty. Save clips from Search to collect their ContentDNA here{" "}
              <Link href="/" className="text-blue-700 hover:underline">
                Go to Search
              </Link>
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <span>{pluralizeClips(data.total)}</span>
                {data.items.length > 0 &&
                  (selected.length > 0 ? (
                    <a
                      href={libraryPdfUrl(selected)}
                      className="inline-flex min-h-[44px] items-center rounded bg-blue-700 px-3 py-1 text-white"
                    >
                      Export PDF ({selected.length})
                    </a>
                  ) : (
                    <button disabled className="inline-flex min-h-[44px] items-center rounded bg-blue-700 px-3 py-1 text-white opacity-50">
                      Export PDF
                    </button>
                  ))}
              </div>
              {data.items.length === 0 ? (
                <>
                  <p className="text-sm text-gray-600">No clips match these filters</p>
                  <button
                    type="button"
                    onClick={() => onNavigate("")}
                    className="min-h-[44px] rounded border px-4"
                  >
                    Clear filters
                  </button>
                </>
              ) : (
                data.items.map((it) => (
                  <div key={it.id} className="rounded-lg border bg-white p-4">
                    <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
                      <label className="flex min-w-0 items-start gap-2">
                        <input
                          type="checkbox"
                          aria-label={`Select ${it.clip.caption || it.clip.url}`}
                          checked={selected.includes(it.id)}
                          onChange={() => setSelected((s) => toggleTag(s, it.id))}
                          className="mt-1"
                        />
                        <span className="min-w-0 break-words">
                          <a
                            href={it.clip.url}
                            target="_blank"
                            rel="noreferrer"
                            className="font-medium text-blue-700 hover:underline"
                          >
                            {it.clip.caption || it.clip.url}
                          </a>
                          <span className="block text-xs text-gray-600">
                            {it.platform} · {it.niche} · score {(it.score * 100).toFixed(0)}
                          </span>
                        </span>
                      </label>
                      <div className="flex shrink-0 gap-1 text-sm">
                        <a href={libraryItemPdfUrl(it.id)} className="inline-flex min-h-[44px] items-center px-2 text-blue-700 hover:underline">
                          PDF
                        </a>
                        <button
                          onClick={() => remove(it.id)}
                          className="inline-flex min-h-[44px] items-center px-2 text-red-700 hover:underline"
                        >
                          Remove
                        </button>
                      </div>
                    </div>
                    <ContentDNACard dna={it.dna} />
                  </div>
                ))
              )}
              {totalPages > 1 && (
                <nav aria-label="Pagination" className="flex items-center justify-between text-sm">
                  <button
                    disabled={page <= 1}
                    onClick={() => update({ page: page - 1 }, true)}
                    className="min-h-[44px] rounded border px-4 disabled:opacity-50"
                  >
                    Previous
                  </button>
                  <span>
                    Page {page} of {totalPages}
                  </span>
                  <button
                    disabled={page >= totalPages}
                    onClick={() => update({ page: page + 1 }, true)}
                    className="min-h-[44px] rounded border px-4 disabled:opacity-50"
                  >
                    Next
                  </button>
                </nav>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
