// Finds what is read on the page. Readability reads a copy of the page and keeps the article's
// text, and each piece of that text is found again in what the live page shows, so it is read
// and highlighted where it is. Named rules skip what isn't read, and the header finder adds the
// headline, standfirst, byline and date around the body. The live page is only read:
// Readability changes the document it is given, so it gets a copy.

import { Readability } from "@mozilla/readability";
import { align } from "./align";
import { findHeader, findLines, type Line, readOrder } from "./header";
import {
  type Item,
  isProse,
  names,
  type Piece,
  PROSE_WORDS,
  RELATED,
  similar,
  words,
} from "./pieces";
import { skip } from "./skip";
import {
  buildStream,
  collapse,
  type Shown,
  type Stream,
  spanOf,
  visibility,
  visibleText,
} from "./stream";

/** A block's text as the page shows it, whitespace collapsed, and the text node and offset
 * behind each of its characters. A block with no nodes isn't on the page, and is read without
 * a highlight. Blocks with the same paragraph, the cells of one table row, are skipped over
 * together. */
export interface Block {
  text: string;
  nodes: Text[];
  offsets: number[];
  paragraph: number;
}

/** A run of text in one block of an article, and the element holding it. */
interface Run {
  text: string;
  element: Element;
}

type Visible = (element: Element | null) => boolean;

// Elements that start a block of their own, so the text either side of one is two pieces.
const BLOCK = new Set(
  (
    "address article aside blockquote caption dd details dialog div dl dt fieldset figcaption " +
    "figure footer form h1 h2 h3 h4 h5 h6 header hgroup hr li main nav ol p pre section " +
    "summary table tbody td tfoot th thead tr ul"
  ).split(" "),
);
const SILENT = new Set(["script", "style", "noscript", "template"]);
// Rendered math: MathJax, KaTeX and MathML.
const MATH = "math, .MathJax, .MathJax_CHTML, mjx-container, .katex";
// Numbers each element of the copy Readability reads with its place among the page's elements.
const ORIGIN = "data-lector-origin";
// A later container like the body's is read when its paragraphs of prose hold this many words.
const CONTINUED_WORDS = 40;
// A dropped heading is read when no more than this many unread words lie between it and the
// body's next piece.
const HEADING_GAP_WORDS = 3;
// Names of what sits beside an article rather than in it.
const COMMENT = /comment|repl(y|ies)|discussion|disqus/i;
const FOOTER = /footer|colophon|site-?info/i;
const BESIDE = "nav, aside, footer, [role=navigation], [role=complementary]";

const tokens = (text: string): string[] => text.match(/[\p{L}\p{N}]+/gu) ?? [];

/** Whether an element sits in comments, related links, a footer or navigation. */
function besideArticle(element: Element): boolean {
  for (let at: Element | null = element; at !== null && at !== document.body; ) {
    const name = names(at);
    if (COMMENT.test(name) || RELATED.test(name) || FOOTER.test(name) || at.matches(BESIDE)) {
      return true;
    }
    at = at.parentElement;
  }
  return false;
}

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

/** Readability's article, read from a copy of the page whose elements are numbered with their
 * place among the page's, or null when it finds none. Readability deletes any element whose class
 * or id says "header", "footer", "menu" and so on, which a utility-class name can say of a wrapper
 * holding the whole article. When skipping that step keeps at least twice the words and 200 more,
 * the article is read again with all of Readability's clean-up steps off, since the same
 * class-name scoring that deleted the wrapper also cuts short lines (an interviewee's name)
 * inside it. */
function readArticle() {
  const first = parseArticle(0);
  const words = (article: ReturnType<typeof parseArticle>) =>
    article?.textContent?.split(/\s+/).filter(Boolean).length ?? 0;
  const [kept, retried] = [words(first), words(parseArticle(STRIP_UNLIKELYS))];
  return retried >= 2 * kept && retried - kept >= 200 ? parseArticle(CLEAN_UP) : first;
}

// Readability's flags, which it keeps privately: strip unlikely candidates, weigh class names,
// clean conditionally.
const STRIP_UNLIKELYS = 0x1;
const CLEAN_UP = 0x7;

/** Readability's article with the given flags switched off. */
function parseArticle(off: number) {
  const copy = document.cloneNode(true) as Document;
  let n = 0;
  for (const element of copy.getElementsByTagName("*")) element.setAttribute(ORIGIN, String(n++));
  const reader = new Readability<Element>(copy, { serializer: (node) => node as Element });
  (reader as unknown as { _flags: number })._flags &= ~off;
  return reader.parse();
}

/** Everything `extract` works out before it makes blocks, kept for the prototype's review: the
 * pieces with the rule that skipped each, what Readability read from the page's metadata, and
 * the Readability blocks that were not found on the page. */
export interface Analysis {
  stream: Stream;
  shown: Shown;
  visible: Visible;
  lines: Line[];
  /** Body and header pieces, each with its role, and the rule that skips it if one does. */
  pieces: Piece[];
  /** Read with nothing on the page to highlight. */
  unplaced: Item[];
  /** What is read, in order. */
  items: Item[];
  misses: string[];
  article: {
    title?: string | null;
    byline?: string | null;
    excerpt?: string | null;
    publishedTime?: string | null;
    siteName?: string | null;
  };
}

/** What is read on the page, as blocks in reading order. */
export function extract(): Block[] {
  const found = analyse();
  return found === null
    ? []
    : blocksOf(found.items, found.lines, found.shown, found.stream);
}

/** The article and everything the finder decided about it, or null when there is none. */
export function analyse(): Analysis | null {
  if (document.body === null) return null;
  const article = readArticle();
  if (article?.content == null) return null;
  const stream = buildStream(document.body);
  const visible = visibility();
  const shown = visibleText(stream, visible);
  const found = runs(article.content).map((run) => withoutHiddenSeparator(run, shown.text));
  const pieces: (Piece | null)[] = align(
    found.map((run) => run.text),
    shown.text,
  ).map((at, i) => {
    if (at < 0) return null;
    const { text, element } = found[i];
    const end = shown.map[at + text.length - 1] + 1;
    return { start: shown.map[at], end, text, role: "body", source: element };
  });
  placeHidden(found, pieces, stream);
  recoverCut(found, pieces, shown, stream, visible);
  const misses = found.filter((_, i) => pieces[i] === null).map((run) => run.text);
  let body = pieces.filter((piece) => piece !== null);
  body = describedInstead(body, shown, stream, article.excerpt) ?? body;
  body = withContinuedBody(body, stream, visible);
  body = withRestoredHeadings(body, shown, stream, visible, article.title);
  const lives = body.map((piece) => stream.nodes[piece.start].parentElement ?? document.body);
  skip(body, lives, commonAncestor(lives));
  const lines = findLines(stream, visible);
  const { header, unplaced } = findHeader(stream, lines, body, article);
  const placed: Item[] = [];
  for (const piece of [...body, ...header]) {
    // A section label is found so it isn't taken for the headline, but it isn't read: it is
    // the site's filing, not the article.
    if (piece.role === "section") piece.rule ??= "section label";
    if (piece.rule === undefined && !piece.hidden) {
      placed.push({ role: piece.role, text: piece.text, at: [piece.start, piece.end] });
    }
  }
  return {
    stream,
    shown,
    visible,
    lines,
    pieces: [...body, ...header].sort((a, b) => a.start - b.start),
    unplaced,
    items: readOrder(placed, unplaced),
    misses,
    article: {
      title: article.title,
      byline: article.byline,
      excerpt: article.excerpt,
      publishedTime: article.publishedTime,
      siteName: article.siteName,
    },
  };
}

/** The element holding all of these, or null when there are none. */
function commonAncestor(elements: Element[]): Element | null {
  let container: Element | null = elements[0] ?? null;
  for (const element of elements) {
    while (container !== null && !container.contains(element)) container = container.parentElement;
  }
  return container;
}

/** Each item as a block of what shows of it on the page, or of its text alone when it isn't on
 * the page. Each item is a paragraph of its own, but the cells of a table row are one; a cell
 * that holds several paragraphs (an essay laid out in a table) keeps them apart. A header
 * item whose text runs over several of the page's lines with nothing between them (a byline's
 * "By" on a line above the name) is a block for each line, in one paragraph, so the words
 * either side of the break aren't read as one. The body is read as Readability's pieces hold
 * it: a drop cap is a line of its own. */
function blocksOf(items: Item[], lines: Line[], shown: Shown, stream: Stream): Block[] {
  const blocks: Block[] = [];
  // The table cell the last block was in, if any.
  let cell: Element | null = null;
  let paragraph = -1;
  for (const item of items) {
    if (item.at === undefined) {
      cell = null;
      blocks.push({ text: item.text, nodes: [], offsets: [], paragraph: ++paragraph });
      continue;
    }
    const [start, end] = item.at;
    const breaks =
      item.role === "body"
        ? []
        : lineStarts(lines, start, end).filter((at) => stream.text[at - 1] !== " ");
    let opened = false;
    for (const [i, from] of [start, ...breaks].entries()) {
      const [first, last] = shownSpan(shown, from, breaks[i] ?? end);
      if (first === last) continue;
      const at = shown.map.slice(first, last);
      if (!opened) {
        const within = stream.nodes[at[0]].parentElement?.closest("td, th") ?? null;
        const nextCell =
          within !== null &&
          cell !== null &&
          within !== cell &&
          within.parentElement === cell.parentElement;
        if (!nextCell) paragraph++;
        cell = within;
        opened = true;
      }
      blocks.push({
        text: shown.text.slice(first, last),
        nodes: at.map((index) => stream.nodes[index]),
        offsets: at.map((index) => stream.offsets[index]),
        paragraph,
      });
    }
  }
  return blocks;
}

/** Where each line that starts inside the stream span (start, end) starts. */
function lineStarts(lines: Line[], start: number, end: number): number[] {
  let low = 0;
  let high = lines.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (lines[middle].start <= start) low = middle + 1;
    else high = middle;
  }
  const out: number[] = [];
  for (let i = low; i < lines.length && lines[i].start < end; i++) out.push(lines[i].start);
  return out;
}

/** Where the nearest placed pieces before and after piece i end and start. */
function between(pieces: (Piece | null)[], i: number, length: number): [number, number] {
  const after = pieces.slice(0, i).findLast((piece) => piece !== null)?.end ?? 0;
  const before = pieces.slice(i + 1).find((piece) => piece !== null)?.start ?? length;
  return [after, before];
}

/** A piece whose text starts with a separator the page hides (", Former Secretary" after a name,
 * where the comma is a hidden span) isn't found in what the page shows, but is found without it.
 * A piece found as it stands is left as it is. */
function withoutHiddenSeparator(run: Run, shown: string): Run {
  if (shown.includes(run.text)) return run;
  const text = run.text.replace(/^[\s,;:|\u2013\u2014-]+/, "");
  return text !== run.text && text !== "" && shown.includes(text) ? { ...run, text } : run;
}

/** A piece not found in what the page shows is looked for in its hidden text, between its
 * placed neighbours, since Readability judges visibility only by inline style and attributes.
 * Found there, it holds its place, so the pieces either side of it can't be recovered across
 * it, but it isn't read. */
function placeHidden(found: Run[], pieces: (Piece | null)[], stream: Stream): void {
  pieces.forEach((piece, i) => {
    if (piece !== null) return;
    const { text, element } = found[i];
    const [after, before] = between(pieces, i, stream.text.length);
    const at = stream.text.indexOf(text, after);
    if (at >= 0 && at + text.length <= before) {
      const end = at + text.length;
      pieces[i] = { start: at, end, text, role: "body", source: element, hidden: true };
    }
  });
}

/** A piece still unplaced because Readability cut something out of it (it deletes any element
 * whose class says "comment", which took Wikipedia's pronunciation out of an opening
 * paragraph) is read as the whole of its element on the live page. That holds only when the
 * element holds no other piece, shows, lies between the piece's placed neighbours, shows the
 * piece's words in order, and holds no math, whose rendered copy and hidden copy for screen
 * readers would both be read. */
function recoverCut(
  found: Run[],
  pieces: (Piece | null)[],
  shown: Shown,
  stream: Stream,
  visible: Visible,
): void {
  const live = document.getElementsByTagName("*");
  pieces.forEach((piece, i) => {
    if (piece !== null) return;
    const element = found[i].element;
    const origin = element.getAttribute(ORIGIN);
    if (origin === null || found.some((run, j) => j !== i && run.element === element)) return;
    const counterpart = live[Number(origin)];
    if (counterpart === undefined || counterpart.querySelector(MATH) !== null) return;
    const span = visible(counterpart) ? spanOf(stream, counterpart) : null;
    if (span === null) return;
    const [after, before] = between(pieces, i, stream.text.length);
    if (span[0] < after || span[1] > before) return;
    const [from, to] = shownSpan(shown, span[0], span[1]);
    const text = shown.text.slice(from, to);
    const wanted = tokens(found[i].text);
    let k = 0;
    for (const word of tokens(text)) if (k < wanted.length && word === wanted[k]) k++;
    if (wanted.length > 0 && k === wanted.length) {
      pieces[i] = { start: span[0], end: span[1], text, role: "body", source: element };
    }
  });
}

/** When nothing Readability chose is prose (it took arXiv's table of subjects and citations
 * over the abstract in a blockquote, which it doesn't score) and the page shows its own
 * description, that is read where it shows instead. Null when it doesn't apply. */
function describedInstead(
  body: Piece[],
  shown: Shown,
  stream: Stream,
  excerpt: string | null | undefined,
): Piece[] | null {
  const description = collapse(excerpt ?? "");
  if (!isProse(description) || body.some((piece) => !piece.hidden && isProse(piece.text))) {
    return null;
  }
  const at = shown.text.indexOf(description);
  if (at < 0) return null;
  const start = shown.map[at];
  const end = shown.map[at + description.length - 1] + 1;
  const source = stream.nodes[start].parentElement ?? document.body;
  return [{ start, end, text: description, role: "body", source }];
}

/** Puts added pieces among the body's, in page order. */
function merged(body: Piece[], added: Piece[]): Piece[] {
  return added.length === 0 ? body : [...body, ...added].sort((a, b) => a.start - b.start);
}

/** Whether any piece overlaps the stream span [start, end). */
function covered(body: Piece[], start: number, end: number): boolean {
  return body.some((piece) => piece.start < end && start < piece.end);
}

/** Some sites split an article over several containers of one tag and class, with ads between
 * them, and Readability takes only the first. The container holding most of the body's pieces
 * is the model, and each later visible container with its tag and class is read too, when its
 * paragraphs of prose hold CONTINUED_WORDS words and it isn't beside the article. Text already
 * found isn't read again. */
function withContinuedBody(body: Piece[], stream: Stream, visible: Visible): Piece[] {
  const read = body.filter((piece) => !piece.hidden);
  const counts = new Map<Element, number>();
  for (const piece of read) {
    const holder =
      stream.nodes[piece.start].parentElement?.closest("p, li, h2, h3, h4, h5, h6, blockquote, pre")
        ?.parentElement ?? null;
    if (holder === null || (holder.getAttribute("class") ?? "").trim() === "") continue;
    counts.set(holder, (counts.get(holder) ?? 0) + 1);
  }
  let model: Element | null = null;
  let most = 1;
  for (const [holder, n] of counts) {
    if (n > most) {
      model = holder;
      most = n;
    }
  }
  if (model === null) return body;
  const first = stream.nodes[read[0].start];
  const seen = new Set(body.map((piece) => piece.text));
  const added: Piece[] = [];
  for (const holder of document.body.getElementsByTagName(model.localName)) {
    if (holder.getAttribute("class") !== model.getAttribute("class") || !visible(holder)) continue;
    if (!(first.compareDocumentPosition(holder) & Node.DOCUMENT_POSITION_FOLLOWING)) continue;
    const span = besideArticle(holder) ? null : spanOf(stream, holder);
    if (span === null || covered(body, span[0], span[1])) continue;
    const prose = [...holder.querySelectorAll("p")]
      .filter((p) => visible(p))
      .map((p) => words(collapse(p.textContent ?? "")))
      .filter((n) => n >= PROSE_WORDS)
      .reduce((sum, n) => sum + n, 0);
    if (prose < CONTINUED_WORDS) continue;
    let cursor = span[0];
    for (const run of runs(holder)) {
      if (!visible(run.element) || seen.has(run.text)) continue;
      seen.add(run.text);
      const at = stream.text.indexOf(run.text, cursor);
      if (at < 0 || at + run.text.length > span[1]) continue;
      cursor = at + run.text.length;
      added.push({ start: at, end: cursor, text: run.text, role: "body", source: run.element });
    }
  }
  return merged(body, added);
}

/** Readability drops some of an article's own headings: any element whose class says "header"
 * (Substack's `header-anchor-post`), a heading boxed with a link (Wikipedia's "[edit]"), and a
 * first heading it takes for a repeat of the title. A visible heading inside the element that
 * holds the whole body is read when it leads into the body: no more than HEADING_GAP_WORDS
 * shown words, other such headings aside, lie between it and the next piece. One that is
 * mostly link text (a related article's title), the page's first h1 or a repeat of the title
 * isn't. */
function withRestoredHeadings(
  body: Piece[],
  shown: Shown,
  stream: Stream,
  visible: Visible,
  title: string | null | undefined,
): Piece[] {
  const read = body.filter((piece) => !piece.hidden);
  if (read.length < 2) return body;
  const container = commonAncestor(
    read.map((piece) => stream.nodes[piece.start].parentElement ?? document.body),
  );
  if (container === null || container === document.body || container === document.documentElement) {
    return body;
  }
  // The page's first visible h1 is its title, which is read as the headline.
  const titleHeading = [...document.body.querySelectorAll("h1")].find((h) => visible(h));
  const candidates: Piece[] = [];
  for (const heading of container.querySelectorAll("h1, h2, h3, h4, h5, h6")) {
    if (heading === titleHeading || !visible(heading) || besideArticle(heading)) continue;
    const span = spanOf(stream, heading);
    if (span === null || covered(body, span[0], span[1])) continue;
    const [from, to] = shownSpan(shown, span[0], span[1]);
    const text = shown.text.slice(from, to);
    const linked = [...heading.querySelectorAll("a[href]")].reduce(
      (n, a) => n + words(collapse(a.textContent ?? "")),
      0,
    );
    if (linked >= 0.8 * words(text) || (title != null && similar(text, title))) continue;
    candidates.push({ start: span[0], end: span[1], text, role: "body", source: heading });
  }
  // Shown words in the stream span [from, to) that no candidate holds.
  const gapWords = (from: number, to: number) => {
    const [start, end] = shownSpan(shown, from, to);
    let n = 0;
    let inWord = false;
    for (let i = start; i < end; i++) {
      if (covered(candidates, shown.map[i], shown.map[i] + 1)) continue;
      const space = shown.text[i] === " ";
      if (!space && !inWord) n++;
      inWord = !space;
    }
    return n;
  };
  const added = candidates.filter((candidate) => {
    const next = read.find((piece) => piece.start >= candidate.end);
    return next !== undefined && gapWords(candidate.end, next.start) <= HEADING_GAP_WORDS;
  });
  return merged(body, added);
}
