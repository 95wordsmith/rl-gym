import { describe, expect, it } from "vitest";

import { type Block, blockText, parseMarkdown, plainText, readInline, slug } from "./markdown";

const types = (blocks: Block[]) => blocks.map((block) => block.type);
const only = <T extends Block["type"]>(source: string, type: T) => {
  const blocks = parseMarkdown(source);
  expect(types(blocks)).toEqual([type]);
  return blocks[0] as Extract<Block, { type: T }>;
};

describe("markdown", () => {
  it("reads headings and gives them the addresses GitHub gives them", () => {
    const blocks = parseMarkdown("# Tasks\n\n## Tool calling: auto, native or ReAct\n### `pass@k` & friends\n## Tasks");
    expect(blocks.map((block) => (block.type === "heading" ? [block.level, block.id] : null))).toEqual([
      [1, "tasks"],
      [2, "tool-calling-auto-native-or-react"],
      [3, "passk--friends"],
      [2, "tasks-1"],
    ]);
    expect(slug("What you need")).toBe("what-you-need");
  });

  it("keeps wrapped lines together", () => {
    expect(only("One sentence\nin two lines.", "paragraph").children).toEqual([{ type: "text", text: "One sentence\nin two lines." }]);
    // A year at the start of a line is not a list.
    expect(types(parseMarkdown("It was built in\n2026. Then it grew."))).toEqual(["paragraph"]);
    expect(types(parseMarkdown("Do this:\n1. one\n2. two\n\nDone."))).toEqual(["paragraph", "list", "paragraph"]);
  });

  it("reads lists inside lists", () => {
    const list = only("1. Press **Run**:\n   - **Trajectory** shows each step as it\n     happens.\n   - Evaluation\n\n2. Read it.\nThis belongs to it.\n\n   So does this.", "list");
    expect(list.ordered).toBe(true);
    expect(list.items).toHaveLength(2);
    expect(types(list.items[0])).toEqual(["paragraph", "list"]);
    expect((list.items[0][1] as any).items.map(blockText)).toEqual(["Trajectory shows each step as it\nhappens.", "Evaluation"]);
    expect(list.items[1].map((block) => blockText([block]))).toEqual(["Read it.\nThis belongs to it.", "So does this."]);
  });

  it("starts a numbered list where the text says so and separates kinds of lists", () => {
    const blocks = parseMarkdown("3. three\n4. four\n- dot");
    expect(types(blocks)).toEqual(["list", "list"]);
    expect(blocks[0]).toMatchObject({ ordered: true, start: 3 });
  });

  it("reads code without touching it", () => {
    const code = only("```sql\nSELECT *  -- **not bold**\n\n| a |\n<!-- stays -->\n```", "code");
    expect(code).toMatchObject({ language: "sql", text: "SELECT *  -- **not bold**\n\n| a |\n<!-- stays -->" });
    // An unfinished block, as while a model is still writing.
    expect(only("```\nhalf", "code").text).toBe("half");
    const inList = only("- First:\n\n  ```\n  a\n    b\n  ```\n- Second", "list");
    expect(inList.items[0][1]).toMatchObject({ type: "code", text: "a\n  b" });
  });

  it("reads tables, also with a bar inside a cell", () => {
    const table = only("| Name | Meaning |\n|---|:--:|\n| `a\\|b` | **either** |\n| c | |", "table");
    expect(table.header.map(plainText)).toEqual(["Name", "Meaning"]);
    expect(table.rows.map((row) => row.map(plainText))).toEqual([["a|b", "either"], ["c", ""]]);
    expect(types(parseMarkdown("a | b\nno table"))).toEqual(["paragraph"]);
  });

  it("reads quotes, rules and skips comments", () => {
    const blocks = parseMarkdown("<!-- Generated.\nDo not edit. -->\n> **Note.** Two\n> lines\n\n---\nText");
    expect(types(blocks)).toEqual(["quote", "rule", "paragraph"]);
    expect(blockText(blocks)).toBe("Note. Two\nlines\nText");
  });

  it("reads formatting inside a line", () => {
    expect(readInline("a **b `c`** *d* _e_ \\*f\\*")).toEqual([
      { type: "text", text: "a " },
      { type: "strong", children: [{ type: "text", text: "b " }, { type: "code", text: "c" }] },
      { type: "text", text: " " },
      { type: "em", children: [{ type: "text", text: "d" }] },
      { type: "text", text: " " },
      { type: "em", children: [{ type: "text", text: "e" }] },
      { type: "text", text: " *f*" },
    ]);
    // Names and sums are not formatting.
    for (const text of ["set_ticket_priority and get_ticket", "2 * 3 * 4", "a ** b", "snake_case_", "`open"]) expect(readInline(text)).toEqual([{ type: "text", text }]);
  });

  it("links only to addresses that are safe", () => {
    expect(readInline("[the *docs*](https://example.com/a_(b)) [here](#x) [there](/tasks?tab=runs)").filter((part) => part.type === "link").map((part) => (part as any).href)).toEqual(["https://example.com/a_(b)", "#x", "/tasks?tab=runs"]);
    for (const href of ["javascript:alert(1)", "JAVASCRIPT:alert(1)", "data:text/html,x", "//evil.example", "07-chat.md"]) expect(readInline(`[click](${href})`)).toEqual([{ type: "text", text: "click" }]);
    expect(readInline('<img src=x onerror="alert(1)">')).toEqual([{ type: "text", text: '<img src=x onerror="alert(1)">' }]);
  });
});
