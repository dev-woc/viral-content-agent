"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import ReportForm from "@/components/ReportForm";
import {
  createReport,
  deleteReport,
  listReports,
  runReportNow,
  type ReportConfig,
} from "@/lib/api/phase2";

const errMsg = (e: unknown) => (e instanceof Error ? e.message : String(e));

export default function ReportsPage() {
  const [reports, setReports] = useState<ReportConfig[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      setReports(await listReports());
    } catch (e) {
      setError(errMsg(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const runNow = async (r: ReportConfig) => {
    setBusy(r.id);
    setError(null);
    setNotice(null);
    try {
      await runReportNow(r.id);
      setNotice(`Run finished for “${r.name}”.`);
      await load();
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setBusy(null);
    }
  };

  const remove = async (r: ReportConfig) => {
    if (typeof window !== "undefined" && !window.confirm(`Delete report “${r.name}”?`)) return;
    setBusy(r.id);
    setError(null);
    try {
      await deleteReport(r.id);
      setReports((cur) => (cur ? cur.filter((x) => x.id !== r.id) : cur));
    } catch (e) {
      setError(errMsg(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-semibold">Scheduled reports</h1>
        <button
          onClick={() => setShowForm((s) => !s)}
          className="inline-flex min-h-[44px] items-center rounded bg-blue-700 px-3 text-sm text-white"
        >
          {showForm ? "Cancel" : "New report"}
        </button>
      </div>

      {showForm && (
        <ReportForm
          onSubmit={async (body) => {
            const created = await createReport(body);
            setReports((cur) => [created, ...(cur ?? [])]);
            setShowForm(false);
          }}
        />
      )}

      {error && (
        <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}
      {notice && <p className="rounded border border-green-300 bg-green-50 p-3 text-sm">{notice}</p>}
      {reports === null && !error && <p className="text-sm text-gray-600">Loading…</p>}
      {reports && reports.length === 0 && <p className="text-sm text-gray-600">No reports yet.</p>}

      {reports && reports.length > 0 && (
        <ul className="space-y-3">
          {reports.map((r) => (
            <li key={r.id} className="rounded-lg border bg-white p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 break-words">
                  <Link href={`/reports/${r.id}`} className="font-medium text-blue-700 hover:underline">
                    {r.name}
                  </Link>
                  <dl className="mt-1 space-y-0.5 text-xs text-gray-600">
                    <div>Platforms: {r.platforms.join(", ")}</div>
                    <div>Frequency: {r.frequency}</div>
                    <div>
                      Next run: {r.next_run_at ? new Date(r.next_run_at).toLocaleString() : "—"}
                    </div>
                    <div>Recipients: {r.delivery.email.length ? r.delivery.email.join(", ") : "—"}</div>
                  </dl>
                </div>
                <div className="flex flex-wrap items-center gap-1 text-sm">
                  <button
                    disabled={busy === r.id}
                    onClick={() => runNow(r)}
                    className="inline-flex min-h-[44px] items-center px-2 text-blue-700 hover:underline disabled:opacity-50"
                  >
                    {busy === r.id ? "Working…" : "Run now"}
                  </button>
                  <Link
                    href={`/reports/${r.id}`}
                    className="inline-flex min-h-[44px] items-center px-2 text-blue-700 hover:underline"
                  >
                    View latest
                  </Link>
                  <button
                    disabled={busy === r.id}
                    onClick={() => remove(r)}
                    className="inline-flex min-h-[44px] items-center px-2 text-red-700 hover:underline disabled:opacity-50"
                  >
                    Delete
                  </button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
