"use client";

import { ArrowLeft, ArrowRight } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import * as React from "react";

import { Empty, PageHeader } from "@/components/common";
import { Markdown } from "@/components/markdown";
import { Button, Card, CardBody } from "@/components/ui/primitives";
import { chapterOf, headingsOf, neighbours } from "@/lib/handbook";

/** The list of headings, for screens that have no room for the column at the left. */
function OnThisPage({ source }: { source: string }) {
  const headings = React.useMemo(() => headingsOf(source).filter((heading) => heading.level <= 3), [source]);
  if (headings.length < 3) return null;
  return (
    <details className="mb-3 rounded-md border border-border px-3 py-2 text-[13px] lg:hidden">
      <summary className="cursor-pointer font-medium">In this chapter</summary>
      <ul className="mt-1.5 flex flex-col gap-0.5">
        {headings.map((heading) => (
          <li key={heading.id} className={heading.level === 3 ? "pl-4" : undefined}>
            <a href={`#${heading.id}`} className="text-muted hover:text-foreground hover:underline">
              {heading.title}
            </a>
          </li>
        ))}
      </ul>
    </details>
  );
}

export default function ChapterPage() {
  const { chapter: slug } = useParams<{ chapter: string }>();
  const chapter = chapterOf(slug);
  const top = React.useRef<HTMLDivElement>(null);
  React.useEffect(() => {
    // The text appears after the page has loaded, and scrolls inside the application's frame: go to the place in the
    // address, or to the beginning of the chapter.
    const place = document.getElementById(decodeURIComponent(window.location.hash.slice(1)));
    if (place) place.scrollIntoView();
    else top.current?.closest("main")?.scrollTo({ top: 0 });
  }, [slug]);

  if (!chapter)
    return (
      <Card>
        <Empty title="The handbook has no such chapter" description="It may have been renamed. Choose one from the list, or search for a word." action={<Button asChild size="sm"><Link href="/handbook">Open the handbook</Link></Button>} />
      </Card>
    );
  const { before, after } = neighbours(slug);
  return (
    <article ref={top} aria-labelledby="chapter-title">
      <PageHeader title={<span id="chapter-title">{chapter.title}</span>} breadcrumb={[{ label: "Handbook", href: "/handbook" }, { label: chapter.title }]} description={chapter.summary} />
      <OnThisPage key={slug} source={chapter.source} />
      <Card>
        <CardBody className="px-5 py-4">
          <Markdown source={chapter.source} anchors className="max-w-4xl text-[13.5px] leading-relaxed" />
        </CardBody>
      </Card>
      <nav aria-label="Neighbouring chapters" className="mt-3 flex flex-wrap justify-between gap-2">
        {before ? (
          <Button asChild size="sm">
            <Link href={`/handbook/${before.slug}`}>
              <ArrowLeft /> {before.title}
            </Link>
          </Button>
        ) : (
          <span />
        )}
        {after && (
          <Button asChild size="sm">
            <Link href={`/handbook/${after.slug}`}>
              {after.title} <ArrowRight />
            </Link>
          </Button>
        )}
      </nav>
    </article>
  );
}
