"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useCan } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const TABS: Array<{ href: string; label: string; match: (path: string) => boolean; review?: boolean; data?: boolean }> = [
  { href: "/sft", label: "Projects", match: (path: string) => path === "/sft" || path.startsWith("/sft/projects") },
  { href: "/sft/authoring", label: "Authoring", match: (path: string) => path.startsWith("/sft/authoring") },
  { href: "/sft/review", label: "Review queue", match: (path: string) => path.startsWith("/sft/review"), review: true },
  { href: "/sft/datasets", label: "Datasets", match: (path: string) => path.startsWith("/sft/datasets"), data: true },
  { href: "/sft/coverage", label: "Coverage", match: (path: string) => path.startsWith("/sft/coverage"), data: true },
];

/** The parts of the SFT module. A part appears here when it works. */
export default function SftLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const can = useCan();
  // The queue is for those who review; the numbers beside it for everyone but annotators.
  // Datasets and coverage likewise: an annotator writes, and does not read what the others wrote.
  const tabs = TABS.filter((tab) => (!tab.review || can.sftReview || can.sftData) && (!tab.data || can.sftData));
  return (
    <div>
      <nav aria-label="SFT" className="mb-4 flex gap-1 border-b border-border">
        {tabs.map((tab) => {
          const active = tab.match(pathname);
          return (
            <Link
              key={tab.href}
              href={tab.href}
              aria-current={active ? "page" : undefined}
              className={cn("-mb-px border-b-2 px-3 py-1.5 text-[13px] font-medium", active ? "border-accent text-foreground" : "border-transparent text-muted hover:text-foreground")}
            >
              {tab.label}
            </Link>
          );
        })}
      </nav>
      {children}
    </div>
  );
}
