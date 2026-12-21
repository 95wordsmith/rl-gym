/**
 * A small Markdown reader for READMEs, the handbook and what models write. It returns data, never HTML: whatever a
 * text contains, the page only ever shows it as text. HTML in the source is not interpreted.
 */

export type Inline = { type: "text" | "code"; text: string } | { type: "strong" | "em"; children: Inline[] } | { type: "link"; href: string; children: Inline[] };

export type Block =
  | { type: "heading"; level: number; id: string; children: Inline[] }
  /** `id`: set when the paragraph begins with bold words, as a term or a question does. */
  | { type: "paragraph"; id?: string; children: Inline[] }
  | { type: "code"; language: string; text: string }
  | { type: "quote"; blocks: Block[] }
  | { type: "list"; ordered: boolean; start: number; items: Block[][] }
  | { type: "table"; header: Inline[][]; rows: Inline[][][] }
  | { type: "rule" };

const MARKER = /^(\s*)([-*+]|\d{1,9}[.)])(\s+)(\S.*)$/;
const FENCE = /^\s{0,3}(`{3,}|~{3,})\s*([\w+-]*)/;
const HEADING = /^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$/;
const RULE = /^\s{0,3}([-*_])(\s*\1){2,}\s*$/;
const QUOTE = /^\s{0,3}>\s?/;
const TABLE_LINE = /^\s*\|?(\s*:?-{2,}:?\s*\|)+(\s*:?-{2,}:?\s*)?\|?\s*$/;

const indent = (line: string) => line.length - line.trimStart().length;

export function parseMarkdown(source: string): Block[] {
  return readBlocks(source.replace(/\r\n?/g, "\n").split("\n"), new Map());
}

function startsTable(lines: string[], at: number): boolean {
  return lines[at].includes("|") && TABLE_LINE.test(lines[at + 1] ?? "");
}

/** Does this line end a paragraph although there is no empty line before it? */
function interrupts(lines: string[], at: number): boolean {
  const line = lines[at];
  const marker = MARKER.exec(line);
  // A wrapped line may happen to begin with "2026. ", so only "1." begins a list here.
  return FENCE.test(line) || HEADING.test(line) || QUOTE.test(line) || RULE.test(line) || (!!marker && (!/\d/.test(marker[2]) || /^1[.)]/.test(marker[2]))) || startsTable(lines, at);
}

function readBlocks(lines: string[], ids: Map<string, number>): Block[] {
  const out: Block[] = [];
  let at = 0;
  while (at < lines.length) {
    const line = lines[at];
    if (!line.trim()) {
      at += 1;
      continue;
    }
    if (line.trimStart().startsWith("<!--")) {
      while (at < lines.length && !lines[at].includes("-->")) at += 1;
      at += 1;
      continue;
    }
    const fence = FENCE.exec(line);
    if (fence) {
      const code: string[] = [];
      at += 1;
      while (at < lines.length && !lines[at].trim().startsWith(fence[1])) code.push(lines[at++]);
      at += 1;
      out.push({ type: "code", language: fence[2], text: code.join("\n") });
      continue;
    }
    const heading = HEADING.exec(line);
    if (heading) {
      const children = readInline(heading[2]);
      out.push({ type: "heading", level: heading[1].length, id: uniqueId(slug(plainText(children)), ids), children });
      at += 1;
      continue;
    }
    if (RULE.test(line)) {
      out.push({ type: "rule" });
      at += 1;
      continue;
    }
    if (startsTable(lines, at)) {
      const header = cells(line);
      at += 2;
      const rows: Inline[][][] = [];
      while (at < lines.length && lines[at].includes("|")) rows.push(cells(lines[at++]).map(readInline));
      out.push({ type: "table", header: header.map(readInline), rows });
      continue;
    }
    if (QUOTE.test(line)) {
      const quoted: string[] = [];
      while (at < lines.length && QUOTE.test(lines[at])) quoted.push(lines[at++].replace(QUOTE, ""));
      out.push({ type: "quote", blocks: readBlocks(quoted, ids) });
      continue;
    }
    if (MARKER.test(line)) {
      const [list, next] = readList(lines, at, ids);
      out.push(list);
      at = next;
      continue;
    }
    const paragraph = [line.trim()];
    at += 1;
    while (at < lines.length && lines[at].trim() && !interrupts(lines, at)) paragraph.push(lines[at++].trim());
    const children = readInline(paragraph.join("\n"));
    const lead = children[0]?.type === "strong" ? slug(plainText(children[0].children)) : "";
    // The prefix keeps these addresses apart from those of the headings.
    out.push({ type: "paragraph", ...(lead && { id: uniqueId(`p-${lead}`, ids) }), children });
  }
  return out;
}

function readList(lines: string[], from: number, ids: Map<string, number>): [Block, number] {
  const first = MARKER.exec(lines[from])!;
  const depth = first[1].length;
  const ordered = /\d/.test(first[2]);
  const belongs = (line: string | undefined) => {
    const marker = MARKER.exec(line ?? "");
    return !!marker && Math.abs(marker[1].length - depth) < 2 && /\d/.test(marker[2]) === ordered;
  };
  const nextText = (at: number) => {
    while (at < lines.length && !lines[at].trim()) at += 1;
    return at;
  };
  const items: string[][] = [];
  let at = from;
  while (belongs(lines[at])) {
    const [, before, sign, space, text] = MARKER.exec(lines[at])!;
    const offset = before.length + sign.length + Math.min(space.length, 4);
    const item = [text];
    at += 1;
    while (at < lines.length) {
      const line = lines[at];
      if (!line.trim()) {
        // An empty line belongs to the item only when indented text follows.
        const next = nextText(at);
        if (next >= lines.length || indent(lines[next]) < depth + 2) break;
        item.push("");
        at += 1;
      } else if (indent(line) >= depth + 2) {
        item.push(line.slice(Math.min(indent(line), offset)));
        at += 1;
      } else if (MARKER.test(line) || interrupts(lines, at)) {
        break;
      } else {
        item.push(line.trim()); // a wrapped line that was not indented
        at += 1;
      }
    }
    items.push(item);
    const next = nextText(at);
    if (belongs(lines[next])) at = next;
  }
  return [{ type: "list", ordered, start: ordered ? parseInt(first[2], 10) : 1, items: items.map((item) => readBlocks(item, ids)) }, at];
}

function cells(row: string): string[] {
  return row
    .trim()
    .replace(/^\||(?<!\\)\|$/g, "")
    .split(/(?<!\\)\|/)
    .map((cell) => cell.trim().replace(/\\\|/g, "|"));
}

const INLINE = new RegExp(
  [
    /\\([\\`*_{}[\]()#+\-.!|>~])/, // 1: an escaped sign
    /(`+)([\s\S]*?[^`])\2(?!`)/, // 2, 3: code
    /\*\*(?=\S)([\s\S]*?\S)\*\*/, // 4: bold
    /\[((?:`[^`]*`|\\.|[^[\]\\])+)\]\(([^()\s]*(?:\([^()\s]*\)[^()\s]*)*)(?:\s+"[^"]*")?\)/, // 5, 6: link
    /(?<![\w*])\*(?=[^\s*])([^*]*[^\s*]|[^\s*])\*(?![\w*])/, // 7: italic
    /(?<![\w])_(?=[^\s_])([^_]*[^\s_]|[^\s_])_(?![\w])/, // 8: italic
  ]
    .map((part) => part.source)
    .join("|"),
  "g",
);

/** Addresses a page may link to. Anything else (for example `javascript:`) is shown as plain text. */
const SAFE_HREF = /^(https?:\/\/|\/(?!\/)|#)/i;

export function readInline(text: string): Inline[] {
  const out: Inline[] = [];
  const push = (value: string) => {
    const last = out[out.length - 1];
    if (last?.type === "text") last.text += value;
    else if (value) out.push({ type: "text", text: value });
  };
  let last = 0;
  for (const match of text.matchAll(INLINE)) {
    push(text.slice(last, match.index));
    last = match.index + match[0].length;
    if (match[1] !== undefined) push(match[1]);
    else if (match[3] !== undefined) out.push({ type: "code", text: match[3].replace(/^ (.*\S.*) $/, "$1") });
    else if (match[4] !== undefined) out.push({ type: "strong", children: readInline(match[4]) });
    else if (match[5] !== undefined) {
      const children = readInline(match[5]);
      if (SAFE_HREF.test(match[6])) out.push({ type: "link", href: match[6], children });
      else children.forEach((child) => (child.type === "text" ? push(child.text) : out.push(child)));
    } else out.push({ type: "em", children: readInline(match[7] ?? match[8]) });
  }
  push(text.slice(last));
  return out;
}

export function plainText(children: Inline[]): string {
  return children.map((child) => ("text" in child ? child.text : plainText(child.children))).join("");
}

/** The text of blocks without any formatting, for searching. */
export function blockText(blocks: Block[]): string {
  return blocks
    .map((block) => {
      switch (block.type) {
        case "heading":
        case "paragraph":
          return plainText(block.children);
        case "code":
          return block.text;
        case "quote":
          return blockText(block.blocks);
        case "list":
          return block.items.map(blockText).join("\n");
        case "table":
          return [block.header, ...block.rows].map((row) => row.map(plainText).join(" · ")).join("\n");
        default:
          return "";
      }
    })
    .filter(Boolean)
    .join("\n");
}

/** The address of a heading, formed the way GitHub does, so that links work in both places. */
export function slug(text: string): string {
  return text
    .trim()
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s_-]/gu, "")
    .replace(/\s/g, "-");
}

function uniqueId(id: string, ids: Map<string, number>): string {
  const seen = ids.get(id) ?? 0;
  ids.set(id, seen + 1);
  return seen ? `${id}-${seen}` : id;
}
