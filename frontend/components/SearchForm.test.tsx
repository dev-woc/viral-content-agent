import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import SearchForm, { AVAILABLE_PLATFORMS, PLATFORMS } from "./SearchForm";

describe("PLATFORMS / AVAILABLE_PLATFORMS", () => {
  it("only lists available platforms as available", () => {
    expect(AVAILABLE_PLATFORMS).toEqual(["youtube"]);
    expect(PLATFORMS.find((p) => p.value === "tiktok")?.available).toBe(false);
  });
});

describe("SearchForm", () => {
  it("renders TikTok disabled, unchecked and marked coming soon", () => {
    render(<SearchForm onSubmit={vi.fn()} loading={false} />);
    const tiktok = screen.getByRole("checkbox", { name: /TikTok/ }) as HTMLInputElement;
    expect(tiktok.disabled).toBe(true);
    expect(tiktok.checked).toBe(false);
    expect(screen.getByText("(coming soon)")).toBeTruthy();
    const youtube = screen.getByRole("checkbox", { name: /YouTube Shorts/ }) as HTMLInputElement;
    expect(youtube.disabled).toBe(false);
    expect(youtube.checked).toBe(true);
  });

  it("requires at least one platform", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(<SearchForm onSubmit={onSubmit} loading={false} />);
    await user.type(screen.getByLabelText("Query"), "cats");
    expect(screen.queryByText("Select at least one platform")).toBeNull();
    expect(screen.getByRole("group").getAttribute("aria-describedby")).toBeNull();

    await user.click(screen.getByRole("checkbox", { name: /YouTube Shorts/ }));
    const hint = screen.getByText("Select at least one platform");
    expect(screen.getByRole("group").getAttribute("aria-describedby")).toBe(hint.id);
    const btn = screen.getByRole("button", { name: "Search" }) as HTMLButtonElement;
    expect(btn.disabled).toBe(true);

    // Clicking the disabled TikTok box must not select it.
    await user.click(screen.getByRole("checkbox", { name: /TikTok/ }));
    expect((screen.getByRole("checkbox", { name: /TikTok/ }) as HTMLInputElement).checked).toBe(false);
    expect(btn.disabled).toBe(true);
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("submits only available platforms", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(<SearchForm onSubmit={onSubmit} loading={false} />);
    await user.type(screen.getByLabelText("Query"), "  cats  ");
    await user.click(screen.getByRole("button", { name: "Search" }));
    expect(onSubmit).toHaveBeenCalledTimes(1);
    expect(onSubmit.mock.calls[0][0]).toEqual({
      query: "cats",
      platforms: ["youtube"],
      timeframe: "7d",
      top_n: 10,
    });
  });
});
