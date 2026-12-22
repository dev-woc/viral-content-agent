import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, request, userMessage } from "./api";

describe("userMessage", () => {
  it("maps 404 to a friendly not-found message", () => {
    expect(userMessage(new ApiError(404, "Report not found", "404: Report not found"))).toBe("Not found");
  });

  it("joins 422 validation messages", () => {
    const detail = [
      { loc: ["body", "name"], msg: "a" },
      { loc: ["body", "niche"], msg: "b" },
    ];
    expect(userMessage(new ApiError(422, detail, "422: ..."))).toBe("a; b");
  });

  it("returns a friendly message for 5xx errors", () => {
    expect(userMessage(new ApiError(500, "kaput", "500: kaput"))).toBe(
      "The server had a problem. Please try again.",
    );
  });

  it("returns a friendly message for a fetch network TypeError", () => {
    expect(userMessage(new TypeError("Failed to fetch"))).toBe(
      "Can't reach the server. Check your connection and try again.",
    );
  });

  it("passes through plain Error messages unchanged", () => {
    expect(userMessage(new Error("x"))).toBe("x");
  });
});

describe("request + userMessage", () => {
  let fetchMock: ReturnType<typeof vi.fn>;
  beforeEach(() => {
    fetchMock = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    vi.stubGlobal("fetch", fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  it("surfaces a network error from a rejected fetch as a friendly message", async () => {
    await expect(request("/api/whatever")).rejects.toBeInstanceOf(TypeError);
    try {
      await request("/api/whatever");
      throw new Error("expected request() to reject");
    } catch (e) {
      expect(userMessage(e)).toBe("Can't reach the server. Check your connection and try again.");
    }
  });
});
