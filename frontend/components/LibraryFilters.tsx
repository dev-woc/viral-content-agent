"use client";

import { useEffect, useState } from "react";
import { ALL_PLATFORMS, type LibraryField, type LibraryQuery, type Platform5 } from "@/lib/api/phase2";

/** Search box, platform/score filters and the dynamic ContentDNA field filter builder. */
export default function LibraryFilters({
  query,
  fields,
  onChange,
}: {
  query: LibraryQuery;
  fields: LibraryField[];
  /** Called with a partial update; the parent resets pagination. */
  onChange: (patch: Partial<LibraryQuery>) => void;
}) {
  const [q, setQ] = useState(query.q ?? "");
  const [field, setField] = useState("");
  const [value, setValue] = useState("");

  useEffect(() => setQ(query.q ?? ""), [query.q]);

  const facets = fields.find((f) => f.name === field)?.facets ?? [];
  const dna = query.dna ?? {};

  const facetFields = fields.filter((f) => f.facets.length > 0);
  const setDnaFilter = (name: string, v: string) => {
    const next = { ...dna };
    if (v) next[name] = v;
    else delete next[name];
    onChange({ dna: next });
  };

  const addDna = () => {
    if (!field || !value.trim()) return;
    onChange({ dna: { ...dna, [field]: value.trim() } });
    setField("");
    setValue("");
  };
  const removeDna = (name: string) => {
    const rest = { ...dna };
    delete rest[name];
    onChange({ dna: rest });
  };

  return (
    <div className="space-y-3 rounded-lg border bg-white p-4">
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          onChange({ q: q.trim() });
        }}
      >
        <input
          aria-label="Search library"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search captions, notes, tags…"
          className="min-w-0 flex-1 rounded border px-3 py-2"
        />
        <button type="submit" className="min-h-[44px] shrink-0 rounded bg-blue-700 px-4 py-2 text-white">
          Search
        </button>
      </form>

      <div className="flex flex-wrap items-end gap-4">
        <div>
          <label htmlFor="lib-platform" className="mb-1 block text-xs font-medium">
            Platform
          </label>
          <select
            id="lib-platform"
            value={query.platform ?? ""}
            onChange={(e) => onChange({ platform: e.target.value as Platform5 | "" })}
            className="min-h-[40px] rounded border px-2 py-1 text-sm"
          >
            <option value="">All</option>
            {ALL_PLATFORMS.map((p) => (
              <option key={p.value} value={p.value}>
                {p.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="lib-score" className="mb-1 block text-xs font-medium">
            Min score (0–100)
          </label>
          <input
            id="lib-score"
            type="number"
            min={0}
            max={100}
            value={Math.round((query.minScore ?? 0) * 100)}
            onChange={(e) => {
              const n = Math.min(100, Math.max(0, Number(e.target.value) || 0));
              onChange({ minScore: n / 100 });
            }}
            className="min-h-[40px] w-20 rounded border px-2 py-1 text-sm"
          />
        </div>
      </div>

      {facetFields.length > 0 && (
        <div className="flex flex-wrap gap-3" role="group" aria-label="Field filters">
          {facetFields.map((f) => {
            const current = dna[f.name] ?? "";
            const known = f.facets.some((x) => x.value === current);
            return (
              <label key={f.name} className="text-xs font-medium">
                <span className="mb-1 block">{f.name}</span>
                <select
                  aria-label={`Filter ${f.name}`}
                  value={current}
                  onChange={(e) => setDnaFilter(f.name, e.target.value)}
                  className="min-h-[40px] rounded border px-2 py-1 text-sm font-normal"
                >
                  <option value="">Any</option>
                  {/* keep a value that came from the URL selectable even if it has no facet */}
                  {current && !known && <option value={current}>{current}</option>}
                  {f.facets.map((x) => (
                    <option key={x.value} value={x.value}>
                      {x.value} ({x.count})
                    </option>
                  ))}
                </select>
              </label>
            );
          })}
        </div>
      )}

      <fieldset className="space-y-2">
        <legend className="text-xs font-medium">Custom ContentDNA filter (any field, e.g. hook.duration_seconds &lt;= 3)</legend>
        <div className="flex flex-wrap items-end gap-2">
          <select
            aria-label="DNA field"
            value={field}
            onChange={(e) => {
              setField(e.target.value);
              setValue("");
            }}
            className="min-h-[40px] rounded border px-2 py-1 text-sm"
          >
            <option value="">Field…</option>
            {fields.map((f) => (
              <option key={f.name} value={f.name}>
                {f.name}
              </option>
            ))}
          </select>
          <input
            aria-label="DNA value"
            list="dna-facets"
            value={value}
            disabled={!field}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addDna();
              }
            }}
            placeholder="value"
            className="min-h-[40px] min-w-0 rounded border px-2 py-1 text-sm"
          />
          <datalist id="dna-facets">
            {facets.map((f) => (
              <option key={f.value} value={f.value}>
                {`${f.value} (${f.count})`}
              </option>
            ))}
          </datalist>
          <button
            type="button"
            onClick={addDna}
            disabled={!field || !value.trim()}
            className="min-h-[40px] rounded border px-3 py-1 text-sm disabled:opacity-50"
          >
            Add filter
          </button>
        </div>
        {facets.length > 0 && (
          <div className="flex flex-wrap gap-1" aria-label="Suggestions">
            {facets.map((f) => (
              <button
                key={f.value}
                type="button"
                onClick={() => setValue(f.value)}
                className="rounded-full bg-gray-100 px-2 py-0.5 text-xs hover:bg-gray-200"
              >
                {f.value} ({f.count})
              </button>
            ))}
          </div>
        )}
        <div className="flex flex-wrap gap-1">
          {Object.entries(dna).map(([name, v]) => (
            <span
              key={name}
              className="flex items-center gap-1 rounded-full bg-blue-100 px-2 py-0.5 text-xs text-blue-800"
            >
              dna.{name}={v}
              <button
                type="button"
                aria-label={`Remove dna.${name}`}
                onClick={() => removeDna(name)}
                className="-my-2 inline-flex h-10 w-10 items-center justify-center rounded-full hover:bg-blue-200"
              >
                ×
              </button>
            </span>
          ))}
        </div>
      </fieldset>
    </div>
  );
}
