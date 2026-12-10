"use client";

import { useState } from "react";
import type { Platform, SearchRequest, Timeframe } from "@/lib/api";

const PLATFORMS: { value: Platform; label: string }[] = [
  { value: "tiktok", label: "TikTok" },
  { value: "youtube", label: "YouTube Shorts" },
];
const TIMEFRAMES: Timeframe[] = ["24h", "7d", "30d", "90d"];

export default function SearchForm({
  onSubmit,
  loading,
}: {
  onSubmit: (req: SearchRequest) => void;
  loading: boolean;
}) {
  const [query, setQuery] = useState("");
  const [platforms, setPlatforms] = useState<Platform[]>(["tiktok", "youtube"]);
  const [timeframe, setTimeframe] = useState<Timeframe>("7d");

  const toggle = (p: Platform) =>
    setPlatforms((cur) => (cur.includes(p) ? cur.filter((x) => x !== p) : [...cur, p]));

  const canSubmit = !loading && query.trim().length > 0 && platforms.length > 0;

  return (
    <form
      className="space-y-4 rounded-lg border bg-white p-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (canSubmit) onSubmit({ query: query.trim(), platforms, timeframe, top_n: 10 });
      }}
    >
      <div>
        <label htmlFor="query" className="mb-1 block text-sm font-medium">
          Query
        </label>
        <input
          id="query"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="keyword, hashtag or topic"
          className="w-full rounded border px-3 py-2"
        />
      </div>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Platforms</legend>
        <div className="flex gap-4">
          {PLATFORMS.map((p) => (
            <label key={p.value} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={platforms.includes(p.value)}
                onChange={() => toggle(p.value)}
              />
              {p.label}
            </label>
          ))}
        </div>
      </fieldset>
      <div>
        <label htmlFor="timeframe" className="mb-1 block text-sm font-medium">
          Timeframe
        </label>
        <select
          id="timeframe"
          value={timeframe}
          onChange={(e) => setTimeframe(e.target.value as Timeframe)}
          className="rounded border px-3 py-2"
        >
          {TIMEFRAMES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </div>
      <button
        type="submit"
        disabled={!canSubmit}
        className="rounded bg-blue-700 px-4 py-2 text-white disabled:opacity-50"
      >
        {loading ? "Searching…" : "Search"}
      </button>
    </form>
  );
}
