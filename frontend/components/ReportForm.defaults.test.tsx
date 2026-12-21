import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import ReportForm from "./ReportForm";

async function fillValid(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("Name"), "Weekly fitness");
  await user.type(screen.getByLabelText("Niche"), "fitness");
  await user.type(screen.getByLabelText("Keywords"), "gym{Enter}");
  await user.type(screen.getByLabelText("Accounts"), "@coach,");
}

describe("ReportForm platform defaults", () => {
  it("only YouTube Shorts is checked and enabled by default", () => {
    render(<ReportForm onSubmit={vi.fn()} />);
    const checked = screen.getAllByRole("checkbox").filter((cb) => (cb as HTMLInputElement).checked);
    expect(checked).toHaveLength(1);
    const youtube = screen.getByRole("checkbox", { name: "YouTube Shorts" }) as HTMLInputElement;
    expect(youtube.checked).toBe(true);
    expect(youtube.disabled).toBe(false);
  });

  it("renders the other platforms disabled, unchecked, and marked coming soon", () => {
    render(<ReportForm onSubmit={vi.fn()} />);
    for (const name of [/^TikTok/, /^Instagram Reels/, /^Twitter \/ X/, /^Reddit/]) {
      const cb = screen.getByRole("checkbox", { name }) as HTMLInputElement;
      expect(cb.disabled).toBe(true);
      expect(cb.checked).toBe(false);
    }
    expect(screen.getAllByText("(coming soon)")).toHaveLength(4);
  });

  it("does not check a disabled checkbox when clicked", async () => {
    const user = userEvent.setup();
    render(<ReportForm onSubmit={vi.fn()} />);
    const tiktok = screen.getByRole("checkbox", { name: /^TikTok/ }) as HTMLInputElement;
    await user.click(tiktok);
    expect(tiktok.checked).toBe(false);
  });

  it("submits with platforms: [\"youtube\"] by default", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<ReportForm onSubmit={onSubmit} />);
    await fillValid(user);
    await user.click(screen.getByRole("button", { name: "Create report" }));
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    expect(onSubmit.mock.calls[0][0].platforms).toEqual(["youtube"]);
  });

  it("shows the platform error when YouTube is unchecked before submit", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(<ReportForm onSubmit={onSubmit} />);
    await fillValid(user);
    await user.click(screen.getByRole("checkbox", { name: "YouTube Shorts" }));
    await user.click(screen.getByRole("button", { name: "Create report" }));
    expect(screen.getByText("Select at least one platform")).toBeTruthy();
    expect(onSubmit).not.toHaveBeenCalled();
  });
});
