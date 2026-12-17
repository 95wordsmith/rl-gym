"use client";

import { Link2 } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { type Block, type Inline, parseMarkdown, plainText } from "@/lib/markdown";
import { cn } from "@/lib/utils";

function InlineView({ parts }: { parts: Inline[] }) {
  return (
    <>
      {parts.map((part, index) => {
        switch (part.type) {
          case "text":
            return <React.Fragment key={index}>{part.text}</React.Fragment>;
          case "code":
            return <code key={index}>{part.text}</code>;
          case "strong":
            return (
              <strong key={index}>
                <InlineView parts={part.children} />
              </strong>
            );
          case "em":
            return (
              <em key={index}>
                <InlineView parts={part.children} />
              </em>
            );
          case "link":
            return part.href.startsWith("/") ? (
              <Link key={index} href={part.href}>
                <InlineView parts={part.children} />
              </Link>
            ) : (
              <a key={index} href={part.href} {...(part.href.startsWith("#") ? {} : { target: "_blank", rel: "noreferrer noopener" })}>
                <InlineView parts={part.children} />
              </a>
            );
        }
      })}
    </>
  );
}

/** A list item with a single line needs no paragraph around it. */
function ItemView({ blocks, anchors }: { blocks: Block[]; anchors?: boolean }) {
  const [first, ...rest] = blocks;
  if (first?.type !== "paragraph") return <BlocksView blocks={blocks} anchors={anchors} />;
  return (
    <>
      <InlineView parts={first.children} />
      <BlocksView blocks={rest} anchors={anchors} />
    </>
  );
}

function Heading({ block, anchors }: { block: Extract<Block, { type: "heading" }>; anchors?: boolean }) {
  const Tag = `h${Math.min(block.level, 4)}` as "h1" | "h2" | "h3" | "h4";
  if (!anchors)
    return (
      <Tag>
        <InlineView parts={block.children} />
      </Tag>
    );
  return (
    <Tag id={block.id} className="group scroll-mt-4">
      <InlineView parts={block.children} />
      <a href={`#${block.id}`} aria-label={`Link to: ${plainText(block.children)}`} className="ml-1.5 inline-block align-middle opacity-0 focus-visible:opacity-100 group-hover:opacity-100">
        <Link2 className="size-3.5" />
      </a>
    </Tag>
  );
}

function BlocksView({ blocks, anchors }: { blocks: Block[]; anchors?: boolean }) {
  return (
    <>
      {blocks.map((block, index) => {
        switch (block.type) {
          case "heading":
            return <Heading key={index} block={block} anchors={anchors} />;
          case "paragraph":
            return (
              <p key={index} {...(anchors && block.id && { id: block.id, className: "scroll-mt-4" })}>
                <InlineView parts={block.children} />
              </p>
            );
          case "code":
            return (
              <pre key={index}>
                <code>{block.text}</code>
              </pre>
            );
          case "quote":
            return (
              <blockquote key={index}>
                <BlocksView blocks={block.blocks} anchors={anchors} />
              </blockquote>
            );
          case "rule":
            return <hr key={index} />;
          case "list": {
            const items = block.items.map((item, position) => (
              <li key={position}>
                <ItemView blocks={item} anchors={anchors} />
              </li>
            ));
            return block.ordered ? (
              <ol key={index} start={block.start}>
                {items}
              </ol>
            ) : (
              <ul key={index}>{items}</ul>
            );
          }
          case "table":
            return (
              <div key={index} className="scroll-thin prose-table">
                <table>
                  {block.header.some((cell) => cell.length > 0) && (
                    <thead>
                      <tr>
                        {block.header.map((cell, column) => (
                          <th key={column}>
                            <InlineView parts={cell} />
                          </th>
                        ))}
                      </tr>
                    </thead>
                  )}
                  <tbody>
                    {block.rows.map((row, position) => (
                      <tr key={position}>
                        {row.map((cell, column) => (
                          <td key={column}>
                            <InlineView parts={cell} />
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
        }
      })}
    </>
  );
}

/**
 * Markdown as formatted text. HTML in the source is shown, not interpreted.
 *
 * `breaks`: a single line break stays one, as people expect in a chat. `anchors`: headings can be linked to.
 */
export function Markdown({ source, breaks, anchors, className }: { source: string; breaks?: boolean; anchors?: boolean; className?: string }) {
  const blocks = React.useMemo(() => parseMarkdown(source), [source]);
  return (
    <div className={cn("prose-doc max-w-none text-[13px]", breaks && "[&_li]:whitespace-pre-line [&_p]:whitespace-pre-line", className)}>
      <BlocksView blocks={blocks} anchors={anchors} />
    </div>
  );
}
