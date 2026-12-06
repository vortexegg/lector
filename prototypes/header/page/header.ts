// The header finder: the headline, the standfirst, the byline and the date near the top of the
// article, found in the page's visible lines, and the section label just above the headline,
// found so it isn't taken for the headline. What the page's metadata names but the page doesn't
// show is read without a highlight.

import { type Item, names, type Piece, type Role, similar, words } from "./pieces";
import { collapse, type Stream, spanOf } from "./stream";

/** A run of visible text in one block, as the page shows it: a line of the page. */
export interface Line {
  start: number;
  end: number;
  element: Element;
}

/** What Readability read from the page's metadata. */
export interface Meta {
  title?: string | null;
  byline?: string | null;
  excerpt?: string | null;
  publishedTime?: string | null;
}

type Visible = (element: Element | null) => boolean;

// The shown text between two stream offsets, a space between lines.
type ShownText = (start: number, end: number) => string;

// "dek" not followed by a letter: "article-dek", and "ContentHeaderDek" as well.
const STANDFIRST =
  /dek(?![a-z])|standfirst|subtitle|subhead|summary|description|excerpt|lede|intro|strap/i;
const BYLINE = /byline|author|contributor|writer|posted-?by/i;
const AUTHOR = "[rel=author], [itemprop=author]";
const CONTROL = "button, [role=button], select, input";
// A control's label, which a byline box can hold besides the name.
const CONTROL_TEXT = /^(share|save|follow|print|listen|bookmark|subscribe|show more)\b/i;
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
// A byline or byline box is no longer than this.
const BYLINE_CHARACTERS = 160;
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

const namedAuthor = (element: Element) => BYLINE.test(names(element)) || element.matches(AUTHOR);

const NAME_JOINERS = new Set(["and", "de", "la", "van", "der", "von", "den", "del", "of", "the"]);
// Two or three capitals: an avatar's initials, which name no one aloud.
const INITIALS = /^\p{Lu}{1,3}$/u;
// Two to four capitalised words: a person's name.
const NAME = /^\p{Lu}[\p{L}'’.-]*(\s+\p{Lu}[\p{L}'’.-]*){1,3}$/u;
// A label that opens an author list, not a name.
const AUTHOR_LABEL = /^(authors?|written by|contributors?|posted by|reporters?)$/i;

// Where a name is no byline: a page's footer, a comment, a form, the site's own logo or title.
const NOT_A_BYLINE =
  "footer, aside, nav, form, a[href='/'], [class*=comment i], [id*=comment i], [class*=logo i], [class*=site-title i], [class*=sitename i], [class*=brand i]";

/** The names in the byline Readability found, lower case: a list of authors is taken apart. */
function authorNames(byline: string | null): string[] {
  if (byline === null) return [];
  return byline
    .split(/\s*(?:,|;|&|\band\b|\|)\s*/i)
    .map((name) => collapse(name.replace(/^by:?\s+/i, "")).toLowerCase())
    .filter((name) => name.length >= 4 && /\p{L}/u.test(name));
}

/** A short line that holds an author's name and doesn't end like a sentence, away from the
 * places a name is no byline. The metadata's name only says what to look for: the line is
 * what's read. */
function namesAuthor(unit: Line, text: string, byline: string | null): boolean {
  if (/[.!?]["”’)]?$/.test(text) || unit.element.closest(NOT_A_BYLINE) !== null) return false;
  // Names, initials, numbers and joining words: a sentence about the author has more lower-case
  // words.
  const plain = text.split(/\s+/).filter((word) => /^\p{Ll}/u.test(word) && !NAME_JOINERS.has(word));
  if (plain.length > 0.25 * text.split(/\s+/).length) return false;
  const lower = text.toLowerCase();
  return authorNames(byline).some((name) => lower.includes(name));
}

/** How surely a line near the headline is a byline: 2 when it starts "By", or it or its parent
 * is named as an author, or it is mostly the byline Readability found, or it holds the author's
 * name (see namesAuthor); 1 when only an element further out is named as an author (a byline box
 * holding share buttons as well); 0 when nothing says so. */
function bylineStrength(stream: Stream, unit: Line, byline: string | null): number {
  const text = stream.text.slice(unit.start, unit.end);
  if (text.length > BYLINE_CHARACTERS || CONTROL_TEXT.test(text)) return 0;
  if (INITIALS.test(text.trim()) || AUTHOR_LABEL.test(text.trim())) return 0;
  const own = [unit.element, unit.element.parentElement].filter((e) => e !== null);
  if (
    /^by(\s|:|$)/i.test(text) ||
    own.some(namedAuthor) ||
    unit.element.querySelector(AUTHOR) !== null ||
    namesAuthor(unit, text, byline) ||
    (byline !== null &&
      byline.length < 80 &&
      text.includes(byline) &&
      byline.length >= 0.5 * text.length)
  ) {
    return 2;
  }
  return near(unit.element).some(namedAuthor) ? 1 : 0;
}

/** The byline's extent: the outermost author-named element around the line (up to four levels)
 * that holds no date, control or more than BYLINE_CHARACTERS, so "By" and the name in elements of
 * their own, or a name and the writer's job, are read as one byline. It starts before the line
 * only to take in a "By". */
function bylineBox(stream: Stream, unit: Line, shown: ShownText): [number, number] | null {
  let box: [number, number] | null = null;
  for (const e of near(unit.element)) {
    if (!namedAuthor(e)) continue;
    if (e.querySelector(`time, ${CONTROL}`) !== null || e.closest(CONTROL) !== null) continue;
    const span = spanOf(stream, e);
    if (
      span === null ||
      span[1] - span[0] > BYLINE_CHARACTERS ||
      DATE.test(stream.text.slice(span[0], span[1]))
    ) {
      continue;
    }
    if (span[0] <= unit.start && span[1] >= unit.end) box = span;
  }
  if (box !== null && box[0] < unit.start && !/^by:?$/i.test(shown(box[0], unit.start))) {
    box = [unit.start, box[1]];
  }
  return box;
}

// One unbroken word ending in a file extension: a file name, whose prefix is a date only by
// chance ("2026-03-11_notes.md").
const FILE_NAME = /^\S+\.[A-Za-z0-9]{1,5}$/;

/** The byline and the date in a line near the headline, either or both. A byline needs at
 * least `minStrength` (see bylineStrength). A file name holds no date. */
function bylineAndDate(
  stream: Stream,
  unit: Line,
  byline: string | null,
  minStrength: number,
  shown: ShownText,
): Piece[] {
  const text = stream.text.slice(unit.start, unit.end);
  if (text.length > BYLINE_CHARACTERS) return [];
  const out: Piece[] = [];
  let date: [number, number] | null = null;
  const time = unit.element.closest("time") ?? unit.element.querySelector("time");
  if (time !== null) {
    const span = spanOf(stream, time);
    if (span !== null && span[0] >= unit.start && span[1] <= unit.end) date = span;
  }
  if (date === null && !FILE_NAME.test(text)) {
    const match = DATE.exec(text);
    if (match !== null) {
      date = [unit.start + match.index, unit.start + match.index + match[0].length];
    }
  }
  if (minStrength > 0 && bylineStrength(stream, unit, byline) >= minStrength) {
    // The byline is its box, or else the line without its date, trimmed of separators.
    const box = date === null ? bylineBox(stream, unit, shown) : null;
    let start = box?.[0] ?? unit.start;
    let end = box?.[1] ?? unit.end;
    if (date !== null) {
      if (date[0] - unit.start > unit.end - date[1]) end = date[0];
      else start = date[1];
    }
    while (start < end && /[\s·|•,–—-]/.test(stream.text[start])) start++;
    while (end > start && /[\s·|•,–—-]/.test(stream.text[end - 1])) end--;
    // "By Jane Doe on 1 May": the word joining the byline to its date.
    const joiner = /\s+(on|at|posted|published|updated)$/i.exec(stream.text.slice(start, end));
    if (joiner !== null) end -= joiner[0].length;
    if (/\p{L}/u.test(stream.text.slice(start, end))) {
      out.push({ start, end, role: "byline", text: shown(start, end), source: unit.element });
    }
  }
  if (date !== null) {
    const [start, end] = date;
    out.push({
      start,
      end,
      role: "date",
      text: stream.text.slice(start, end),
      source: unit.element,
    });
  }
  return out;
}

/** The header around the body's pieces: header pieces found on the page, and items the
 * metadata names that the page doesn't show. A body piece found to be a header item takes its
 * role, and one the header items hold most of is skipped as "header". */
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
  const shown: ShownText = (start, end) =>
    collapse(
      lines
        .filter((line) => line.end > start && line.start < end)
        .map((line) => stream.text.slice(Math.max(line.start, start), Math.min(line.end, end)))
        .join(" "),
    );
  const lineAt = (offset: number) => {
    const index = lines.findIndex((line) => line.end > offset);
    return index < 0 ? lines.length : index;
  };
  // The headline: a line matching the title just above the body, or one of the body's own first
  // pieces (Readability sometimes starts its body with the page's header).
  let bodyLine = lineAt(kept[0].start);
  let headline = -1;
  const title = meta.title ?? "";
  for (let i = bodyLine - 1; i >= Math.max(0, bodyLine - 60) && title !== ""; i--) {
    if (similar(textOf(lines[i]), title)) {
      headline = i;
      break;
    }
  }
  let firstBody = 0;
  let headlineIsPiece = false;
  const titled =
    title === "" ? -1 : kept.slice(0, 4).findIndex((piece) => similar(piece.text, title));
  if (headline < 0 && titled >= 0) {
    kept[titled].role = "headline";
    headlineIsPiece = true;
    firstBody = titled + 1;
    headline = lineAt(kept[titled].start);
  }
  // Or a line among those first pieces that Readability dropped as a repeat of the title.
  if (headline < 0 && title !== "") {
    const prose = kept.slice(0, 8).find((piece) => words(piece.text) >= 20);
    const until = prose === undefined ? bodyLine + 15 : lineAt(prose.start);
    for (let i = bodyLine + 1; i < Math.min(until, bodyLine + 15, lines.length); i++) {
      if (similar(textOf(lines[i]), title)) {
        headline = i;
        const after = kept.findIndex((piece) => piece.start >= lines[i].end);
        firstBody = after < 0 ? kept.length : after;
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
    firstBody = 1;
    headline = bodyLine;
  }
  if (headline >= 0 && !headlineIsPiece) header.push(lineAsPiece(lines[headline], "headline"));
  if (headline < 0 && title !== "") unplaced.push({ role: "headline", text: collapse(title) });
  // The section label: a short line just above the headline that isn't a sentence or a date.
  if (headline > 0) {
    const line = lines[headline - 1];
    const text = textOf(line);
    if (
      words(text) <= 5 &&
      text.length <= 40 &&
      !/[.!?]$/.test(text) &&
      !DATE.test(text) &&
      !inMenu(line.element)
    ) {
      header.push(lineAsPiece(line, "section"));
    }
  }
  // Between the headline and the body: the standfirst, the byline and the date. Readability
  // sometimes starts its body with them, so its first few pieces are looked at too.
  if (firstBody < kept.length) bodyLine = lineAt(kept[firstBody].start);
  // The header ends at the first piece of real prose, so header lines Readability dropped
  // among header pieces it kept (a byline between its standfirst and its date) are looked at
  // too.
  const prose = kept.slice(firstBody, firstBody + 4).find((piece) => words(piece.text) >= 20);
  const looked = kept.slice(firstBody, firstBody + 4);
  const headerEnd =
    prose !== undefined
      ? Math.max(bodyLine, lineAt(prose.start))
      : Math.max(bodyLine, looked.length === 0 ? 0 : lineAt(looked[looked.length - 1].start) + 1);
  const units: Line[] = [];
  const from = headline >= 0 ? headline + 1 : Math.max(0, bodyLine - 15);
  for (let i = from; i < headerEnd && i < from + 15; i++) {
    const line = lines[i];
    if (line.element.closest("figcaption, nav") !== null) continue;
    // A figure that holds the headline is the page's header, not an image's frame.
    const figure = line.element.closest("figure");
    if (figure !== null && !(headline >= 0 && figure.contains(lines[headline].element))) continue;
    // A line a kept piece holds whole is looked at as that piece.
    if (i >= bodyLine && kept.some((p) => p.start <= line.start && p.end >= line.end)) continue;
    units.push(line);
  }
  // Readability sometimes keeps only the end of the body's first line ("on 28 July" from "By
  // Jane Doe on 28 July"), so that line is looked at whole too.
  if (
    firstBody < kept.length &&
    bodyLine < lines.length &&
    lines[bodyLine].start < kept[firstBody].start &&
    headline < bodyLine
  ) {
    units.push(lines[bodyLine]);
  }
  // The pieces Readability kept around the headline: any before it (a date above it, say) and
  // the first few after it.
  const leading = [
    ...kept.slice(0, firstBody).filter((piece) => piece.role !== "headline"),
    ...kept.slice(firstBody, firstBody + 4),
  ];
  let standfirst = false;
  const has = (role: Role) =>
    header.some((p) => p.role === role) ||
    body.some((p) => p.role === role && (p.rule === undefined || p.rule === "header"));
  // A line that is surely a byline wins over one that is only inside a byline box.
  const minStrength = units.some((unit) => bylineStrength(stream, unit, meta.byline ?? null) === 2)
    ? 2
    : 1;
  // A later line that is itself an author's name, beside one already found: a second author.
  const coAuthor = (unit: Line) =>
    !header.some((p) => p.start < unit.end && p.end > unit.start) &&
    NAME.test(stream.text.slice(unit.start, unit.end).trim()) &&
    [unit.element, unit.element.parentElement].some((e) => e !== null && namedAuthor(e));
  const consider = (unit: Line, piece: Piece | null, afterHeadline: boolean, first: boolean) => {
    const text = stream.text.slice(unit.start, unit.end);
    // A piece the header items found already hold is read as them.
    if (piece !== null) {
      const held = header.reduce(
        (sum, p) => sum + Math.max(0, Math.min(p.end, unit.end) - Math.max(p.start, unit.start)),
        0,
      );
      if (held > 0 && held >= 0.6 * (unit.end - unit.start)) {
        piece.rule = "header";
        return;
      }
    }
    // One byline and one date: the first found wins.
    const found = bylineAndDate(stream, unit, meta.byline ?? null, minStrength, shown).filter(
      (p) => !has(p.role) || (p.role === "byline" && coAuthor(unit)),
    );
    // A body piece is taken as header only when the header items are most of it, so a
    // paragraph that mentions a date stays a paragraph.
    const covered = found.reduce((sum, p) => sum + p.end - p.start, 0);
    if (found.length > 0 && (piece === null || covered >= 0.6 * (unit.end - unit.start))) {
      if (piece !== null) {
        // A body piece that is all byline and date becomes them.
        piece.role = found[0].role;
        if (found.length === 1 && found[0].start === unit.start && found[0].end === unit.end) {
          return;
        }
        piece.rule = "header";
      }
      header.push(...found);
      return;
    }
    // A short sentence on the line right after the headline is a standfirst too.
    // Not a paragraph beside the body's next one: that is the body's opening.
    const next = kept.find((p) => p.start >= unit.end && p !== piece);
    const opensBody =
      next !== undefined &&
      unit.element.parentElement?.contains(stream.nodes[next.start]) === true &&
      words(text) > 40;
    const dek =
      first && !opensBody && words(text) >= 3 && words(text) <= 60 && /[.!?]["”’)]?$/.test(text);
    if (
      !standfirst &&
      text.length <= 400 &&
      (dek ||
        (words(text) >= 6 &&
          (near(unit.element).some((e) => STANDFIRST.test(names(e))) ||
            (meta.excerpt != null &&
              meta.excerpt.length > 30 &&
              similar(text.slice(0, 60), meta.excerpt.slice(0, 60))) ||
            (piece === null && afterHeadline && unit.element.closest("h2") !== null))))
    ) {
      standfirst = true;
      if (piece !== null) piece.role = "standfirst";
      else
        header.push({
          start: unit.start,
          end: unit.end,
          role: "standfirst",
          text,
          source: unit.element,
        });
    }
  };
  units.forEach((unit, i) => {
    consider(unit, null, i < 3, headline >= 0 && unit === lines[headline + 1]);
  });
  for (const piece of leading) {
    const live = stream.nodes[piece.start].parentElement;
    if (live === null) continue;
    const unit = { start: piece.start, end: piece.end, element: live };
    consider(unit, piece, false, headline >= 0 && lineAt(piece.start) === headline + 1);
  }
  // Some sites put the byline and date above the headline.
  for (
    let i = headline - 1;
    i >= Math.max(0, headline - 4) && (!has("byline") || !has("date"));
    i--
  ) {
    const line = lines[i];
    if (line.element.closest("figure, figcaption, nav") !== null) continue;
    if (header.some((p) => p.start === line.start)) continue;
    header.push(
      ...bylineAndDate(stream, line, meta.byline ?? null, 1, shown).filter((p) => !has(p.role)),
    );
  }
  // A byline Readability took from elsewhere on the page is read where it stands when the line
  // says "By" (an interview's "By Chloé Lula" at its end), but only inside the article: up to
  // three lines past its last piece, so a related article's card further down isn't taken for
  // it.
  if (!has("byline") && meta.byline != null && headline >= 0) {
    const want = collapse(meta.byline).toLowerCase();
    const last = lineAt(kept[kept.length - 1].start);
    for (const line of lines.slice(headline + 1, last + 4)) {
      const text = textOf(line);
      if (/^by:?\s+/i.test(text) && text.replace(/^by:?\s+/i, "").toLowerCase() === want) {
        header.push(lineAsPiece(line, "byline"));
        break;
      }
    }
  }
  // Otherwise the metadata's byline and date are read with the header, without a highlight.
  if (!has("byline") && meta.byline != null && /\p{L}/u.test(meta.byline)) {
    unplaced.push({ role: "byline", text: collapse(meta.byline) });
  }
  if (!has("date") && meta.publishedTime != null) {
    const date = new Date(meta.publishedTime);
    if (!Number.isNaN(date.getTime())) {
      const text = date.toLocaleDateString("en-US", {
        year: "numeric",
        month: "long",
        day: "numeric",
        timeZone: "UTC",
      });
      unplaced.push({ role: "date", text });
    }
  }
  return { header, unplaced };
}

const ROLES: Role[] = ["section", "headline", "standfirst", "byline", "date", "body"];

/** Placed items in page order, with the others put where a listener expects them: a byline or
 * date above the headline after it, an unplaced headline first, and an unplaced byline or date
 * after the last header item. */
export function readOrder(placed: Item[], unplaced: Item[]): Item[] {
  const out = [...placed].sort((a, b) => (a.at?.[0] ?? 0) - (b.at?.[0] ?? 0));
  const headline = out.findIndex((item) => item.role === "headline");
  const above = out
    .slice(0, Math.max(0, headline))
    .filter((item) => item.role === "byline" || item.role === "date");
  for (const item of above) out.splice(out.indexOf(item), 1);
  const moved = [...above, ...unplaced].sort(
    (a, b) => ROLES.indexOf(a.role) - ROLES.indexOf(b.role),
  );
  for (const item of moved) {
    if (item.role === "section") out.unshift(item);
    else if (item.role === "headline") {
      const at = out.findIndex((it) => it.role !== "section");
      out.splice(at < 0 ? out.length : at, 0, item);
    } else {
      let at = 0;
      out.forEach((it, i) => {
        if (it.role !== "body") at = i + 1;
      });
      out.splice(at, 0, item);
    }
  }
  return out;
}
