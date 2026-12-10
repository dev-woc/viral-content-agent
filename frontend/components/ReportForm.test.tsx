import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api/phase2";
import ReportForm, { isEmail, validateReport } from "./ReportForm";

describe("validateReport / isEmail", () => {
  it("validates emails", () => {
    expect(isEmail("a@b.co")).toBe(true);
    expect(isEmail("nope")).toBe(false);
    expect(isEmail("a@b")).toBe(false);
  });
  it("flags missing required fields", () => {
    const e = validateReport({
      name: " ",
      niche: "",
      keywords: [],
      accounts: [],
      platforms: [],
      frequency: "weekly",
      delivery: { email: [] },
    });
    expect(Object.keys(e).sort()).toEqual(["keywords", "name", "niche", "platforms"]);
  });
});

async function fillValid(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("Name"), "Weekly fitness");
  await user.type(screen.getByLabelText("Niche"), "fitness");
  await user.type(screen.getByLabelText("Keywords"), "gym{Enter}");
  await user.type(screen.getByLabelText("Accounts"), "@coach,");
}

describe("ReportForm", () => {
  it("blocks submit and shows client-side errors", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(<ReportForm onSubmit={onSubmit} />);
    await user.click(screen.getByRole("button", { name: "Create report" }));
    expect(screen.getByText("Name is required")).toBeTruthy();
    expect(screen.getByText("Niche is required")).toBeTruthy();
    expect(screen.getByText("Add at least one keyword or account")).toBeTruthy();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("rejects invalid email chips", async () => {
    const user = userEvent.setup();
    render(<ReportForm onSubmit={vi.fn()} />);
    await user.type(screen.getByLabelText("Delivery emails"), "bad{Enter}");
    expect(screen.getByText("Invalid email: bad")).toBeTruthy();
    expect(screen.queryByLabelText("Remove bad")).toBeNull();
  });

  it("requires a platform", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(<ReportForm onSubmit={onSubmit} />);
    await fillValid(user);
    for (const cb of screen.getAllByRole("checkbox")) await user.click(cb);
    await user.click(screen.getByRole("button", { name: "Create report" }));
    expect(screen.getByText("Select at least one platform")).toBeTruthy();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("submits the expected payload", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<ReportForm onSubmit={onSubmit} />);
    await fillValid(user);
    await user.type(screen.getByLabelText("Delivery emails"), "me@example.com{Enter}");
    await user.click(screen.getByRole("checkbox", { name: "Reddit" }));
    await user.selectOptions(screen.getByLabelText("Frequency"), "daily");
    await user.click(screen.getByRole("button", { name: "Create report" }));
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1));
    expect(onSubmit.mock.calls[0][0]).toEqual({
      name: "Weekly fitness",
      niche: "fitness",
      keywords: ["gym"],
      accounts: ["@coach"],
      platforms: ["tiktok", "instagram", "youtube", "twitter"],
      frequency: "daily",
      delivery: { email: ["me@example.com"] },
    });
  });

  it("shows per-field server 422 errors", async () => {
    const detail = [{ loc: ["body", "niche"], msg: "niche too vague", type: "value_error" }];
    const onSubmit = vi.fn().mockRejectedValue(new ApiError(422, detail, "422"));
    const user = userEvent.setup();
    render(<ReportForm onSubmit={onSubmit} />);
    await fillValid(user);
    await user.click(screen.getByRole("button", { name: "Create report" }));
    expect(await screen.findByText("niche too vague")).toBeTruthy();
  });

  it("shows generic server errors and loading state", async () => {
    let reject!: (e: Error) => void;
    const onSubmit = vi.fn().mockReturnValue(new Promise((_, r) => (reject = r)));
    const user = userEvent.setup();
    render(<ReportForm onSubmit={onSubmit} />);
    await fillValid(user);
    await user.click(screen.getByRole("button", { name: "Create report" }));
    const btn = await screen.findByRole("button", { name: "Creating…" });
    expect((btn as HTMLButtonElement).disabled).toBe(true);
    reject(new Error("500: boom"));
    expect(await screen.findByText("500: boom")).toBeTruthy();
  });
});
