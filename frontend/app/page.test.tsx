import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Home from "./page";

// Lets individual tests shrink the client-side search timeout without fake timers.
const timeout = vi.hoisted(() => ({ ms: undefined as number | undefined }));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    search: (body: Parameters<typeof actual.search>[0], opts?: Parameters<typeof actual.search>[1]) =>
      actual.search(body, timeout.ms === undefined ? opts : { ...opts, timeoutMs: timeout.ms }),
  };
});

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

async function runSearch(query = "cats") {
  const user = userEvent.setup();
  render(<Home />);
  await user.type(screen.getByLabelText("Query"), query);
  await user.click(screen.getByRole("button", { name: "Search" }));
  return user;
}

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  vi.spyOn(console, "warn").mockImplementation(() => {});
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  timeout.ms = undefined;
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Home search page", () => {
  it("shows a single friendly alert when every selected source failed", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse({
        results: [],
        errors: [
          "tiktok: ConnectorUnavailable: TikTok is unavailable: TIKTOK_RESEARCH_TOKEN is not set (see PRD section 12 Q2)",
          "youtube: ConnectorUnavailable: YOUTUBE_API_KEY is not set",
        ],
        patterns: [],
      }),
    );
    await runSearch();

    expect(await screen.findByText(/Search isn't available yet/)).toBeTruthy();
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    const text = document.body.textContent ?? "";
    for (const leaked of ["ConnectorUnavailable", "TIKTOK_RESEARCH_TOKEN", "YOUTUBE_API_KEY", "PRD", "No results."]) {
      expect(text).not.toContain(leaked);
    }
    expect(screen.queryByText(/No viral clips found/)).toBeNull();
    expect(screen.queryByText("Some sources had problems:")).toBeNull();
  });

  it("shows friendly partial-failure messages and the empty state", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ results: [], errors: ["tiktok: X: Y"] }));
    await runSearch("cats");

    expect(await screen.findByText('No viral clips found for "cats" in 7d. Try a broader keyword or longer timeframe.')).toBeTruthy();
    expect(screen.getByText("Some sources had problems:")).toBeTruthy();
    expect(screen.getByText("TikTok isn't available right now.")).toBeTruthy();
    expect(screen.queryByText(/Search isn't available yet/)).toBeNull();
    expect(document.body.textContent).not.toContain("tiktok: X: Y");
  });

  it("shows a timeout message and re-enables the Search button", async () => {
    timeout.ms = 30;
    fetchMock.mockImplementation(
      (_url: string, init?: RequestInit) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
        }),
    );
    await runSearch();

    expect(await screen.findByText("Search took too long. Please try again.")).toBeTruthy();
    await waitFor(() =>
      expect((screen.getByRole("button", { name: "Search" }) as HTMLButtonElement).disabled).toBe(false),
    );
    expect((screen.getByLabelText("Query") as HTMLInputElement).value).toBe("cats");
  });

  it("announces loading in a polite live region", async () => {
    let resolve!: (r: Response) => void;
    fetchMock.mockReturnValue(new Promise<Response>((r) => (resolve = r)));
    render(<Home />);
    const status = screen.getByRole("status");
    expect(status.getAttribute("aria-live")).toBe("polite");
    expect(status.textContent).toBe("");

    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Query"), "cats");
    await user.click(screen.getByRole("button", { name: "Search" }));

    const loading = await screen.findByText("Searching and analysing clips… this can take a minute.");
    expect(loading).toBe(status);
    expect(loading.getAttribute("role")).toBe("status");
    expect(loading.getAttribute("aria-live")).toBe("polite");

    resolve(jsonResponse({ results: [], errors: [] }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe(""));
  });

  it("shows a generic message for non-2xx responses without leaking details", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: "boom secret" }, 500));
    await runSearch();

    expect(await screen.findByText("Search failed. Please try again later.")).toBeTruthy();
    expect(document.body.textContent).not.toContain("boom secret");
    expect(console.warn).toHaveBeenCalled();
  });
});
