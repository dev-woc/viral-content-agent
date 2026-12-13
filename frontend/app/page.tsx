"use client";

import { useMemo, useState } from "react";
import PatternPanel from "@/components/PatternPanel";
import ResultsList from "@/components/ResultsList";
import SearchForm from "@/components/SearchForm";
import { search, SearchTimeoutError, type SearchRequest, type SearchResponse } from "@/lib/api";
import { failedPlatforms, friendlySourceErrors } from "@/lib/sourceErrors";

const LOADING_TEXT = "Searching and analysing clips… this can take a minute.";
const TIMEOUT_MESSAGE = "Search took too long. Please try again.";
const GENERIC_ERROR_MESSAGE = "Search failed. Please try again later.";
const ALL_FAILED_MESSAGE =
  "Search isn't available yet: none of the selected sources could be reached. Try again later.";

export default function Home() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [lastReq, setLastReq] = useState<SearchRequest | null>(null);

  const run = async (req: SearchRequest) => {
    setLastReq(req);
    setLoading(true);
    setError(null);
    setData(null);
    try {
      setData(await search(req));
    } catch (e) {
      if (e instanceof SearchTimeoutError) {
        setError(TIMEOUT_MESSAGE);
      } else {
        console.warn("[search] request failed:", e);
        setError(GENERIC_ERROR_MESSAGE);
      }
    } finally {
      setLoading(false);
    }
  };

  // Raw backend error strings are mapped here and never rendered directly.
  const sourceMessages = useMemo(() => (data ? friendlySourceErrors(data.errors) : []), [data]);

  const allFailed = useMemo(() => {
    if (!data || !lastReq || data.results.length > 0) return false;
    const failed = failedPlatforms(data.errors);
    return lastReq.platforms.length > 0 && lastReq.platforms.every((p) => failed.includes(p));
  }, [data, lastReq]);

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold">Find viral content ideas</h1>
        <p className="text-sm text-gray-600">
          Search TikTok, YouTube and more for top-performing short-form clips and see the ContentDNA patterns
          behind them.
        </p>
      </div>
      <SearchForm onSubmit={run} loading={loading} />
      <p role="status" aria-live="polite" className="text-sm text-gray-600">
        {loading ? LOADING_TEXT : ""}
      </p>
      {error && (
        <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}
      {data && allFailed && (
        <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          {ALL_FAILED_MESSAGE}
        </div>
      )}
      {data && !allFailed && (
        <>
          {sourceMessages.length > 0 && (
            <div role="alert" className="rounded border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
              <p className="font-medium">Some sources had problems:</p>
              <ul className="list-disc pl-5">
                {sourceMessages.map((msg) => (
                  <li key={msg}>{msg}</li>
                ))}
              </ul>
            </div>
          )}
          <PatternPanel
            patterns={data.patterns}
            title="Patterns across results"
            totalClips={data.results.length}
          />
          <ResultsList results={data.results} query={lastReq?.query} timeframe={lastReq?.timeframe} />
        </>
      )}
    </div>
  );
}
