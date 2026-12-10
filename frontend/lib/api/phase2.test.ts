import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  buildLibraryQuery,
  createReport,
  deleteReport,
  getLatestReportRun,
  getLibraryFields,
  libraryPdfUrl,
  listReports,
  parseValidationError,
  normalizePayload,
  runReportNow,
  searchLibrary,
  type ReportCreate,
} from "./phase2";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

const lastCall = () => {
  const [url, init] = fetchMock.mock.calls.at(-1)!;
  return { url: url as string, init: (init ?? {}) as RequestInit };
};

describe("buildLibraryQuery", () => {
  it("omits empty values", () => {
    expect(buildLibraryQuery({ q: "  ", platform: "", minScore: 0, tags: [], dna: {}, page: 1 })).toBe("");
  });

  it("builds all params including dna.<field>", () => {
    const qs = new URLSearchParams(
      buildLibraryQuery({
        q: "hook",
        platform: "tiktok",
        minScore: 0.5,
        tags: ["a", "b"],
        dna: { "hook.type": "question", "emotion.primary": "awe", "cta.type": "" },
        page: 3,
        pageSize: 20,
      }),
    );
    expect(qs.get("q")).toBe("hook");
    expect(qs.get("platform")).toBe("tiktok");
    expect(qs.get("min_score")).toBe("0.5");
    expect(qs.get("tags")).toBe("a,b");
    expect(qs.get("dna.hook.type")).toBe("question");
    expect(qs.get("dna.emotion.primary")).toBe("awe");
    expect(qs.has("dna.cta.type")).toBe(false);
    expect(qs.get("page")).toBe("3");
    expect(qs.get("page_size")).toBe("20");
  });
});

describe("reports client", () => {
  it("lists reports from /api/reports", async () => {
    fetchMock.mockResolvedValue(json([{ id: "r1" }]));
    expect(await listReports()).toEqual([{ id: "r1" }]);
    expect(lastCall().url).toMatch(/\/api\/reports$/);
  });

  it("POSTs the create payload as JSON", async () => {
    const body: ReportCreate = {
      name: "n",
      niche: "fitness",
      keywords: ["k"],
      accounts: [],
      platforms: ["tiktok"],
      frequency: "weekly",
      delivery: { email: ["a@b.co"] },
    };
    fetchMock.mockResolvedValue(json({ id: "r1", ...body }, 201));
    await createReport(body);
    const { init, url } = lastCall();
    expect(url).toMatch(/\/api\/reports$/);
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body as string)).toEqual(body);
  });

  it("run-now and delete hit the right routes", async () => {
    fetchMock.mockImplementation(async () =>
      json({ id: "run1", report_id: "a/b", status: "ok", delivery_status: "skipped", delivery_error: null, created_at: "t", payload: null }),
    );
    const run = await runReportNow("a/b");
    expect(run.id).toBe("run1");
    expect(lastCall().url).toMatch(/\/api\/reports\/a%2Fb\/run$/);
    expect(lastCall().init.method).toBe("POST");
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    await expect(deleteReport("r1")).resolves.toBeUndefined();
    expect(lastCall().init.method).toBe("DELETE");
  });

  it("latest run lists runs then fetches the newest with its payload", async () => {
    const run = { report_id: "r1", status: "ok", delivery_status: "sent", delivery_error: null, created_at: "t" };
    fetchMock
      .mockResolvedValueOnce(json([{ id: "new", ...run }, { id: "old", ...run }]))
      .mockResolvedValueOnce(json({ id: "new", ...run, payload: { exec_summary: "S", top_clips: [] } }));
    const latest = await getLatestReportRun("r1");
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/reports\/r1\/runs$/);
    expect(fetchMock.mock.calls[1][0]).toMatch(/\/api\/reports\/r1\/runs\/new$/);
    expect(latest?.payload?.executive_summary).toBe("S");
  });

  it("latest run is null when the report never ran", async () => {
    fetchMock.mockResolvedValue(json([]));
    expect(await getLatestReportRun("r1")).toBeNull();
  });

  it("an errored run exposes the build error and no payload", async () => {
    fetchMock.mockResolvedValue(
      json({ id: "x", report_id: "r", status: "error", delivery_status: "skipped", delivery_error: null, created_at: "t", payload: { error: "boom" } }, 201),
    );
    const run = await runReportNow("r");
    expect(run.payload).toBeNull();
    expect(run.error).toBe("boom");
  });

  it("builds library PDF urls", () => {
    expect(libraryPdfUrl(["a", "b"])).toMatch(/\/api\/library\/pdf\?ids=a%2Cb$/);
  });

  it("throws ApiError carrying the 422 detail", async () => {
    const detail = [{ loc: ["body", "name"], msg: "field required", type: "missing" }];
    fetchMock.mockResolvedValue(json({ detail }, 422));
    const err = await createReport({} as ReportCreate).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(422);
    expect(parseValidationError(err)).toEqual({ name: ["field required"] });
  });
});

describe("parseValidationError", () => {
  it("returns null for non-422 and handles string detail", () => {
    expect(parseValidationError(new Error("x"))).toBeNull();
    expect(parseValidationError(new ApiError(500, "boom", "500"))).toBeNull();
    expect(parseValidationError(new ApiError(422, "bad", "422"))).toEqual({ _form: ["bad"] });
  });
});

describe("library client", () => {
  it("sends dna params in the request URL", async () => {
    fetchMock.mockResolvedValue(json({ items: [], total: 0, page: 1, page_size: 20 }));
    await searchLibrary({ q: "x", dna: { "hook.type": "question" }, pageSize: 20 });
    const u = new URL(lastCall().url);
    expect(u.pathname).toBe("/api/library");
    expect(u.searchParams.get("dna.hook.type")).toBe("question");
    expect(u.searchParams.get("q")).toBe("x");
  });

  it("wraps a legacy bare-array response", async () => {
    fetchMock.mockResolvedValue(json([{ id: "1" }]));
    const page = await searchLibrary();
    expect(page.items).toHaveLength(1);
    expect(page.total).toBe(1);
  });

  it("loads fields in either wrapped or bare form", async () => {
    const fields = [{ name: "hook.type", facets: [{ value: "question", count: 3 }] }];
    fetchMock.mockResolvedValueOnce(json({ fields }));
    expect(await getLibraryFields()).toEqual(fields);
    fetchMock.mockResolvedValueOnce(json(fields));
    expect(await getLibraryFields()).toEqual(fields);
    expect(lastCall().url).toMatch(/\/api\/library\/fields$/);
  });
});

describe("normalizePayload", () => {
  it("returns null without an exec_summary (e.g. errored run)", () => {
    expect(normalizePayload(null)).toBeNull();
    expect(normalizePayload({ error: "x" })).toBeNull();
  });

  it("maps backend payload to UI shapes", () => {
    const p = normalizePayload({
      exec_summary: "Summary",
      generated_at: "2026-01-01",
      top_clips: [{ rank: 1, clip: { id: "c" }, virality_score: 0.9, dna: null }],
      patterns: [{ pattern: "question hook", count: 3 }, { tag: "loop", count: 1, frequency: 0.25 }],
      pattern_delta: {
        new: [{ pattern: "n", count: 2 }],
        dropped: [{ pattern: "d", count: 1 }],
        rising: [{ pattern: "r", count: 6, previous: 4, change: 2 }],
        falling: [{ pattern: "f", count: 1, previous: 4, change: -3 }],
      },
      errors: ["e"],
    })!;
    expect(p.executive_summary).toBe("Summary");
    expect(p.top_clips).toHaveLength(1);
    expect(p.patterns).toEqual([{ tag: "question hook", count: 3 }, { tag: "loop", count: 1, frequency: 0.25 }]);
    expect(p.pattern_delta.new.map((x) => x.tag)).toEqual(["n"]);
    expect(p.pattern_delta.rising[0]).toEqual({ tag: "r", current: 6, previous: 4, change: 0.5 });
    expect(p.pattern_delta.fading.map((x) => x.tag)).toEqual(["f", "d"]);
    expect(p.pattern_delta.fading[0].change).toBe(-0.75);
    expect(p.errors).toEqual(["e"]);
  });
});
