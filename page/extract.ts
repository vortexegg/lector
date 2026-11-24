// Finds the article's body. Readability reads a copy of the page and keeps the article's text,
// and each piece of that text is found again in what the live page shows, so it is read and
// highlighted where it is. The live page is only read: Readability changes the document it is
// given, so it gets a copy.

import { Readability } from "@mozilla/readability";
import { align } from "./align";
import { buildStream, collapse, type Shown, visibility, visibleText } from "./stream";

/** A block's text as the page shows it, whitespace collapsed, and the text node and offset
 * behind each of its characters. */
export interface Block {
  text: string;
  nodes: Text[];
  offsets: number[];
}

/** A piece of the body: its span [start, end) in the page's text stream, and its text. */
interface Piece {
  start: number;
  end: number;
  text: string;
}

/** A run of text in one block of an article, and the element holding it. */
interface Run {
  text: string;
  element: Element;
}

// Elements that start a block of their own, so the text either side of one is two pieces.
const BLOCK = new Set(
  (
    "address article aside blockquote caption dd details dialog div dl dt fieldset figcaption " +
    "figure footer form h1 h2 h3 h4 h5 h6 header hgroup hr li main nav ol p pre section " +
    "summary table tbody td tfoot th thead tr ul"
  ).split(" "),
);
const SILENT = new Set(["script", "style", "noscript", "template"]);

/** Each run of text in one block, so a block's own text around nested blocks (a list item's
 * text above its sub-list) is a piece of its own, and a `<br>` ends one. */
function runs(content: Element): Run[] {
  const out: Run[] = [];
  let buffer = "";
  let owner = content;
  const flush = () => {
    const text = collapse(buffer);
    if (/[\p{L}\p{N}]/u.test(text)) out.push({ text, element: owner });
    buffer = "";
  };
  const walk = (element: Element, block: Element) => {
    for (const child of element.childNodes) {
      if (child.nodeType === Node.TEXT_NODE) {
        if (buffer === "") owner = block;
        buffer += (child as Text).data;
      } else if (child.nodeType === Node.ELEMENT_NODE) {
        const tag = (child as Element).localName;
        if (SILENT.has(tag)) continue;
        if (tag === "br") flush();
        else if (BLOCK.has(tag)) {
          flush();
          walk(child as Element, child as Element);
          flush();
        } else walk(child as Element, block);
      }
    }
  };
  walk(content, content);
  flush();
  return out;
}

/** The span [start, end) in the visible text of what shows of a stream span, without its outer
 * spaces; empty when none of it shows. */
function shownSpan(shown: Shown, start: number, end: number): [number, number] {
  // The first visible character at or after the span's start.
  let from = 0;
  let high = shown.map.length;
  while (from < high) {
    const middle = (from + high) >> 1;
    if (shown.map[middle] < start) from = middle + 1;
    else high = middle;
  }
  let to = from;
  while (to < shown.map.length && shown.map[to] < end) to++;
  while (from < to && shown.text[from] === " ") from++;
  while (to > from && shown.text[to - 1] === " ") to--;
  return [from, to];
}

/** Readability's article, read from a copy of the page, or null when it finds none. */
function readArticle() {
  return new Readability<Element>(document.cloneNode(true) as Document, {
    serializer: (node) => node as Element,
  }).parse();
}

/** The article's body as blocks, in page order. */
export function extract(): Block[] {
  if (document.body === null) return [];
  const article = readArticle();
  if (article?.content == null) return [];
  const stream = buildStream(document.body);
  const shown = visibleText(stream, visibility());
  const found = runs(article.content);
  const pieces: (Piece | null)[] = align(
    found.map((run) => run.text),
    shown.text,
  ).map((at, i) => {
    if (at < 0) return null;
    const { text } = found[i];
    return { start: shown.map[at], end: shown.map[at + text.length - 1] + 1, text };
  });
  const body = pieces.filter((piece) => piece !== null);
  const blocks: Block[] = [];
  for (const piece of body) {
    const [from, to] = shownSpan(shown, piece.start, piece.end);
    if (from === to) continue;
    const at = shown.map.slice(from, to);
    blocks.push({
      text: shown.text.slice(from, to),
      nodes: at.map((index) => stream.nodes[index]),
      offsets: at.map((index) => stream.offsets[index]),
    });
  }
  return blocks;
}
