"use client";

import type { PatternStat } from "@/lib/api";

/** Pattern tags with count/frequency bars. Renders nothing when `patterns` is missing or empty. */
export default function PatternPanel({
  patterns,
  title = "Patterns",
  selectedTags = [],
  onTagClick,
  totalClips,
}: {
  patterns?: PatternStat[] | null;
  title?: string;
  selectedTags?: string[];
  onTagClick?: (tag: string) => void;
  /** Used to derive frequency when the backend omits it. */
  totalClips?: number;
}) {
  if (!patterns || patterns.length === 0) return null;
  const maxCount = Math.max(...patterns.map((p) => p.count), 1);

  return (
    <section aria-label={title} className="rounded-lg border bg-white p-4">
      <h2 className="mb-2 text-sm font-semibold">{title}</h2>
      <ul className="space-y-1">
        {patterns.map((p) => {
          const freq =
            p.frequency ?? (totalClips ? Math.min(p.count / totalClips, 1) : p.count / maxCount);
          const pct = Math.round(freq * 100);
          const selected = selectedTags.includes(p.tag);
          const label = (
            <>
              <span className="w-48 shrink-0 truncate text-left">{p.tag}</span>
              <span className="h-2 flex-1 rounded bg-gray-100" aria-hidden>
                <span
                  data-testid={`bar-${p.tag}`}
                  className="block h-2 rounded bg-blue-500"
                  style={{ width: `${pct}%` }}
                />
              </span>
              <span className="w-20 shrink-0 text-right text-xs text-gray-600">
                {p.count} · {pct}%
              </span>
            </>
          );
          return (
            <li key={p.tag}>
              {onTagClick ? (
                <button
                  type="button"
                  aria-pressed={selected}
                  onClick={() => onTagClick(p.tag)}
                  className={`flex w-full items-center gap-2 rounded px-1 text-sm hover:bg-blue-50 ${
                    selected ? "bg-blue-100 font-medium" : ""
                  }`}
                >
                  {label}
                </button>
              ) : (
                <div className="flex w-full items-center gap-2 px-1 text-sm">{label}</div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
