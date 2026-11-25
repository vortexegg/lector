// The header finder: the headline near the top of the article, found in the page's visible
// lines, and the section label just above it, found so it isn't taken for the headline. A title
// the page doesn't show is read without a highlight.

import { type Item, names, type Piece, type Role, similar, words } from "./pieces";
import { collapse, type Stream } from "./stream";

/** A run of visible text in one block, as the page shows it: a line of the page. */
export interface Line {
  start: number;
  end: number;
  element: Element;
}

/** What Readability read from the page's metadata. */
export interface Meta {
  title?: string | null;
}

type Visible = (element: Element | null) => boolean;

const KICKER = /kicker|eyebrow|section|categor|rubric|label|topic|overline|flag|(^|[-_ ])tag/i;
const INLINE = new Set([
  "inline",
  "inline-block",
  "inline-flex",
  "inline-grid",
  "contents",
  "ruby",
]);
// A site's menu holds more links than a section's navigation does.
const SECTION_NAV_LINKS = 15;
const MONTH =
  "(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\\.?";
const DATE = new RegExp(
  "(?:(?:Updated|Published|Posted)(?: on)?:?\\s+)?(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\\s+)?" +
    // A day may be a range: "15-18 October 2025", "October 15–18, 2025".
    `(?:${MONTH}\\s+\\d{1,2}(?:st|nd|rd|th)?(?:\\s*[-–]\\s*\\d{1,2})?,?\\s+\\d{4}|\\d{1,2}(?:st|nd|rd|th)?(?:\\s*[-–]\\s*\\d{1,2})?\\s+${MONTH},?\\s+\\d{4}|\\d{4}-\\d{2}-\\d{2}|${MONTH}\\s+\\d{4})`,
  "i",
);

/** The page's lines: each run of visible text in one block, a `<br>` starting a new one. */
export function findLines(stream: Stream, visible: Visible): Line[] {
  const blockOf = new Map<Element, Element>();
  const block = (element: Element): Element => {
    let found = blockOf.get(element);
    if (found !== undefined) return found;
    let at: Element = element;
    while (
      at !== document.body &&
      at.parentElement !== null &&
      INLINE.has(getComputedStyle(at).display)
    ) {
      at = at.parentElement;
    }
    found = at;
    blockOf.set(element, found);
    return found;
  };
  const walker = document.createTreeWalker(
    document.body,
    NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT,
    {
      acceptNode: (node) =>
        node.nodeType === Node.ELEMENT_NODE &&
        (node as Element).matches("script, style, noscript, template")
          ? NodeFilter.FILTER_REJECT
          : NodeFilter.FILTER_ACCEPT,
    },
  );
  const lines: Line[] = [];
  let last: Element | null = null;
  let breakPending = true;
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if ((node as Element).localName === "br") breakPending = true;
      continue;
    }
    const parent = node.parentElement;
    const own = stream.indexes.get(node as Text);
    if (parent === null || own === undefined || !visible(parent)) continue;
    let first = -1;
    let end = -1;
    for (const index of own) {
      if (index < 0 || stream.text[index] === " ") continue;
      if (first < 0) first = index;
      end = index + 1;
    }
    if (first < 0) continue;
    const at = block(parent);
    if (breakPending || at !== last) {
      lines.push({ start: first, end, element: at });
      breakPending = false;
      last = at;
    } else {
      lines[lines.length - 1].end = end;
    }
  }
  return lines;
}

/** A site's menu or a table of contents: navigation that isn't a breadcrumb and holds more
 * links than a section's navigation does. */
function inMenu(element: Element): boolean {
  const nav = element.closest("nav, [role=navigation]");
  if (nav === null) return false;
  const label = `${names(nav)} ${nav.getAttribute("aria-label") ?? ""}`;
  if (/breadcrumb/i.test(label)) return false;
  return (
    /(^|[-_ ])toc([-_ ]|$)|contents/i.test(label) ||
    nav.querySelectorAll("a").length > SECTION_NAV_LINKS
  );
}

/** The element and up to three of its ancestors. */
function near(element: Element): Element[] {
  const out: Element[] = [];
  for (
    let at: Element | null = element;
    at !== null && out.length < 4 && at !== document.body;
    at = at.parentElement
  ) {
    out.push(at);
  }
  return out;
}

/** The headline and section label around the body's pieces, as header pieces found on the
 * page, or the title as an item to read without a highlight when the page doesn't show it. A
 * body piece found to be the headline takes its role. */
export function findHeader(
  stream: Stream,
  lines: Line[],
  body: Piece[],
  meta: Meta,
): { header: Piece[]; unplaced: Item[] } {
  const header: Piece[] = [];
  const unplaced: Item[] = [];
  const kept = body.filter((p) => p.rule === undefined && !p.hidden);
  if (kept.length === 0) return { header, unplaced };
  const textOf = (line: Line) => stream.text.slice(line.start, line.end);
  const lineAsPiece = (line: Line, role: Role): Piece => ({
    start: line.start,
    end: line.end,
    role,
    text: textOf(line),
    source: line.element,
  });
  const lineAt = (offset: number) => {
    const index = lines.findIndex((line) => line.end > offset);
    return index < 0 ? lines.length : index;
  };
  // The headline: a line matching the title just above the body, or one of the body's own first
  // pieces (Readability sometimes starts its body with the page's header).
  const bodyLine = lineAt(kept[0].start);
  let headline = -1;
  const title = meta.title ?? "";
  for (let i = bodyLine - 1; i >= Math.max(0, bodyLine - 60) && title !== ""; i--) {
    if (similar(textOf(lines[i]), title)) {
      headline = i;
      break;
    }
  }
  let headlineIsPiece = false;
  const titled =
    title === "" ? -1 : kept.slice(0, 4).findIndex((piece) => similar(piece.text, title));
  if (headline < 0 && titled >= 0) {
    kept[titled].role = "headline";
    headlineIsPiece = true;
    headline = lineAt(kept[titled].start);
  }
  // Or a line among those first pieces that Readability dropped as a repeat of the title.
  if (headline < 0 && title !== "") {
    const prose = kept.slice(0, 8).find((piece) => words(piece.text) >= 20);
    const until = prose === undefined ? bodyLine + 15 : lineAt(prose.start);
    for (let i = bodyLine + 1; i < Math.min(until, bodyLine + 15, lines.length); i++) {
      if (similar(textOf(lines[i]), title)) {
        headline = i;
        break;
      }
    }
  }
  // Or the nearest h1 above the body.
  if (headline < 0) {
    for (let i = bodyLine - 1; i >= Math.max(0, bodyLine - 60); i--) {
      if (lines[i].element.closest("h1") !== null) {
        headline = i;
        break;
      }
    }
  }
  // Or the body's first piece, when it is an h1: a page whose title names only the site.
  if (headline < 0 && stream.nodes[kept[0].start].parentElement?.closest("h1") != null) {
    kept[0].role = "headline";
    headlineIsPiece = true;
    headline = bodyLine;
  }
  if (headline >= 0 && !headlineIsPiece) header.push(lineAsPiece(lines[headline], "headline"));
  if (headline < 0 && title !== "") unplaced.push({ role: "headline", text: collapse(title) });
  // The section label: a short line just above the headline, in a link or a kicker's class.
  if (headline > 0) {
    const line = lines[headline - 1];
    const text = textOf(line);
    if (
      words(text) <= 5 &&
      text.length <= 40 &&
      !/[.!?]$/.test(text) &&
      !DATE.test(text) &&
      !inMenu(line.element) &&
      (line.element.closest("a") !== null || near(line.element).some((e) => KICKER.test(names(e))))
    ) {
      header.push(lineAsPiece(line, "section"));
    }
  }
  return { header, unplaced };
}
