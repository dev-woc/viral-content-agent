import { afterEach, describe, expect, it, vi } from "vitest";
import { BASE } from "@/lib/api";
import { defaultFilename, exportUrl, fetchPdf } from "./exports";

afterEach(() => vi.unstubAllGlobals());

describe("exportUrl", () => {
  it("builds the report url and encodes the id", () => {
    expect(exportUrl({ kind: "report", id: "a/b" })).toBe(`${BASE}/api/reports/a%2Fb/pdf`);
  });
  it("builds a bare library url", () => {
    expect(exportUrl({ kind: "library" })).toBe(`${BASE}/api/library/pdf`);
  });
  it("includes ids and filters but not paging", () => {
    const u = new URL(
      exportUrl({
        kind: "library",
        ids: ["x", "y"],
        query: { q: "squat", platform: "tiktok", minScore: 0.5, tags: ["loop"], dna: { "hook.type": "question" }, page: 3, pageSize: 20 },
      }),
    );
    expect(u.pathname).toBe("/api/library/pdf");
    expect(u.searchParams.get("ids")).toBe("x,y");
    expect(u.searchParams.get("q")).toBe("squat");
    expect(u.searchParams.get("platform")).toBe("tiktok");
    expect(u.searchParams.get("min_score")).toBe("0.5");
    expect(u.searchParams.get("tags")).toBe("loop");
    expect(u.searchParams.get("dna.hook.type")).toBe("question");
    expect(u.searchParams.has("page")).toBe(false);
    expect(u.searchParams.has("page_size")).toBe(false);
  });
  it("names files", () => {
    expect(defaultFilename({ kind: "report", id: "r1" })).toBe("report-r1.pdf");
    expect(defaultFilename({ kind: "library" })).toBe("library.pdf");
  });
});

describe("fetchPdf", () => {
  it("returns a blob on success", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("%PDF-1.3", { status: 200 })));
    expect((await fetchPdf("http://x")).size).toBe(8);
  });
  it("surfaces the server detail", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "Report not found" }), { status: 404 })));
    await expect(fetchPdf("http://x")).rejects.toThrow("Report not found");
  });
  it("handles network failure", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("fail"); }));
    await expect(fetchPdf("http://x")).rejects.toThrow(/Network error/);
  });
});
