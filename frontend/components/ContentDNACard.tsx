"use client";

import { useState } from "react";
import type { ContentDNA } from "@/lib/api";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase text-gray-500">{label}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

export default function ContentDNACard({
  dna,
  onSave,
  saveLabel = "Save to library",
}: {
  dna: ContentDNA;
  onSave?: () => Promise<void>;
  saveLabel?: string;
}) {
  const [state, setState] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [err, setErr] = useState<string | null>(null);

  const save = async () => {
    if (!onSave) return;
    setState("saving");
    setErr(null);
    try {
      await onSave();
      setState("saved");
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
      setState("error");
    }
  };

  return (
    <div className="mt-3 rounded border bg-gray-50 p-3">
      <dl className="grid gap-3 sm:grid-cols-2">
        <Row label="Hook">
          <span className="font-medium">{dna.hook.type}</span> ({dna.hook.delivery},{" "}
          {dna.hook.duration_seconds}s)
          <div className="italic text-gray-700">“{dna.hook.text_verbatim}”</div>
        </Row>
        <Row label="Format">
          {dna.format.type} · {dna.format.length_seconds}s · pacing {dna.format.pacing} · cuts{" "}
          {dna.format.cut_frequency} · captions {dna.format.caption_style}
        </Row>
        <Row label="Emotion">
          {dna.emotion.primary}
          {dna.emotion.secondary ? ` / ${dna.emotion.secondary}` : ""} · intensity{" "}
          {dna.emotion.intensity}/5
        </Row>
        <Row label="Structure">
          <ol className="list-decimal pl-4">
            <li>{dna.structure.act_1_hook}</li>
            <li>{dna.structure.act_2_body}</li>
            <li>{dna.structure.act_3_close}</li>
          </ol>
          {dna.structure.loop_factor && <span className="text-xs text-green-700">loops</span>}
        </Row>
        <Row label="CTA">
          {dna.cta.type} ({dna.cta.placement})
          {dna.cta.text_verbatim && <span> — “{dna.cta.text_verbatim}”</span>}
        </Row>
        <Row label="Replication notes">{dna.replication_notes}</Row>
      </dl>
      <div className="mt-3 flex flex-wrap gap-1">
        {dna.pattern_tags.map((t) => (
          <span key={t} className="rounded-full bg-blue-100 px-2 py-0.5 text-xs text-blue-800">
            {t}
          </span>
        ))}
      </div>
      {onSave && (
        <div className="mt-3 flex items-center gap-3">
          <button
            onClick={save}
            disabled={state === "saving" || state === "saved"}
            className="rounded bg-green-700 px-3 py-1 text-sm text-white disabled:opacity-50"
          >
            {state === "saving" ? "Saving…" : state === "saved" ? "Saved ✓" : saveLabel}
          </button>
          {state === "error" && <span className="text-sm text-red-700">{err}</span>}
        </div>
      )}
    </div>
  );
}
