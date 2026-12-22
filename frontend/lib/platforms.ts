/**
 * Single source of truth for which platforms the backend can currently serve.
 * Mirrors the backend connectors: instagram, twitter and reddit raise
 * `ConnectorUnavailable`, and tiktok is a stub. Only youtube is wired up.
 */
import type { Platform5 } from "@/lib/api/phase2";

export interface PlatformOption {
  value: Platform5;
  label: string;
  /** Whether the platform can currently be searched / reported on. */
  available: boolean;
  /** Optional short note shown next to the label (e.g. "coming soon"). */
  note?: string;
}

export const PLATFORM_OPTIONS: PlatformOption[] = [
  { value: "tiktok", label: "TikTok", available: false, note: "coming soon" },
  { value: "instagram", label: "Instagram Reels", available: false, note: "coming soon" },
  { value: "youtube", label: "YouTube Shorts", available: true },
  { value: "twitter", label: "Twitter / X", available: false, note: "coming soon" },
  { value: "reddit", label: "Reddit", available: false, note: "coming soon" },
];

/** Platform values that can currently be searched / reported on. */
export const AVAILABLE_PLATFORM_VALUES: Platform5[] = PLATFORM_OPTIONS.filter((p) => p.available).map(
  (p) => p.value,
);

export function isPlatformAvailable(p: Platform5): boolean {
  return PLATFORM_OPTIONS.some((o) => o.value === p && o.available);
}
