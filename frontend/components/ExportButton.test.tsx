import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ExportButton from "./ExportButton";

let createUrl: ReturnType<typeof vi.fn>;
let clicked: string[];

beforeEach(() => {
  createUrl = vi.fn(() => "blob:fake");
  (URL as unknown as Record<string, unknown>).createObjectURL = createUrl;
  (URL as unknown as Record<string, unknown>).revokeObjectURL = vi.fn();
  clicked = [];
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    clicked.push(this.download);
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("ExportButton", () => {
  it("downloads the pdf and shows a loading state", async () => {
    let resolve!: (r: Response) => void;
    const fetchMock = vi.fn((_url: string) => new Promise<Response>((r) => (resolve = r)));
    vi.stubGlobal("fetch", fetchMock);
    render(<ExportButton target={{ kind: "report", id: "r1" }} />);

    await userEvent.click(screen.getByRole("button", { name: "Export PDF" }));
    const busy = screen.getByRole("button", { name: /Exporting/ }) as HTMLButtonElement;
    expect(busy.disabled).toBe(true);
    expect(String(fetchMock.mock.calls[0][0])).toMatch(/\/api\/reports\/r1\/pdf$/);

    resolve(new Response("%PDF-1.3", { status: 200 }));
    await waitFor(() => expect(clicked).toEqual(["report-r1.pdf"]));
    expect((screen.getByRole("button", { name: "Export PDF" }) as HTMLButtonElement).disabled).toBe(false);
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("shows an error and re-enables the button on failure", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "Report not found" }), { status: 404 })));
    render(<ExportButton target={{ kind: "report", id: "nope" }} label="Download" />);
    await userEvent.click(screen.getByRole("button", { name: "Download" }));
    expect((await screen.findByRole("alert")).textContent).toBe("Report not found");
    expect(clicked).toEqual([]);
    expect((screen.getByRole("button", { name: "Download" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("uses library filters in the request", async () => {
    const fetchMock = vi.fn(async (_url: string) => new Response("%PDF", { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    render(<ExportButton target={{ kind: "library", query: { platform: "tiktok" } }} filename="mine.pdf" />);
    await userEvent.click(screen.getByRole("button"));
    await waitFor(() => expect(clicked).toEqual(["mine.pdf"]));
    expect(String(fetchMock.mock.calls[0][0])).toMatch(/\/api\/library\/pdf\?platform=tiktok$/);
  });
});
