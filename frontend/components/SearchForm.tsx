"use client";

import { useState } from "react";
import type { Platform, SearchRequest, Timeframe } from "@/lib/api";

export interface PlatformOption {
  value: Platform;
  label: string;
  /** Whether the platform can currently be searched. Unavailable platforms render disabled. */
  available: boolean;
  /** Optional short note shown next to the label (e.g. "coming soon"). */
  note?: string;
}

export const PLATFORMS: PlatformOption[] = [
  { value: "tiktok", label: "TikTok", available: false, note: "coming soon" },
  { value: "youtube", label: "YouTube Shorts", available: true },
];

/** Platform values that can currently be searched. */
export const AVAILABLE_PLATFORMS: Platform[] = PLATFORMS.filter((p) => p.available).map((p) => p.value);

const TIMEFRAMES: Timeframe[] = ["24h", "7d", "30d", "90d"];
const PLATFORM_HINT_ID = "platforms-hint";

export default function SearchForm({
  onSubmit,
  loading,
}: {
  onSubmit: (req: SearchRequest) => void;
  loading: boolean;
}) {
  const [query, setQuery] = useState("");
  const [platforms, setPlatforms] = useState<Platform[]>(() => [...AVAILABLE_PLATFORMS]);
  const [timeframe, setTimeframe] = useState<Timeframe>("7d");

  const toggle = (p: Platform) =>
    setPlatforms((cur) => {
      if (cur.includes(p)) return cur.filter((x) => x !== p);
      if (!AVAILABLE_PLATFORMS.includes(p)) return cur;
      return [...cur, p];
    });

  const noPlatforms = platforms.length === 0;
  const canSubmit = !loading && query.trim().length > 0 && !noPlatforms;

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
      <fieldset aria-describedby={noPlatforms ? PLATFORM_HINT_ID : undefined}>
        <legend className="mb-1 text-sm font-medium">Platforms</legend>
        <div className="flex gap-4">
          {PLATFORMS.map((p) => (
            <label
              key={p.value}
              className={`flex items-center gap-2 text-sm ${p.available ? "" : "text-gray-500"}`}
            >
              <input
                type="checkbox"
                checked={p.available && platforms.includes(p.value)}
                disabled={!p.available}
                onChange={() => toggle(p.value)}
              />
              {p.label}
              {p.note && " "}
              {p.note && <span className="text-xs text-gray-500">({p.note})</span>}
            </label>
          ))}
        </div>
        {noPlatforms && (
          <p id={PLATFORM_HINT_ID} className="mt-1 text-sm text-red-700">
            Select at least one platform
          </p>
        )}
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
