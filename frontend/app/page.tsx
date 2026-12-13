"use client";

import { useState } from "react";
import PatternPanel from "@/components/PatternPanel";
import ResultsList from "@/components/ResultsList";
import SearchForm from "@/components/SearchForm";
import { search, type SearchRequest, type SearchResponse } from "@/lib/api";

export default function Home() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<SearchResponse | null>(null);

  const run = async (req: SearchRequest) => {
    setLoading(true);
    setError(null);
    setData(null);
    try {
      setData(await search(req));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  };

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
      {loading && <p className="text-sm text-gray-600">Searching and analysing clips… this can take a minute.</p>}
      {error && (
        <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          Search failed: {error}
        </div>
      )}
      {data && data.errors.length > 0 && (
        <div role="alert" className="rounded border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          <p className="font-medium">Some sources had problems:</p>
          <ul className="list-disc pl-5">
            {data.errors.map((e, i) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
      )}
      {data && (
        <PatternPanel
          patterns={data.patterns}
          title="Patterns across results"
          totalClips={data.results.length}
        />
      )}
      {data && <ResultsList results={data.results} />}
    </div>
  );
}
