import { describe, expect, it } from "vitest";

import { CHAPTERS, chapterOf, GROUPS, headingsOf, neighbours, passages, search, START } from "./handbook";
import { HELP_TARGETS, helpFor } from "./help";
import { type Block, type Inline, parseMarkdown } from "./markdown";

function links(blocks: Block[]): string[] {
  const inline = (parts: Inline[]): string[] => parts.flatMap((part) => (part.type === "link" ? [part.href, ...inline(part.children)] : "children" in part ? inline(part.children) : []));
  return blocks.flatMap((block) => {
    switch (block.type) {
      case "heading":
      case "paragraph":
        return inline(block.children);
      case "quote":
        return links(block.blocks);
      case "list":
        return block.items.flatMap(links);
      case "table":
        return [block.header, ...block.rows].flatMap((row) => row.flatMap(inline));
      default:
        return [];
    }
  });
}

function exists(address: string): boolean {
  const [slug, id] = address.split("#");
  const chapter = chapterOf(slug);
  return !!chapter && (!id || headingsOf(chapter.source).some((heading) => heading.id === id));
}

describe("the handbook", () => {
  it("has a title, a summary and text for every chapter", () => {
    expect(CHAPTERS.length).toBeGreaterThan(15);
    expect(new Set(CHAPTERS.map((chapter) => chapter.slug)).size).toBe(CHAPTERS.length);
    for (const chapter of CHAPTERS) {
      expect(chapter.title, chapter.slug).not.toBe("");
      expect(chapter.summary, chapter.slug).not.toBe("");
      expect(headingsOf(chapter.source).length, chapter.slug).toBeGreaterThan(0);
    }
    expect(GROUPS.every((group) => group.chapters.length > 0)).toBe(true);
  });

  it("has no link that leads nowhere", () => {
    for (const chapter of [{ slug: "start", source: START.source }, ...CHAPTERS]) {
      const ids = headingsOf(chapter.source).map((heading) => heading.id);
      for (const href of links(parseMarkdown(chapter.source))) {
        if (href.startsWith("#")) expect(ids, `${chapter.slug}: ${href}`).toContain(href.slice(1));
        else if (href.startsWith("/handbook/")) expect(exists(href.slice("/handbook/".length)), `${chapter.slug}: ${href}`).toBe(true);
        else expect(href, chapter.slug).toMatch(/^(https:\/\/|\/gyms(\/[a-z]+)?$|\/handbook$)/);
      }
    }
  });

  it("knows the chapters around a chapter", () => {
    expect(neighbours(CHAPTERS[0].slug).before).toBeUndefined();
    expect(neighbours(CHAPTERS[0].slug).after).toBe(CHAPTERS[1]);
    expect(neighbours(CHAPTERS[CHAPTERS.length - 1].slug).after).toBeUndefined();
  });
});

describe("help for a page", () => {
  it("leads to a place that exists", () => {
    for (const target of HELP_TARGETS) expect(exists(target), target).toBe(true);
  });

  it("tells the pages apart", () => {
    expect(helpFor("/")).toBe("/handbook/batches-and-analytics#the-dashboard");
    expect(helpFor("/tasks")).toBe("/handbook/tasks#the-task-list");
    expect(helpFor("/tasks/helpdesk.easy_raise_priority")).toBe("/handbook/tasks#a-tasks-page");
    expect(helpFor("/tasks/new")).toBe("/handbook/tasks#creating-a-task");
    expect(helpFor("/tasks/01J9/edit")).toBe("/handbook/tasks#creating-a-task");
    expect(helpFor("/chat/01J9")).toBe("/handbook/chat#talking");
    expect(helpFor("/sft")).toBe("/handbook/training-data#projects");
    expect(helpFor("/sft/authoring/01J9")).toBe("/handbook/training-data#the-workspace");
    expect(helpFor("/sft/authoring/new")).toBe("/handbook/training-data#starting-a-trajectory");
    expect(helpFor("/sft/review")).toBe("/handbook/training-data#the-review-queue");
    expect(helpFor("/somewhere/else")).toBe("/handbook");
  });
});

describe("searching the handbook", () => {
  it("puts the passage about the words first", () => {
    expect(search("collateral damage")[0].title.toLowerCase()).toContain("collateral");
    expect(search("golden solution").slice(0, 2).map((hit) => hit.title)).toContain("Golden solution");
    expect(search("resetting a database")[0].href).toBe("/handbook/databases#resetting-a-database");
    expect(search("chat")[0].chapter.slug).toBe("chat");
  });

  it("needs every word, in any order and any case", () => {
    const hits = search("WINDOW context");
    expect(hits.length).toBeGreaterThan(2);
    expect(search("context zzzzz")).toEqual([]);
    expect(search("")).toEqual([]);
    expect(search("a")).toEqual([]);
  });

  it("marks the words and leads to the place", () => {
    const hit = search("pass@k")[0];
    expect(hit.snippet.some((part) => part.hit && part.text.toLowerCase() === "pass@k")).toBe(true);
    for (const item of search("verifier")) expect(item.href).toMatch(/^\/handbook\/[a-z-]+(#[\w-]+)?$/);
  });

  it("finds terms and questions on their own", () => {
    const glossary = passages(chapterOf("glossary")!);
    expect(glossary.find((passage) => passage.title === "Snapshot")).toMatchObject({ id: "p-snapshot", under: "S" });
    expect(search("can the model damage anything")[0].title).toBe("Can the model damage anything?");
  });
});
