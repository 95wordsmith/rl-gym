"use client";

import Link from "next/link";

import { PageHeader } from "@/components/common";
import { Markdown } from "@/components/markdown";
import { Card, CardBody } from "@/components/ui/primitives";
import { GROUPS, START } from "@/lib/handbook";

export default function HandbookPage() {
  return (
    <div>
      <PageHeader title="Handbook" description="Everything this platform can do, in plain language. Search for a word at any time, or open the chapter that belongs to a page with the book symbol at the top of that page." />
      <Card>
        <CardBody className="px-5 py-4">
          <Markdown source={START.source} anchors className="max-w-4xl text-[13.5px] leading-relaxed" />
        </CardBody>
      </Card>
      <h2 id="all-chapters" className="mb-2 mt-6 text-[15px] font-semibold">
        All chapters
      </h2>
      <div className="flex flex-col gap-4">
        {GROUPS.map((group) => (
          <section key={group.title} aria-label={group.title}>
            <h3 className="mb-1.5 text-xs font-medium uppercase tracking-wide text-subtle">{group.title}</h3>
            <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
              {group.chapters.map((chapter) => (
                <Link key={chapter.slug} href={`/handbook/${chapter.slug}`} className="rounded-md border border-border bg-background px-3.5 py-2.5 transition-colors hover:border-accent/50 hover:bg-surface">
                  <p className="text-[13px] font-medium">{chapter.title}</p>
                  <p className="mt-0.5 text-xs text-muted">{chapter.summary}</p>
                </Link>
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
