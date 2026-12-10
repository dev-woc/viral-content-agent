import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import PatternDeltaPanel from "./PatternDeltaPanel";
import PatternPanel from "./PatternPanel";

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
