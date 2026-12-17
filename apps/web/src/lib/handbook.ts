import content from "@/content/handbook.json";

import { type Block, blockText, parseMarkdown, plainText } from "./markdown";

/** The chapters of `docs/handbook`, prepared for the application by `scripts/gen_web_handbook.py`. */
export interface Chapter {
  slug: string;
  title: string;
  summary: string;
  source: string;
}

export const START: { title: string; source: string } = content.start;
export const GROUPS: Array<{ title: string; chapters: Chapter[] }> = content.groups;
export const CHAPTERS: Chapter[] = GROUPS.flatMap((group) => group.chapters);

export function chapterOf(slug: string | undefined): Chapter | undefined {
  return CHAPTERS.find((chapter) => chapter.slug === slug);
}

export function neighbours(slug: string): { before?: Chapter; after?: Chapter } {
  const at = CHAPTERS.findIndex((chapter) => chapter.slug === slug);
  return { before: CHAPTERS[at - 1], after: CHAPTERS[at + 1] };
}

export interface Heading {
  id: string;
  level: number;
  title: string;
}

export function headingsOf(source: string): Heading[] {
  return parseMarkdown(source).flatMap((block) => (block.type === "heading" ? [{ id: block.id, level: block.level, title: plainText(block.children) }] : []));
}

// ------------------------------------------------------------------------------------------------- searching
interface Passage {
  chapter: Chapter;
  /** Where to jump to; empty for the beginning of the chapter. */
  id: string;
  title: string;
  /** The heading a term or a question stands under. */
  under: string;
  text: string;
}

/** A chapter in pieces that can be found on their own: the text under each heading, each term, each question. */
export function passages(chapter: Chapter): Passage[] {
  const out: Passage[] = [{ chapter, id: "", title: chapter.title, under: "", text: "" }];
  let heading = "";
  const add = (block: Block) => {
    const last = out[out.length - 1];
    last.text = [last.text, blockText([block])].filter(Boolean).join("\n");
  };
  for (const block of parseMarkdown(chapter.source)) {
    if (block.type === "heading") {
      heading = plainText(block.children);
      out.push({ chapter, id: block.id, title: heading, under: "", text: "" });
    } else if (block.type === "paragraph" && block.id) {
      // The heading stays in the list: it is found by its own words and shows the first text under it.
      if (!out[out.length - 1].text) add(block);
      out.push({ chapter, id: block.id, title: plainText(block.children.slice(0, 1)).replace(/\.$/, ""), under: heading, text: plainText(block.children.slice(1)).trim() });
    } else add(block);
  }
  return out;
}

let index: Array<Passage & { lowTitle: string; lowText: string }> | null = null;

function allPassages() {
  index ??= CHAPTERS.flatMap(passages).map((passage) => ({ ...passage, lowTitle: passage.title.toLowerCase(), lowText: passage.text.toLowerCase() }));
  return index;
}

export interface Hit {
  chapter: Chapter;
  href: string;
  title: string;
  under: string;
  /** The place where the words occur; the words themselves are marked. */
  snippet: Array<{ text: string; hit: boolean }>;
}

const words = (query: string) => [...new Set(query.toLowerCase().split(/[\s,;]+/).filter((word) => word.length > 1))];

/** Passages that contain every word, the most fitting first. */
export function search(query: string, limit = 25): Hit[] {
  const wanted = words(query);
  if (wanted.length === 0) return [];
  const phrase = query.trim().toLowerCase();
  const found: Array<{ score: number; passage: Passage }> = [];
  for (const passage of allPassages()) {
    const { lowTitle, lowText } = passage;
    const chapterTitle = passage.chapter.title.toLowerCase();
    if (!wanted.every((word) => lowTitle.includes(word) || lowText.includes(word) || chapterTitle.includes(word))) continue;
    const inTitle = wanted.filter((word) => lowTitle.includes(word)).length;
    // A chapter whose title alone contains the words is one hit, not one for each of its passages.
    if (passage.id && !inTitle && !wanted.some((word) => lowText.includes(word))) continue;
    let score = (60 * inTitle) / wanted.length;
    if (lowTitle === phrase) score += 60;
    else if (lowTitle.includes(phrase)) score += 25;
    if (lowText.includes(phrase)) score += 15;
    for (const word of wanted) score += Math.min(6, lowText.split(word).length - 1);
    if (!passage.id) score += 5;
    found.push({ score, passage });
  }
  return found
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map(({ passage }) => ({
      chapter: passage.chapter,
      href: `/handbook/${passage.chapter.slug}${passage.id && `#${passage.id}`}`,
      title: passage.title,
      under: passage.under.length > 1 ? passage.under : "",
      snippet: excerpt(passage.text || passage.chapter.summary, wanted),
    }));
}

/** About 150 characters around the first word that occurs, cut at spaces. */
function excerpt(text: string, wanted: string[], length = 150): Hit["snippet"] {
  const plain = text.replace(/\s+/g, " ");
  const places = wanted.map((word) => plain.toLowerCase().indexOf(word)).filter((at) => at >= 0);
  let from = Math.max(0, (places.length ? Math.min(...places) : 0) - 40);
  if (from > 0) from = plain.indexOf(" ", from) + 1;
  let to = Math.min(plain.length, from + length);
  if (to < plain.length) to = Math.max(from + 1, plain.lastIndexOf(" ", to));
  const cut = `${from > 0 ? "… " : ""}${plain.slice(from, to)}${to < plain.length ? " …" : ""}`;
  const pattern = new RegExp(`(${wanted.map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
  return cut
    .split(pattern)
    .map((part, position) => ({ text: part, hit: position % 2 === 1 }))
    .filter((part) => part.text);
}
