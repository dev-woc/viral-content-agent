import { afterEach, describe, expect, it, vi } from "vitest";
import { failedPlatforms, friendlySourceErrors, parseSourceError } from "./sourceErrors";

const PROD_ERRORS = [
  "tiktok: ConnectorUnavailable: TikTok is unavailable: TIKTOK_RESEARCH_TOKEN is not set (Research API access pending, see PRD section 12 Q2)",
  "youtube: ConnectorUnavailable: YOUTUBE_API_KEY is not set",
];

afterEach(() => vi.restoreAllMocks());

describe("parseSourceError", () => {
  it("parses source errors", () => {
    expect(parseSourceError(PROD_ERRORS[0])).toEqual({ kind: "source", platform: "tiktok" });
    expect(parseSourceError(PROD_ERRORS[1])).toEqual({ kind: "source", platform: "youtube" });
  });
  it("parses extract errors", () => {
    expect(parseSourceError("extract youtube:abc123: ValueError: bad json")).toEqual({
      kind: "extract",
      platform: "youtube",
    });
  });
  it("falls back to unknown", () => {
    expect(parseSourceError("something odd happened")).toEqual({ kind: "unknown" });
    expect(parseSourceError("myspace: Boom: x")).toEqual({ kind: "unknown" });
  });
});

describe("friendlySourceErrors", () => {
  it("never leaks raw production error text", () => {
    vi.spyOn(console, "warn").mockImplementation(() => {});
    const out = friendlySourceErrors(PROD_ERRORS);
    expect(out).toEqual(["TikTok isn't available right now.", "YouTube Shorts isn't available right now."]);
    const joined = out.join("\n");
    for (const bad of ["ConnectorUnavailable", "TIKTOK_RESEARCH_TOKEN", "YOUTUBE_API_KEY", "PRD"]) {
      expect(joined).not.toContain(bad);
    }
  });

  it("collapses extract errors and dedupes, mapping unknowns to a generic message", () => {
    vi.spyOn(console, "warn").mockImplementation(() => {});
    const out = friendlySourceErrors([
      "extract youtube:a: ValueError: x",
      "extract tiktok:b: KeyError: y",
      "weird",
      "also weird",
      "youtube: Timeout: z",
      "youtube: Timeout: z again",
    ]);
    expect(out).toEqual([
      "Some clips couldn't be analysed.",
      "A source had a problem. Please try again later.",
      "YouTube Shorts isn't available right now.",
    ]);
  });

  it("logs each raw error with console.warn", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    friendlySourceErrors(PROD_ERRORS);
    expect(warn).toHaveBeenCalledTimes(2);
    expect(warn.mock.calls.flat().join(" ")).toContain("TIKTOK_RESEARCH_TOKEN");
  });
});

describe("failedPlatforms", () => {
  it("returns only platforms with source errors", () => {
    expect(failedPlatforms([...PROD_ERRORS, "extract reddit:x: E: m", "youtube: again"])).toEqual([
      "tiktok",
      "youtube",
    ]);
  });
});
