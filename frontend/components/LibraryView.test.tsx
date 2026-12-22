import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { listLibrary } from "@/lib/api";
import { parseLibraryParams, serializeLibraryParams, toggleTag } from "@/lib/libraryUrl";
import LibraryView from "./LibraryView";

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });

const dna = {
  clip_id: "c1",
  source_url: "u",
  platform: "tiktok",
  virality_score: 0.8,
  posted_at: "2026-01-01T00:00:00Z",
  niche: "fitness",
  hook: { type: "question", duration_seconds: 2, text_verbatim: "hi?", delivery: "spoken" },
  format: { type: "talking_head", length_seconds: 20, pacing: "fast", cut_frequency: "high", caption_style: "none" },
  emotion: { primary: "awe", secondary: null, intensity: 3 },
  structure: { act_1_hook: "a", act_2_body: "b", act_3_close: "c", loop_factor: false },
  cta: { type: "none", placement: "none", text_verbatim: "" },
  replication_notes: "n",
  pattern_tags: [],
};
const item = (id: string) => ({
  id,
  clip: { platform: "tiktok", id, url: `https://x/${id}`, author: "a", caption: `cap-${id}`, posted_at: "", views: 1, likes: 1, comments: 1, shares: null, saves: null, thumbnail: null },
  dna,
  platform: "tiktok",
  niche: "fitness",
  score: 0.8,
  created_at: "",
  note: null,
});

const fields = [
  { name: "hook.type", facets: [{ value: "question", count: 4 }, { value: "bold_claim", count: 2 }] },
  { name: "emotion.primary", facets: [{ value: "awe", count: 1 }] },
];

let fetchMock: ReturnType<typeof vi.fn>;
const libraryUrls = () =>
  fetchMock.mock.calls.map((c) => new URL(c[0] as string)).filter((u) => u.pathname === "/api/library");

beforeEach(() => {
  fetchMock = vi.fn(async (url: string) => {
    const u = new URL(url);
    if (u.pathname === "/api/library/fields") return json({ fields });
    return json({
      items: [item("1"), item("2")],
      total: 45,
      page: Number(u.searchParams.get("page") ?? 1),
      page_size: 20,
      patterns: [{ tag: "before-after", count: 5 }],
    });
  });
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

describe("library URL helpers", () => {
  it("round-trips URL state including dna filters", () => {
    const qs = "q=abc&platform=reddit&min_score=0.4&tags=a%2Cb&dna.hook.type=question&page=2";
    const q = parseLibraryParams(new URLSearchParams(qs));
    expect(q).toMatchObject({ q: "abc", platform: "reddit", minScore: 0.4, tags: ["a", "b"], dna: { "hook.type": "question" }, page: 2 });
    expect(new URLSearchParams(serializeLibraryParams(q))).toEqual(new URLSearchParams(qs));
  });
  it("toggleTag adds and removes", () => {
    expect(toggleTag(["a"], "b")).toEqual(["a", "b"]);
    expect(toggleTag(["a", "b"], "a")).toEqual(["b"]);
  });
});

describe("LibraryView", () => {
  it("initialises the request from URL state, including dna params", async () => {
    render(<LibraryView search="q=hello&dna.hook.type=question&min_score=0.5" onNavigate={vi.fn()} />);
    await screen.findByText("cap-1");
    const u = libraryUrls()[0];
    expect(u.searchParams.get("q")).toBe("hello");
    expect(u.searchParams.get("dna.hook.type")).toBe("question");
    expect(u.searchParams.get("min_score")).toBe("0.5");
    expect(u.searchParams.get("page_size")).toBe("20");
    expect(screen.getByText("dna.hook.type=question")).toBeTruthy();
  });

  it("writes search / platform / score changes to the URL", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();
    render(<LibraryView search="" onNavigate={onNavigate} />);
    await screen.findByText("cap-1");
    await user.type(screen.getByLabelText("Search library"), "abs{Enter}");
    expect(onNavigate).toHaveBeenLastCalledWith("q=abs");
    await user.selectOptions(screen.getByLabelText("Platform"), "youtube");
    expect(onNavigate).toHaveBeenLastCalledWith("platform=youtube");
    fireEvent.change(screen.getByLabelText("Min score (0–100)"), { target: { value: "60" } });
    expect(onNavigate).toHaveBeenLastCalledWith("min_score=0.6");
  });

  it("builds a dna filter from the field list with facet suggestions", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();
    render(<LibraryView search="q=x" onNavigate={onNavigate} />);
    await screen.findByText("cap-1");
    await waitFor(() => expect(screen.getByRole("option", { name: "hook.type" })).toBeTruthy());
    await user.selectOptions(screen.getByLabelText("DNA field"), "hook.type");
    // facet counts are shown as suggestions
    await user.click(screen.getByRole("button", { name: "question (4)" }));
    await user.click(screen.getByRole("button", { name: "Add filter" }));
    expect(onNavigate).toHaveBeenLastCalledWith("q=x&dna.hook.type=question");
  });

  it("removes a dna filter chip", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();
    render(<LibraryView search="dna.hook.type=question&dna.emotion.primary=awe" onNavigate={onNavigate} />);
    await screen.findByText("cap-1");
    await user.click(screen.getByLabelText("Remove dna.hook.type"));
    expect(onNavigate).toHaveBeenLastCalledWith("dna.emotion.primary=awe");
  });

  it("toggles pattern tags from the PatternPanel and resets the page", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();
    const { rerender } = render(<LibraryView search="page=3" onNavigate={onNavigate} />);
    await user.click(await screen.findByRole("button", { name: /before-after/ }));
    expect(onNavigate).toHaveBeenLastCalledWith("tags=before-after");
    rerender(<LibraryView search="tags=before-after" onNavigate={onNavigate} />);
    await user.click(await screen.findByRole("button", { name: /before-after/ }));
    expect(onNavigate).toHaveBeenLastCalledWith("");
  });

  it("paginates via the URL", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();
    render(<LibraryView search="page=2" onNavigate={onNavigate} />);
    await screen.findByText("Page 2 of 3");
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(onNavigate).toHaveBeenLastCalledWith("page=3");
    await user.click(screen.getByRole("button", { name: "Previous" }));
    expect(onNavigate).toHaveBeenLastCalledWith("");
  });

  it("selects clips and links Export PDF to the ids route", async () => {
    const user = userEvent.setup();
    render(<LibraryView search="" onNavigate={vi.fn()} />);
    await screen.findByText("cap-1");
    expect((screen.getByRole("button", { name: "Export PDF" }) as HTMLButtonElement).disabled).toBe(true);
    await user.click(screen.getByLabelText("Select cap-1"));
    await user.click(screen.getByLabelText("Select cap-2"));
    const link = screen.getByRole("link", { name: "Export PDF (2)" });
    expect(new URL(link.getAttribute("href")!).searchParams.get("ids")).toBe("1,2");
    expect(screen.getAllByRole("link", { name: "PDF" })).toHaveLength(2);
  });

  it("shows an error when the request fails", async () => {
    fetchMock.mockImplementation(async (url: string) =>
      new URL(url).pathname.endsWith("fields")
        ? json({ fields: [] })
        : new Response(JSON.stringify({ detail: "kaput" }), { status: 500 }),
    );
    render(<LibraryView search="" onNavigate={vi.fn()} />);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("The server had a problem. Please try again.");
    expect(alert.textContent).not.toContain("kaput");
  });

  it("renders a select per facet field and writes the choice to the URL", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();
    render(<LibraryView search="q=x" onNavigate={onNavigate} />);
    const hook = await screen.findByLabelText("Filter hook.type");
    expect(screen.getByLabelText("Filter emotion.primary")).toBeTruthy();
    await user.selectOptions(hook, "bold_claim");
    expect(onNavigate).toHaveBeenLastCalledWith("q=x&dna.hook.type=bold_claim");
  });

  it("preselects a field filter from the URL and clears it with Any", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();
    render(<LibraryView search="dna.hook.type=question&dna.emotion.primary=awe" onNavigate={onNavigate} />);
    const hook = (await screen.findByLabelText("Filter hook.type")) as HTMLSelectElement;
    expect(hook.value).toBe("question");
    await user.selectOptions(hook, "");
    expect(onNavigate).toHaveBeenLastCalledWith("dna.emotion.primary=awe");
  });

  it("keeps a URL value that has no facet selectable", async () => {
    render(<LibraryView search="dna.hook.type=before_after" onNavigate={vi.fn()} />);
    const hook = (await screen.findByLabelText("Filter hook.type")) as HTMLSelectElement;
    expect(hook.value).toBe("before_after");
  });

  it("shows the backend 422 message for a bad filter", async () => {
    fetchMock.mockImplementation(async (url: string) =>
      new URL(url).pathname.endsWith("fields")
        ? json({ fields: [] })
        : new Response(JSON.stringify({ detail: [{ loc: ["query", "dna.hook.type"], msg: "Invalid value" }] }), { status: 422 }),
    );
    render(<LibraryView search="dna.hook.type=zzz" onNavigate={vi.fn()} />);
    expect((await screen.findByRole("alert")).textContent).toContain("Invalid value");
  });
});

describe("listLibrary", () => {
  it("unwraps the paginated envelope and still accepts a bare array", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json({ items: [item("1")], total: 1, page: 1, page_size: 20 })));
    expect((await listLibrary()).map((i) => i.id)).toEqual(["1"]);
    vi.stubGlobal("fetch", vi.fn(async () => json([item("2")])));
    expect((await listLibrary()).map((i) => i.id)).toEqual(["2"]);
    vi.unstubAllGlobals();
  });
});
