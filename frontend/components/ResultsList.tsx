"use client";

import { saveToLibrary, type SearchResult } from "@/lib/api";
import ContentDNACard from "./ContentDNACard";

export default function ResultsList({
  results,
  query,
  timeframe,
}: {
  results: SearchResult[];
  query?: string;
  timeframe?: string;
}) {
  if (results.length === 0) {
    const scope = query && timeframe ? ` for "${query}" in ${timeframe}` : "";
    return (
      <p className="text-sm text-gray-600">
        {`No viral clips found${scope}. Try a broader keyword or longer timeframe.`}
      </p>
    );
  }
  return (
    <ol className="space-y-4">
      {results.map((r, i) => (
        <li key={`${r.clip.platform}:${r.clip.id}`} className="rounded-lg border bg-white p-4">
          <div className="flex items-start justify-between gap-4">
            <div>
              <span className="mr-2 text-gray-500">#{i + 1}</span>
              <a
                href={r.clip.url}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-blue-700 hover:underline"
              >
                {r.clip.caption || r.clip.url}
              </a>
              <div className="text-xs text-gray-600">
                {r.clip.platform} · @{r.clip.author} · {r.clip.views.toLocaleString()} views ·{" "}
                {r.clip.likes.toLocaleString()} likes · {r.clip.comments.toLocaleString()} comments
                {r.clip.shares !== null && ` · ${r.clip.shares.toLocaleString()} shares`}
              </div>
            </div>
            <div className="shrink-0 rounded bg-amber-100 px-2 py-1 text-sm font-semibold text-amber-900">
              {(r.virality_score * 100).toFixed(0)}
              <span className="ml-1 text-xs font-normal">virality</span>
            </div>
          </div>
          {r.dna ? (
            <ContentDNACard dna={r.dna} onSave={async () => void (await saveToLibrary(r))} />
          ) : (
            <p className="mt-3 text-sm text-gray-500">ContentDNA unavailable for this clip.</p>
          )}
        </li>
      ))}
    </ol>
  );
}
