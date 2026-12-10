import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import PatternDeltaPanel from "./PatternDeltaPanel";
import PatternPanel from "./PatternPanel";
import Home from "@/app/page";

describe("PatternPanel", () => {
  it("renders tags with counts and frequency bars", () => {
    render(
      <PatternPanel
        patterns={[
          { tag: "question-hook", count: 6, frequency: 0.6 },
          { tag: "before-after", count: 3, frequency: 0.3 },
        ]}
      />,
    );
    expect(screen.getByText("question-hook")).toBeTruthy();
    expect(screen.getByText("6 · 60%")).toBeTruthy();
    expect(screen.getByTestId("bar-before-after").style.width).toBe("30%");
  });

  it("derives frequency from totalClips when absent", () => {
    render(<PatternPanel patterns={[{ tag: "t", count: 2 }]} totalClips={4} />);
    expect(screen.getByText("2 · 50%")).toBeTruthy();
  });

  it.each([undefined, null, []])("renders nothing when patterns is %j", (p) => {
    const { container } = render(<PatternPanel patterns={p as undefined} />);
    expect(container.innerHTML).toBe("");
  });

  it("calls onTagClick and reflects selection", () => {
    const onTagClick = vi.fn();
    render(
      <PatternPanel
        patterns={[{ tag: "a", count: 1 }, { tag: "b", count: 1 }]}
        selectedTags={["b"]}
        onTagClick={onTagClick}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: /^a/ }));
    expect(onTagClick).toHaveBeenCalledWith("a");
    expect(screen.getByRole("button", { name: /^b/ }).getAttribute("aria-pressed")).toBe("true");
  });

  it("has no buttons without onTagClick", () => {
    render(<PatternPanel patterns={[{ tag: "a", count: 1 }]} />);
    expect(screen.queryByRole("button")).toBeNull();
  });
});

describe("PatternDeltaPanel", () => {
  it("renders new / rising / fading groups with arrows and percentages", () => {
    render(
      <PatternDeltaPanel
        delta={{
          new: [{ tag: "stitch" }],
          rising: [{ tag: "pov", change: 0.4 }],
          fading: [{ tag: "duet", change: -0.25 }],
        }}
      />,
    );
    const rising = screen.getByTestId("delta-rising");
    expect(rising.textContent).toContain("▲");
    expect(rising.textContent).toContain("pov");
    expect(rising.textContent).toContain("+40%");
    const fading = screen.getByTestId("delta-fading");
    expect(fading.textContent).toContain("▼");
    expect(fading.textContent).toContain("-25%");
    expect(screen.getByTestId("delta-new").textContent).toContain("stitch");
  });

  it("shows an empty message when nothing changed and hides when missing", () => {
    const { rerender, container } = render(<PatternDeltaPanel delta={{ new: [], rising: [], fading: [] }} />);
    expect(screen.getByText(/No changes/)).toBeTruthy();
    rerender(<PatternDeltaPanel delta={null} />);
    expect(container.innerHTML).toBe("");
  });
});

describe("PatternDeltaPanel backend shape", () => {
  it("renders falling as Fading, dropped, and pattern-keyed items", () => {
    render(
      <PatternDeltaPanel
        delta={{
          new: [{ pattern: "loop ending" }],
          rising: [{ tag: "pov", change: 1 }],
          falling: [{ tag: "duet", change: -0.75 }],
          dropped: [{ tag: "stitch", change: null }],
        }}
      />,
    );
    expect(screen.getByTestId("delta-new").textContent).toContain("loop ending");
    expect(screen.getByTestId("delta-fading").textContent).toContain("duet");
    expect(screen.getByTestId("delta-fading").textContent).toContain("-75%");
    expect(screen.getByTestId("delta-dropped").textContent).toContain("stitch");
    expect(screen.getByTestId("delta-rising").textContent).toContain("+100%");
  });

  it("is empty when every backend list is empty", () => {
    render(<PatternDeltaPanel delta={{ new: [], dropped: [], rising: [], falling: [] }} />);
    expect(screen.getByText(/No changes/)).toBeTruthy();
  });
});

describe("PatternPanel extras", () => {
  it("clamps frequency at 100% when count exceeds totalClips", () => {
    render(<PatternPanel patterns={[{ tag: "t", count: 9 }]} totalClips={3} />);
    expect(screen.getByTestId("bar-t").style.width).toBe("100%");
  });
});

describe("Home search page", () => {
  afterEach(() => vi.unstubAllGlobals());

  const result = (id: string) => ({
    clip: { platform: "tiktok", id, url: `https://x/${id}`, author: "a", caption: `cap-${id}`, posted_at: "", views: 1, likes: 1, comments: 1, shares: null, saves: null, thumbnail: null },
    dna: null,
    virality_score: 0.5,
  });
  const mockSearch = (body: unknown) =>
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body), { status: 200 })));

  it("shows patterns returned by /api/search above the results", async () => {
    mockSearch({
      results: [result("1"), result("2")],
      errors: [],
      patterns: [{ tag: "myth-busting", count: 2, frequency: 1 }],
    });
    render(<Home />);
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "fitness" } });
    fireEvent.submit(screen.getByRole("textbox").closest("form")!);
    expect(await screen.findByRole("region", { name: "Patterns across results" })).toBeTruthy();
    expect(screen.getByText("2 · 100%")).toBeTruthy();
    expect(screen.getByText("cap-1")).toBeTruthy();
  });

  it("omits the patterns panel for an older backend without patterns", async () => {
    mockSearch({ results: [result("1")], errors: [] });
    render(<Home />);
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "fitness" } });
    fireEvent.submit(screen.getByRole("textbox").closest("form")!);
    await screen.findByText("cap-1");
    expect(screen.queryByRole("region", { name: "Patterns across results" })).toBeNull();
  });
});
