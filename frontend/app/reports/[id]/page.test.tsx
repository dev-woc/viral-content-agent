import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ReportConfig } from "@/lib/api/phase2";
import ReportDetailPage from "./page";

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "does-not-exist" }),
}));

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const reportFixture: ReportConfig = {
  id: "r1",
  name: "Weekly Fitness Report",
  niche: "fitness",
  keywords: ["protein"],
  accounts: [],
  platforms: ["tiktok"],
  frequency: "weekly",
  delivery: { email: ["a@example.com"] },
  enabled: true,
  next_run_at: null,
  last_run_at: null,
  created_at: "2026-01-01T00:00:00Z",
};

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ReportDetailPage", () => {
  it("renders a clean not-found state when the report doesn't exist, without a second request", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      const u = new URL(url);
      if (u.pathname === "/api/reports/does-not-exist") {
        return jsonResponse({ detail: "Report not found" }, 404);
      }
      throw new Error(`unexpected fetch: ${u.pathname}`);
    });

    render(<ReportDetailPage />);

    expect(await screen.findByText(/This report doesn't exist or was deleted/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Run now/ })).toBeNull();

    const text = document.body.textContent ?? "";
    expect(text).not.toMatch(/\d{3}:/);

    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("shows the Run now button and the no-runs message once the report loads with no runs", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      const u = new URL(url);
      if (u.pathname === "/api/reports/does-not-exist") {
        return jsonResponse(reportFixture, 200);
      }
      if (u.pathname === "/api/reports/does-not-exist/runs") {
        return jsonResponse([], 200);
      }
      throw new Error(`unexpected fetch: ${u.pathname}`);
    });

    render(<ReportDetailPage />);

    expect(await screen.findByRole("button", { name: /Run now/ })).toBeTruthy();
    expect(await screen.findByText("This report has not run yet.")).toBeTruthy();
  });
});
