import { cleanup, render, screen } from "@testing-library/react";
import { usePathname } from "next/navigation";
import { afterEach, describe, expect, it, vi } from "vitest";
import NavLinks from "./NavLinks";

vi.mock("next/navigation", () => ({ usePathname: vi.fn() }));

afterEach(() => {
  cleanup();
  vi.mocked(usePathname).mockReset();
});

function link(name: string) {
  return screen.getByRole("link", { name });
}

describe("NavLinks", () => {
  it("marks Library active on /library", () => {
    vi.mocked(usePathname).mockReturnValue("/library");
    render(<NavLinks />);
    expect(link("Library").getAttribute("aria-current")).toBe("page");
    expect(link("Search").hasAttribute("aria-current")).toBe(false);
    expect(link("Reports").hasAttribute("aria-current")).toBe(false);
  });

  it("marks Reports active on a nested reports path", () => {
    vi.mocked(usePathname).mockReturnValue("/reports/abc");
    render(<NavLinks />);
    expect(link("Reports").getAttribute("aria-current")).toBe("page");
    expect(link("Search").hasAttribute("aria-current")).toBe(false);
    expect(link("Library").hasAttribute("aria-current")).toBe(false);
  });

  it("marks Search active only on /", () => {
    vi.mocked(usePathname).mockReturnValue("/");
    render(<NavLinks />);
    expect(link("Search").getAttribute("aria-current")).toBe("page");
    expect(link("Library").hasAttribute("aria-current")).toBe(false);
    expect(link("Reports").hasAttribute("aria-current")).toBe(false);
  });
});
