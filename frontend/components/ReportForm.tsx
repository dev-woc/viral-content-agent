"use client";

import { useState } from "react";
import TagInput from "@/components/TagInput";
import {
  FREQUENCIES,
  parseValidationError,
  type FieldErrors,
  type Frequency,
  type Platform5,
  type ReportCreate,
} from "@/lib/api/phase2";
import { AVAILABLE_PLATFORM_VALUES, PLATFORM_OPTIONS } from "@/lib/platforms";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
export const isEmail = (v: string) => EMAIL_RE.test(v);

/** Client-side validation; returns field -> message (empty object when valid). */
export function validateReport(v: ReportCreate): Record<string, string> {
  const e: Record<string, string> = {};
  if (!v.name.trim()) e.name = "Name is required";
  if (!v.niche.trim()) e.niche = "Niche is required";
  if (v.keywords.length === 0 && v.accounts.length === 0)
    e.keywords = "Add at least one keyword or account";
  if (v.platforms.length === 0) e.platforms = "Select at least one platform";
  const bad = v.delivery.email.find((r) => !isEmail(r));
  if (bad) e.delivery = `Invalid email: ${bad}`;
  return e;
}

const INITIAL: ReportCreate = {
  name: "",
  niche: "",
  keywords: [],
  accounts: [],
  platforms: [...AVAILABLE_PLATFORM_VALUES],
  frequency: "weekly",
  delivery: { email: [] },
};

export default function ReportForm({
  onSubmit,
}: {
  onSubmit: (body: ReportCreate) => Promise<void>;
}) {
  const [v, setV] = useState<ReportCreate>(INITIAL);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [server, setServer] = useState<FieldErrors | null>(null);
  const [fatal, setFatal] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const set = <K extends keyof ReportCreate>(k: K, val: ReportCreate[K]) =>
    setV((cur) => ({ ...cur, [k]: val }));

  const togglePlatform = (p: Platform5) =>
    setV((cur) => {
      if (cur.platforms.includes(p)) return { ...cur, platforms: cur.platforms.filter((x) => x !== p) };
      if (!AVAILABLE_PLATFORM_VALUES.includes(p)) return cur;
      return { ...cur, platforms: [...cur.platforms, p] };
    });

  const fieldError = (k: string) => errors[k] ?? server?.[k]?.join("; ") ?? null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed: ReportCreate = { ...v, name: v.name.trim(), niche: v.niche.trim() };
    const errs = validateReport(trimmed);
    setErrors(errs);
    setServer(null);
    setFatal(null);
    if (Object.keys(errs).length) return;
    setLoading(true);
    try {
      await onSubmit(trimmed);
    } catch (err) {
      const fe = parseValidationError(err);
      if (fe) setServer(fe);
      else setFatal(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-4 rounded-lg border bg-white p-4">
      {(fatal || server?._form) && (
        <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          {fatal ?? server?._form?.join("; ")}
        </div>
      )}
      <div>
        <label htmlFor="name" className="mb-1 block text-sm font-medium">
          Name
        </label>
        <input
          id="name"
          value={v.name}
          onChange={(e) => set("name", e.target.value)}
          className="w-full rounded border px-3 py-2"
        />
        {fieldError("name") && <p className="mt-1 text-xs text-red-700">{fieldError("name")}</p>}
      </div>
      <div>
        <label htmlFor="niche" className="mb-1 block text-sm font-medium">
          Niche
        </label>
        <input
          id="niche"
          value={v.niche}
          onChange={(e) => set("niche", e.target.value)}
          className="w-full rounded border px-3 py-2"
        />
        {fieldError("niche") && <p className="mt-1 text-xs text-red-700">{fieldError("niche")}</p>}
      </div>
      <TagInput
        id="keywords"
        label="Keywords"
        values={v.keywords}
        onChange={(x) => set("keywords", x)}
        placeholder="Type and press Enter"
        error={fieldError("keywords")}
      />
      <TagInput
        id="accounts"
        label="Accounts"
        values={v.accounts}
        onChange={(x) => set("accounts", x)}
        placeholder="@handle, then Enter"
        error={fieldError("accounts")}
      />
      <fieldset>
        <legend className="mb-1 text-sm font-medium">Platforms</legend>
        <div className="flex flex-wrap gap-4">
          {PLATFORM_OPTIONS.map((p) => (
            <label
              key={p.value}
              className={`flex items-center gap-2 text-sm ${p.available ? "" : "text-gray-500"}`}
            >
              <input
                type="checkbox"
                checked={p.available && v.platforms.includes(p.value)}
                disabled={!p.available}
                onChange={() => togglePlatform(p.value)}
              />
              {p.label}
              {p.note && " "}
              {p.note && <span className="text-xs text-gray-500">({p.note})</span>}
            </label>
          ))}
        </div>
        {fieldError("platforms") && (
          <p className="mt-1 text-xs text-red-700">{fieldError("platforms")}</p>
        )}
      </fieldset>
      <div>
        <label htmlFor="frequency" className="mb-1 block text-sm font-medium">
          Frequency
        </label>
        <select
          id="frequency"
          value={v.frequency}
          onChange={(e) => set("frequency", e.target.value as Frequency)}
          className="rounded border px-3 py-2"
        >
          {FREQUENCIES.map((f) => (
            <option key={f} value={f}>
              {f}
            </option>
          ))}
        </select>
      </div>
      <TagInput
        id="delivery"
        label="Delivery emails"
        values={v.delivery.email}
        onChange={(x) => set("delivery", { email: x })}
        placeholder="name@example.com, then Enter"
        validate={(x) => (isEmail(x) ? null : `Invalid email: ${x}`)}
        error={fieldError("delivery")}
      />
      <button
        type="submit"
        disabled={loading}
        className="rounded bg-blue-700 px-4 py-2 text-white disabled:opacity-50"
      >
        {loading ? "Creating…" : "Create report"}
      </button>
    </form>
  );
}
