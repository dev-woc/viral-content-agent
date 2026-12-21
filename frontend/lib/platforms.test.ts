import { describe, expect, it } from "vitest";
import { PLATFORMS } from "@/components/SearchForm";
import { AVAILABLE_PLATFORM_VALUES, PLATFORM_OPTIONS } from "@/lib/platforms";

describe("platforms", () => {
  it("only youtube is currently available", () => {
    expect(AVAILABLE_PLATFORM_VALUES).toEqual(["youtube"]);
  });

  it("SearchForm's PLATFORMS are a subset of the shared PLATFORM_OPTIONS", () => {
    expect(PLATFORMS.every((p) => PLATFORM_OPTIONS.some((o) => o.value === p.value))).toBe(true);
  });
});
