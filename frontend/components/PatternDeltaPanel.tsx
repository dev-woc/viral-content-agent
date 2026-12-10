"use client";

import type { PatternDelta, PatternDeltaItem } from "@/lib/api/phase2";

const GROUPS = [
  { key: "new", label: "New", arrow: "★", color: "text-blue-700" },
  { key: "rising", label: "Rising", arrow: "▲", color: "text-green-700" },
  { key: "fading", label: "Fading", arrow: "▼", color: "text-red-700" },
] as const;

function pct(item: PatternDeltaItem): string | null {
  if (item.change === undefined || item.change === null) return null;
  const v = Math.round(item.change * 100);
  return `${v > 0 ? "+" : ""}${v}%`;
}

export default function PatternDeltaPanel({ delta }: { delta?: PatternDelta | null }) {
  if (!delta) return null;
  const empty = GROUPS.every((g) => (delta[g.key] ?? []).length === 0);
  return (
    <section aria-label="Pattern delta" className="rounded-lg border bg-white p-4">
      <h2 className="mb-2 text-sm font-semibold">Pattern delta vs. last report</h2>
      {empty ? (
        <p className="text-sm text-gray-600">No changes since the last report.</p>
      ) : (
        <div className="grid gap-4 sm:grid-cols-3">
          {GROUPS.map((g) => {
            const items = delta[g.key] ?? [];
            return (
              <div key={g.key} data-testid={`delta-${g.key}`}>
                <h3 className={`mb-1 text-xs font-semibold uppercase ${g.color}`}>
                  <span aria-hidden>{g.arrow}</span> {g.label}
                </h3>
                {items.length === 0 ? (
                  <p className="text-xs text-gray-500">None</p>
                ) : (
                  <ul className="space-y-1 text-sm">
                    {items.map((it) => (
                      <li key={it.tag} className="flex justify-between gap-2">
                        <span>{it.tag}</span>
                        {pct(it) && <span className={g.color}>{pct(it)}</span>}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
