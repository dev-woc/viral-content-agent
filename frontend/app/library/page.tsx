"use client";

import { Suspense } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import LibraryView from "@/components/LibraryView";

function LibraryRoute() {
  const router = useRouter();
  const pathname = usePathname();
  const sp = useSearchParams();
  return (
    <LibraryView
      search={sp.toString()}
      onNavigate={(qs) => router.replace(qs ? `${pathname}?${qs}` : pathname)}
    />
  );
}

export default function LibraryPage() {
  return (
    <Suspense fallback={<p className="text-sm text-gray-600">Loading…</p>}>
      <LibraryRoute />
    </Suspense>
  );
}
