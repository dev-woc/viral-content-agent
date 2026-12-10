"use client";

import { useCallback, useEffect, useState } from "react";
import ContentDNACard from "@/components/ContentDNACard";
import { deleteFromLibrary, listLibrary, type SavedItem } from "@/lib/api";

export default function LibraryPage() {
  const [items, setItems] = useState<SavedItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setItems(await listLibrary());
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const remove = async (id: string) => {
    try {
      await deleteFromLibrary(id);
      setItems((cur) => (cur ? cur.filter((i) => i.id !== id) : cur));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Library</h1>
      {error && (
        <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}
      {items === null && !error && <p className="text-sm text-gray-600">Loading…</p>}
      {items && items.length === 0 && <p className="text-sm text-gray-600">Nothing saved yet.</p>}
      {items?.map((it) => (
        <div key={it.id} className="rounded-lg border bg-white p-4">
          <div className="flex items-start justify-between gap-4">
            <div>
              <a
                href={it.clip.url}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-blue-700 hover:underline"
              >
                {it.clip.caption || it.clip.url}
              </a>
              <div className="text-xs text-gray-600">
                {it.platform} · {it.niche} · score {(it.score * 100).toFixed(0)}
              </div>
            </div>
            <button onClick={() => remove(it.id)} className="text-sm text-red-700 hover:underline">
              Remove
            </button>
          </div>
          <ContentDNACard dna={it.dna} />
        </div>
      ))}
    </div>
  );
}
