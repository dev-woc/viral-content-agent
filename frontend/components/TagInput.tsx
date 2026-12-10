"use client";

import { useState } from "react";

/** Chip input: Enter/comma adds a chip, Backspace on empty input removes the last one. */
export default function TagInput({
  id,
  label,
  values,
  onChange,
  placeholder,
  validate,
  error,
}: {
  id: string;
  label: string;
  values: string[];
  onChange: (v: string[]) => void;
  placeholder?: string;
  /** Return an error message to reject the chip. */
  validate?: (v: string) => string | null;
  error?: string | null;
}) {
  const [draft, setDraft] = useState("");
  const [localErr, setLocalErr] = useState<string | null>(null);

  const commit = () => {
    const v = draft.trim().replace(/,$/, "").trim();
    if (!v) return;
    const msg = validate?.(v) ?? null;
    if (msg) {
      setLocalErr(msg);
      return;
    }
    setLocalErr(null);
    if (!values.includes(v)) onChange([...values, v]);
    setDraft("");
  };

  const shown = localErr ?? error;
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      <div className="flex flex-wrap items-center gap-1 rounded border bg-white px-2 py-1">
        {values.map((v) => (
          <span
            key={v}
            className="flex items-center gap-1 rounded-full bg-blue-100 px-2 py-0.5 text-xs text-blue-800"
          >
            {v}
            <button
              type="button"
              aria-label={`Remove ${v}`}
              onClick={() => onChange(values.filter((x) => x !== v))}
            >
              ×
            </button>
          </span>
        ))}
        <input
          id={id}
          value={draft}
          placeholder={placeholder}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={commit}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === ",") {
              e.preventDefault();
              commit();
            } else if (e.key === "Backspace" && draft === "" && values.length) {
              onChange(values.slice(0, -1));
            }
          }}
          className="min-w-[8rem] flex-1 px-1 py-1 text-sm outline-none"
        />
      </div>
      {shown && (
        <p role="alert" className="mt-1 text-xs text-red-700">
          {shown}
        </p>
      )}
    </div>
  );
}
