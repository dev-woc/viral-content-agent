import type { Metadata } from "next";
import Link from "next/link";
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
          <nav className="mx-auto flex max-w-4xl items-center gap-6 px-4 py-3">
            <span className="font-semibold">Viral Content Agent</span>
            <Link href="/" className="text-sm text-blue-700 hover:underline">
              Search
            </Link>
            <Link href="/reports" className="text-sm text-blue-700 hover:underline">
              Reports
            </Link>
            <Link href="/library" className="text-sm text-blue-700 hover:underline">
              Library
            </Link>
          </nav>
        </header>
        <main className="mx-auto max-w-4xl px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
