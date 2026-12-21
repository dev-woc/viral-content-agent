"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import ContentDNACard from "@/components/ContentDNACard";
import PatternDeltaPanel from "@/components/PatternDeltaPanel";
import PatternPanel from "@/components/PatternPanel";
import {
  ApiError,
  getLatestReportRun,
  getReport,
  runReportNow,
  userMessage,
  type ReportConfig,
  type ReportRun,
} from "@/lib/api/phase2";

export default function ReportDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [report, setReport] = useState<ReportConfig | null>(null);
  const [run, setRun] = useState<ReportRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const [running, setRunning] = useState(false);

  const runNow = async () => {
    setRunning(true);
    setError(null);
    try {
      setRun(await runReportNow(id));
    } catch (e) {
      setError(userMessage(e));
    } finally {
      setRunning(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    (async () => {
      let r: ReportConfig;
      try {
        r = await getReport(id);
      } catch (e) {
        if (!cancelled) {
          if (e instanceof ApiError && e.status === 404) {
            setNotFound(true);
          } else {
            setError(userMessage(e));
          }
          setLoading(false);
        }
        return;
      }
      if (cancelled) return;
      setReport(r);
      try {
        const l = await getLatestReportRun(id);
        if (!cancelled) setRun(l);
      } catch (e) {
        if (!cancelled) {
          if (!(e instanceof ApiError && e.status === 404)) {
            setError(userMessage(e));
          }
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id]);

  const payload = run?.payload ?? null;

  if (notFound) {
    return (
      <div className="space-y-4">
        <Link
          href="/reports"
          className="-mx-2 inline-flex min-h-[44px] items-center px-2 text-sm text-blue-700 hover:underline"
        >
          ← All reports
        </Link>
        <h1 className="min-w-0 break-words text-xl font-semibold">Report not found</h1>
        <p className="text-sm text-gray-600">
          This report doesn&apos;t exist or was deleted.{" "}
          <Link href="/reports" className="text-blue-700 hover:underline">
            Back to all reports
          </Link>
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <Link
        href="/reports"
        className="-mx-2 inline-flex min-h-[44px] items-center px-2 text-sm text-blue-700 hover:underline"
      >
        ← All reports
      </Link>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="min-w-0 break-words text-xl font-semibold">{report?.name ?? "Report"}</h1>
        {report && (
          <button
            onClick={runNow}
            disabled={running}
            className="inline-flex min-h-[44px] items-center rounded border px-3 text-sm text-blue-700 disabled:opacity-50"
          >
            {running ? "Running…" : "Run now"}
          </button>
        )}
      </div>
      {loading && <p className="text-sm text-gray-600">Loading…</p>}
      {error && (
        <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}
      {!loading && report && !error && !run && <p className="text-sm text-gray-600">This report has not run yet.</p>}
      {run && run.status === "error" && (
        <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          Latest run failed{run.error ? `: ${run.error}` : "."}
        </div>
      )}
      {payload && (
        <>
          <section className="rounded-lg border bg-white p-4">
            <h2 className="mb-1 text-sm font-semibold">Executive summary</h2>
            <p className="whitespace-pre-line text-sm">{payload.executive_summary}</p>
            <p className="mt-2 text-xs text-gray-500">
              Generated {new Date(run!.created_at).toLocaleString()} · email {run!.delivery_status}
              {run!.delivery_error ? ` (${run!.delivery_error})` : ""}
            </p>
          </section>

          <section className="rounded-lg border bg-white p-4">
            <h2 className="mb-2 text-sm font-semibold">Top clips</h2>
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-gray-500">
                <tr>
                  <th className="py-1">#</th>
                  <th>Clip</th>
                  <th>Platform</th>
                  <th>Views</th>
                  <th>Score</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {payload.top_clips.map((c, i) => {
                  const key = `${c.clip.platform}:${c.clip.id}`;
                  return (
                    <tr key={key} className="border-t align-top">
                      <td className="py-1 pr-2">{i + 1}</td>
                      <td className="pr-2">
                        <a href={c.clip.url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
                          {c.clip.caption || c.clip.url}
                        </a>
                        {open[key] && c.dna && <ContentDNACard dna={c.dna} />}
                      </td>
                      <td className="pr-2">{c.clip.platform}</td>
                      <td className="pr-2">{c.clip.views.toLocaleString()}</td>
                      <td className="pr-2">{(c.virality_score * 100).toFixed(0)}</td>
                      <td>
                        {c.dna && (
                          <button
                            aria-expanded={!!open[key]}
                            onClick={() => setOpen((o) => ({ ...o, [key]: !o[key] }))}
                            className="text-xs text-blue-700 hover:underline"
                          >
                            {open[key] ? "Hide DNA" : "Show DNA"}
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </section>

          <PatternPanel
            patterns={payload.patterns}
            title="Pattern frequency"
            totalClips={payload.top_clips.length}
          />
          <PatternDeltaPanel delta={payload.pattern_delta} />
        </>
      )}
    </div>
  );
}
