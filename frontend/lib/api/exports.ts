/** PDF export helpers: URL building and a fetch-based download with error reporting. */
import { BASE } from "@/lib/api";
import type { LibraryQuery } from "@/lib/api/phase2";
import { buildLibraryQuery } from "@/lib/api/phase2";

export type ExportTarget =
  | { kind: "report"; id: string }
  /** Saved library: explicit `ids`, and/or the same filters as GET /api/library. */
  | { kind: "library"; ids?: string[]; query?: LibraryQuery };

/** Absolute URL of the PDF export endpoint for a target. */
export function exportUrl(target: ExportTarget): string {
  if (target.kind === "report") {
    return `${BASE}/api/reports/${encodeURIComponent(target.id)}/pdf`;
  }
  // page/page_size make no sense for an export: it always covers the whole filtered set.
  const params = new URLSearchParams(buildLibraryQuery({ ...target.query, page: undefined, pageSize: undefined }));
  if (target.ids?.length) params.set("ids", target.ids.join(","));
  const qs = params.toString();
  return `${BASE}/api/library/pdf${qs ? `?${qs}` : ""}`;
}

export function defaultFilename(target: ExportTarget): string {
  return target.kind === "report" ? `report-${target.id}.pdf` : "library.pdf";
}

/** Fetch the PDF and return it as a Blob. Throws Error with a readable message on failure. */
export async function fetchPdf(url: string): Promise<Blob> {
  let res: Response;
  try {
    res = await fetch(url, { headers: { Accept: "application/pdf" } });
  } catch {
    throw new Error("Network error: could not reach the server.");
  }
  if (!res.ok) {
    let msg = res.status === 404 ? "Nothing to export (not found)." : `Export failed (${res.status}).`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") msg = body.detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(msg);
  }
  return res.blob();
}

/** Trigger a browser download of a blob. */
export function saveBlob(blob: Blob, filename: string): void {
  const href = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = href;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(href);
}
