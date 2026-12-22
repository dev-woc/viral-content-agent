import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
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

let fetchMock: ReturnType<typeof vi.fn>;

function mockLibraryResponse(body: { items: ReturnType<typeof item>[]; total: number; page?: number; page_size?: number }) {
  fetchMock = vi.fn(async (url: string) => {
    const u = new URL(url);
    if (u.pathname === "/api/library/fields") return json({ fields: [] });
    return json({
      items: body.items,
      total: body.total,
      page: body.page ?? Number(u.searchParams.get("page") ?? 1),
      page_size: body.page_size ?? 20,
      patterns: [],
    });
  });
  vi.stubGlobal("fetch", fetchMock);
}

afterEach(() => vi.unstubAllGlobals());

describe("LibraryView — empty states", () => {
  beforeEach(() => {
    mockLibraryResponse({ items: [], total: 0 });
  });

  it("shows the empty-library message with a link to Search, and no export/pagination controls", async () => {
    render(<LibraryView search="" onNavigate={vi.fn()} />);
    await screen.findByText(/Your library is empty\. Save clips from Search to collect their ContentDNA here/);
    const link = screen.getByRole("link", { name: "Go to Search" });
    expect(link.getAttribute("href")).toBe("/");
    expect(screen.queryByRole("button", { name: /Export PDF/ })).toBeNull();
    expect(screen.queryByRole("link", { name: /Export PDF/ })).toBeNull();
    expect(screen.queryByRole("navigation", { name: "Pagination" })).toBeNull();
    expect(screen.queryByText(/Nothing matches/)).toBeNull();
  });
});

describe("LibraryView — filtered empty state", () => {
  beforeEach(() => {
    mockLibraryResponse({ items: [], total: 0 });
  });

  it("shows 'No clips match these filters' and clears filters on click", async () => {
    const onNavigate = vi.fn();
    const user = userEvent.setup();
    render(<LibraryView search="q=zzz" onNavigate={onNavigate} />);
    await screen.findByText("No clips match these filters");
    await user.click(screen.getByRole("button", { name: "Clear filters" }));
    await waitFor(() => expect(onNavigate).toHaveBeenCalledWith(""));
  });
});

describe("LibraryView — pluralization", () => {
  it("shows '1 saved clip' for a single item and hides pagination", async () => {
    mockLibraryResponse({ items: [item("1")], total: 1 });
    render(<LibraryView search="" onNavigate={vi.fn()} />);
    await screen.findByText("1 saved clip");
    expect(screen.queryByRole("navigation", { name: "Pagination" })).toBeNull();
  });

  it("shows 'N saved clips' for multiple items and hides pagination when totalPages <= 1", async () => {
    mockLibraryResponse({ items: [item("1"), item("2"), item("3")], total: 3 });
    render(<LibraryView search="" onNavigate={vi.fn()} />);
    await screen.findByText("3 saved clips");
    expect(screen.queryByRole("navigation", { name: "Pagination" })).toBeNull();
  });
});
