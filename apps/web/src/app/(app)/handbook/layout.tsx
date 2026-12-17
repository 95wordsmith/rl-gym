"use client";

import { BookOpen, Search, X } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import * as React from "react";

import { Button, Card, Input, Select } from "@/components/ui/primitives";
import { chapterOf, GROUPS, headingsOf, type Hit, search } from "@/lib/handbook";
import { cn } from "@/lib/utils";

function Contents({ current }: { current?: string }) {
  const chapter = chapterOf(current);
  const sections = React.useMemo(() => (chapter ? headingsOf(chapter.source).filter((heading) => heading.level === 2) : []), [chapter]);
  // The letters of the glossary stand side by side.
  const letters = sections.length > 0 && sections.every((section) => section.title.length === 1);
  return (
    <nav aria-label="Chapters" className="flex flex-col gap-3 px-2 pb-3 pt-1">
      {GROUPS.map((group) => (
        <div key={group.title}>
          <p className="px-2 pb-0.5 text-[11px] font-medium uppercase tracking-wide text-subtle">{group.title}</p>
          <ul>
            {group.chapters.map((item) => {
              const active = item.slug === current;
              return (
                <li key={item.slug}>
                  <Link href={`/handbook/${item.slug}`} aria-current={active ? "page" : undefined} className={cn("block rounded px-2 py-1 text-[13px] text-muted hover:bg-surface-2 hover:text-foreground", active && "bg-surface-2 font-medium text-foreground")}>
                    {item.title}
                  </Link>
                  {active && sections.length > 1 && (
                    <ul aria-label={`In this chapter: ${item.title}`} className={cn("my-1 ml-2 border-l border-border pl-2", letters && "flex flex-wrap")}>
                      {sections.map((section) => (
                        <li key={section.id}>
                          <a href={`#${section.id}`} className="block rounded px-1.5 py-0.5 text-xs text-muted hover:bg-surface-2 hover:text-foreground">
                            {section.title}
                          </a>
                        </li>
                      ))}
                    </ul>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function Results({ query, hits, onOpen }: { query: string; hits: Hit[]; onOpen: () => void }) {
  if (hits.length === 0)
    return (
      <p className="px-3 py-4 text-xs text-muted">
        Nothing contains all of these words: “{query}”. Try fewer or other words, or look into the{" "}
        <Link href="/handbook/glossary" className="text-accent hover:underline" onClick={onOpen}>
          glossary
        </Link>
        .
      </p>
    );
  return (
    <ol aria-label="Search results" data-testid="handbook-results" className="divide-y divide-border">
      {hits.map((hit) => (
        <li key={hit.href}>
          <Link href={hit.href} onClick={onOpen} className="block px-3 py-2 hover:bg-surface-2">
            <p className="text-[13px] font-medium">{hit.title}</p>
            <p className="text-[11px] text-subtle">
              {hit.title === hit.chapter.title ? "Chapter" : hit.chapter.title}
              {hit.under && ` › ${hit.under}`}
            </p>
            <p className="mt-0.5 text-xs text-muted">
              {hit.snippet.map((part, index) => (part.hit ? <mark key={index} className="rounded-sm bg-accent-soft text-foreground">{part.text}</mark> : <React.Fragment key={index}>{part.text}</React.Fragment>))}
            </p>
          </Link>
        </li>
      ))}
    </ol>
  );
}

/** Search and chapters stay where they are while the text beside them changes. */
export default function HandbookLayout({ children }: { children: React.ReactNode }) {
  const { chapter } = useParams<{ chapter?: string }>();
  const router = useRouter();
  const [query, setQuery] = React.useState("");
  const asked = React.useDeferredValue(query.trim());
  const hits = React.useMemo(() => search(asked), [asked]);
  const searching = asked.length > 1;
  // On a small screen the results stand above the text: make room for what was chosen.
  const opened = () => {
    if (!window.matchMedia("(min-width: 1024px)").matches) setQuery("");
  };

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[280px_minmax(0,1fr)]">
      <aside className="min-w-0 lg:sticky lg:top-4 lg:self-start">
        <Card className="flex flex-col lg:max-h-[calc(100dvh-5rem)]">
          <div className="flex flex-col gap-2 p-2.5">
            <Link href="/handbook" className="flex items-center gap-2 px-1 text-[13px] font-semibold hover:text-accent">
              <BookOpen className="size-4 text-accent" /> Handbook
            </Link>
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 size-4 text-subtle" />
              <Input
                type="search"
                aria-label="Search the handbook"
                className="px-8 [&::-webkit-search-cancel-button]:hidden"
                placeholder="Search…"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Escape") setQuery("");
                  if (event.key === "Enter" && search(query)[0]) {
                    router.push(search(query)[0].href);
                    opened();
                  }
                }}
              />
              {query && (
                <Button size="icon" variant="ghost" aria-label="Clear the search" className="absolute right-0.5 top-0.5 size-7" onClick={() => setQuery("")}>
                  <X />
                </Button>
              )}
            </div>
            <Select aria-label="Chapter" className="lg:hidden" value={chapter ?? ""} onChange={(event) => router.push(event.target.value ? `/handbook/${event.target.value}` : "/handbook")}>
              <option value="">Start page</option>
              {GROUPS.map((group) => (
                <optgroup key={group.title} label={group.title}>
                  {group.chapters.map((item) => (
                    <option key={item.slug} value={item.slug}>
                      {item.title}
                    </option>
                  ))}
                </optgroup>
              ))}
            </Select>
          </div>
          {searching ? (
            <div className="scroll-thin max-h-80 min-h-0 overflow-y-auto border-t border-border lg:max-h-none">
              <Results query={asked} hits={hits} onOpen={opened} />
            </div>
          ) : (
            <div className="scroll-thin hidden min-h-0 overflow-y-auto lg:block">
              <Contents current={chapter} />
            </div>
          )}
        </Card>
      </aside>
      <div className="min-w-0">{children}</div>
    </div>
  );
}
