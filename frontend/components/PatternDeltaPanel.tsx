"use client";

type DeltaItem = { tag?: string; pattern?: string; change?: number | null };
type GroupKey = "new" | "rising" | "fading" | "falling" | "dropped";
/** Accepts the UI shape (new/rising/fading) and the backend shape (new/dropped/rising/falling). */
export type DeltaInput = Partial<Record<GroupKey, DeltaItem[]>>;

const GROUPS = [
  { key: "new", alt: null, label: "New", arrow: "★", color: "text-blue-700" },
  { key: "rising", alt: null, label: "Rising", arrow: "▲", color: "text-green-700" },
  { key: "fading", alt: "falling", label: "Fading", arrow: "▼", color: "text-red-700" },
  { key: "dropped", alt: null, label: "Dropped", arrow: "✕", color: "text-gray-600" },
] as const;

function itemsOf(delta: DeltaInput, g: (typeof GROUPS)[number]): DeltaItem[] {
  return delta[g.key] ?? (g.alt ? delta[g.alt] : undefined) ?? [];
}

function pct(item: DeltaItem): string | null {
  if (item.change === undefined || item.change === null) return null;
  const v = Math.round(item.change * 100);
  return `${v > 0 ? "+" : ""}${v}%`;
}

export default function PatternDeltaPanel({ delta }: { delta?: DeltaInput | null }) {
  if (!delta) return null;
  const empty = GROUPS.every((g) => itemsOf(delta, g).length === 0);
  return (
    <section aria-label="Pattern delta" className="rounded-lg border bg-white p-4">
      <h2 className="mb-2 text-sm font-semibold">Pattern delta vs. last report</h2>
      {empty ? (
        <p className="text-sm text-gray-600">No changes since the last report.</p>
      ) : (
        <div className="grid gap-4 sm:grid-cols-4">
          {GROUPS.map((g) => {
            const items = itemsOf(delta, g);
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
                      <li key={it.tag ?? it.pattern} className="flex justify-between gap-2">
                        <span>{it.tag ?? it.pattern}</span>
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
