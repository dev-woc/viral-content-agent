import type { Metadata } from "next";
import NavLinks from "@/components/NavLinks";
import "./globals.css";

export const metadata: Metadata = {
  title: "Viral Content Agent",
  description: "Find viral short-form clips and extract their ContentDNA",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-gray-50 text-gray-900">
        <header className="border-b bg-white">
          <nav
            aria-label="Main"
            className="mx-auto flex max-w-4xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2 sm:gap-6"
          >
            <span className="whitespace-nowrap font-semibold">
              <span className="sm:hidden">VCA</span>
              <span className="hidden sm:inline">Viral Content Agent</span>
            </span>
            <NavLinks />
          </nav>
        </header>
        <main className="mx-auto max-w-4xl px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
