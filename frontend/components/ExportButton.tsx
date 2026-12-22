"use client";

import { useState } from "react";
import { userMessage } from "@/lib/api";
import { defaultFilename, exportUrl, fetchPdf, saveBlob, type ExportTarget } from "@/lib/api/exports";

export default function ExportButton({
  target,
  label = "Export PDF",
  filename,
  className = "rounded border border-gray-300 px-3 py-1.5 text-sm hover:bg-gray-50 disabled:opacity-50",
}: {
  target: ExportTarget;
  label?: string;
  filename?: string;
  className?: string;
}) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onClick() {
    setLoading(true);
    setError(null);
    try {
      saveBlob(await fetchPdf(exportUrl(target)), filename ?? defaultFilename(target));
    } catch (e) {
      setError(e instanceof Error ? userMessage(e) : "Export failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <span className="inline-flex flex-col items-start gap-1">
      <button type="button" onClick={onClick} disabled={loading} aria-busy={loading} className={className}>
        {loading ? "Exporting…" : label}
      </button>
      {error && (
        <span role="alert" className="text-xs text-red-700">
          {error}
        </span>
      )}
    </span>
  );
}
