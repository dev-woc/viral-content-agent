"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Search" },
  { href: "/reports", label: "Reports" },
  { href: "/library", label: "Library" },
] as const;

const ACTIVE_CLASS =
  "inline-flex items-center min-h-[44px] px-2 text-sm font-semibold text-gray-900 underline underline-offset-4";
const INACTIVE_CLASS =
  "inline-flex items-center min-h-[44px] px-2 text-sm text-blue-700 hover:underline";

function isActive(pathname: string | null, href: string): boolean {
  if (pathname === null) return false;
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export default function NavLinks() {
  const pathname = usePathname();

  return (
    <>
      {LINKS.map(({ href, label }) => {
        const active = isActive(pathname, href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={active ? ACTIVE_CLASS : INACTIVE_CLASS}
          >
            {label}
          </Link>
        );
      })}
    </>
  );
}
