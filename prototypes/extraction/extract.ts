// The hybrid extractor, run on a replayed capture: Readability's body found by text in the live
// page, a header finder around it, and named skip rules. Its output indexes the page's text
// stream (stream.ts), which the review page rebuilds to show what is read.

import { Readability } from "@mozilla/readability";
import { locateSentences } from "../../page/sentences";
import { type Item, type Role, readOrder } from "./order";
import { buildStream, collapse, hash, rangeOf, type Stream } from "./stream";

// ---------------------------------------------------------------------------------------------
// Settings the session tunes.

/** A body with fewer words than this is no article. */
const MIN_ARTICLE_WORDS = 40;

const NAMED = {
  caption: /caption|credit/i,
  related: /related|recommend|more-?from|most-?(read|viewed|popular)|read-?next|trending|you-?may-?like/i,
  // Not "subscriber" or a bare "paywall": sites put those on the article's own paragraphs.
  cta: /newsletter|subscribe(?!r)|sign-?up|promo|(^|[-_ ])cta([-_ ]|$)|paywall-?(overlay|prompt|modal|banner|message)|donat|membership/i,
  share: /(^|[-_ ])(share|sharing|social)/i,
  kicker: /kicker|eyebrow|section|categor|rubric|label|topic|overline|flag|(^|[-_ ])tag/i,
  // "dek" not followed by a letter: "article-dek", and "ContentHeaderDek" as well.
  standfirst: /dek(?![a-z])|standfirst|subtitle|subhead|summary|description|excerpt|lede|intro|strap/i,
  byline: /byline|author|contributor|writer|posted-?by/i,
  comment: /comment|repl(y|ies)|discussion|disqus/i,
  footer: /footer|colophon|site-?info/i,
  references: /(^|[-_ ])(references?|bibliography|ref-?list|reflist|citation-?list)([-_ ]|$)/i,
};
/** A class naming a subscriber or registration gate. */
const GATE = /(?:^|[-_])(?:subscriber-gated|gated|paywall|paywalled|regwall|metered|locked|premium)(?:$|[-_])/i;
/** A shown gate that renders less than this share of the text it holds, and holds back at least
 * GATE_WITHHELD_WORDS, is keeping the article from a reader without access. */
const GATE_SHOWN_SHARE = 0.25;
/** A later container like the body's is read only when its paragraphs of at least
 * CONTINUED_PARAGRAPH_WORDS hold CONTINUED_PROSE_WORDS between them. */
const CONTINUED_PARAGRAPH_WORDS = 12;
const CONTINUED_PROSE_WORDS = 40;
const GATE_WITHHELD_WORDS = 100;

const CTA_TEXT =
  /^(subscribe|sign up|sign in|log in|join|support (us|our)|donate|get (our|the) newsletter|already a subscriber|become a (member|subscriber)|follow us)/i;

/** A rule that keeps a piece Readability found from being read. */
interface Rule {
  name: string;
  skips: (piece: Context) => boolean;
}
interface Context {
  // The live element the piece's first character sits in, its ancestors up to the article's
  // container, and the element Readability put it in.
  live: Element;
  chain: Element[];
  read: Element;
  text: string;
}
/** A table of contents: at least four links, nearly all of them jumping within the page, with
 * little text besides. Its entries are read anyway where they head their sections. */
const contents = new Map<Element, boolean>();
function isContents(element: Element): boolean {
  let cached = contents.get(element);
  if (cached !== undefined) return cached;
  const links = [...element.querySelectorAll("a[href]")];
  const inPage = links.filter((a) => /^#./.test(a.getAttribute("href") ?? ""));
  const all = words(collapse(element.textContent ?? ""));
  const linked = inPage.reduce((sum, a) => sum + words(collapse(a.textContent ?? "")), 0);
  cached = inPage.length >= 4 && inPage.length >= 0.8 * links.length && linked >= 0.8 * all;
  contents.set(element, cached);
  return cached;
}
const named = (c: Context, pattern: RegExp) => c.chain.some((e) => pattern.test(names(e)));
const RULES: Rule[] = [
  {
    name: "caption",
    skips: (c) => c.read.closest("figure, figcaption") !== null || c.live.closest("figure, figcaption") !== null || named(c, NAMED.caption),
  },
  { name: "related", skips: (c) => named(c, NAMED.related) },
  // A table of facts beside an encyclopedia article: born, education, known for. Only a table:
  // ModDB names its description box "infobox".
  { name: "infobox", skips: (c) => c.chain.some((e) => e.localName === "table" && /(^|[-_ ])infobox([-_ ]|$)/i.test(names(e))) },
  {
    name: "call to action",
    skips: (c) =>
      named(c, NAMED.cta) ||
      (c.text.length < 300 && CTA_TEXT.test(c.text)) ||
      // A short paragraph whose link is a sign-up: "Want the best of VICE News…? Sign up here."
      (c.text.length < 200 &&
        [...(c.live.closest("p, li") ?? c.live).querySelectorAll("a")].some((a) => CTA_TEXT.test(collapse(a.textContent ?? "")))),
  },
  { name: "share", skips: (c) => named(c, NAMED.share) },
  { name: "contents", skips: (c) => c.chain.some(isContents) },
  {
    name: "breadcrumbs",
    skips: (c) =>
      c.chain.some((e) => /breadcrumb/i.test(`${names(e)} ${e.getAttribute("aria-label") ?? ""}`) || e.matches('[itemtype*="BreadcrumbList"]')),
  },
  {
    name: "boilerplate",
    skips: (c) =>
      c.chain.some((e) => e.matches("nav, footer, aside, [role=navigation], [role=contentinfo], [role=complementary]")) ||
      /^From Wikipedia, the free encyclopedia$/.test(c.text),
  },
];

/** A page a site shows instead of the article to a browser it doesn't trust: a bot check, or a
 * demand to turn off an ad blocker. Only a short page counts, so an article that mentions one
 * is still read. */
const BLOCK_TITLE = /^just a moment\.*$|^attention required|^access denied|^[\w-]+(\.[\w-]+)*\.[a-z]{2,}$/i;
const BLOCK_TEXT = /enable (javascript|js)|disable (any|your) ad ?-?blocker|verify (that )?you are (a )?human|checking (if the site connection is secure|your browser)/i;
const BLOCK_MAX_WORDS = 150;
function blockPage(visibleWords: number, text: string): string | null {
  if (visibleWords > BLOCK_MAX_WORDS) return null;
  if (BLOCK_TITLE.test(document.title.trim()) || BLOCK_TEXT.test(text)) return "a bot check or block page, not the article";
  return null;
}

/** A wall over the article: a shown element named as one, whose own text is a short prompt to
 * subscribe or log in. A wall over a whole article is ignored, since its text is in the page and
 * can be read; a wall over a teaser of fewer than WALL_TEASER_WORDS body words means the rest was
 * never sent. */
const WALL = /paywall|gateway|regwall|reg-wall|subscriber-wall|meter(ed)?-?(wall|modal)/i;
// A prompt that says the reader can't go on, not a sale banner or a sentence about subscribers.
const WALL_PROMPT =
  /continue reading|keep reading|already a subscriber|(log ?in|sign ?in) or (create|register)|create (a free |an )?account to|without logging in|subscribe to (read|continue)/i;
const WALL_MAX_WORDS = 200;
const WALL_TEASER_WORDS = 300;

/** Why the page is no article when a gate holds the article back, as the reason to give. */
function withheldByGate(bodyWords: number): string | null {
  for (const el of bodyWords < WALL_TEASER_WORDS ? document.body.querySelectorAll("[class], [id]") : []) {
    // Some sites name the article's own paragraphs "paywall".
    if (el.matches("p, li") || !WALL.test(names(el)) || !(el instanceof HTMLElement)) continue;
    if (!el.checkVisibility({ visibilityProperty: true })) continue;
    const text = collapse(el.innerText);
    const n = words(text);
    if (n > 0 && n <= WALL_MAX_WORDS && WALL_PROMPT.test(text)) return "behind a subscriber gate (a wall covers it)";
  }
  for (const el of document.body.querySelectorAll("[class]")) {
    if (!(el.getAttribute("class") ?? "").split(/\s+/).some((token) => GATE.test(token))) continue;
    if (!(el instanceof HTMLElement) || !el.checkVisibility({ visibilityProperty: true })) continue;
    const saved = words(collapse(el.textContent ?? ""));
    const shown = words(collapse(el.innerText));
    if (saved - shown >= GATE_WITHHELD_WORDS && shown < saved * GATE_SHOWN_SHARE) {
      return `behind a subscriber gate (${shown} of its ${saved} words shown)`;
    }
  }
  return null;
}

// ---------------------------------------------------------------------------------------------

export interface Piece {
  start: number;
  end: number;
  role: Role;
  text: string;
  // The rule that keeps it from being read, if any.
  rule?: string;
  code?: boolean;
  table?: boolean;
  // Found only in text the page doesn't show, or its span covers text the page doesn't show.
  hidden?: boolean;
  spansHidden?: boolean;
  // Found by the continued-body rule, not by Readability.
  continued?: boolean;
  // A heading Readability dropped, put back.
  restored?: boolean;
}

export interface Result {
  stream: { length: number; hash: string };
  meta: Record<string, string | null | undefined>;
  noArticle: string | null;
  pieces: Piece[];
  unplaced: Item[];
  read: Item[];
  sentences: { text: string; item: number; code: boolean }[];
  lines: [number, number][];
  misses: string[];
  rangeMismatches: number;
  rangesWithSilentText: number;
  ruleCounts: Record<string, number>;
  // Pieces the continued-body rule added.
  continued: number;
  restored: number;
  words: { visible: number; read: number; body: number };
  ms: number;
}

const words = (text: string) => text.split(" ").filter((w) => /[\p{L}\p{N}]/u.test(w)).length;

function names(element: Element): string {
  const cls = typeof element.className === "string" ? element.className : (element.getAttribute("class") ?? "");
  return `${cls} ${element.id}`;
}

// --- Visibility, on the replayed page whose marks re-apply what the live page computed. -----

const shown = new Map<Element, boolean>();
function visible(element: Element | null): boolean {
  if (element === null) return false;
  let cached = shown.get(element);
  if (cached !== undefined) return cached;
  // A `display: contents` element has no box of its own, so ask the one that holds it.
  let at: Element | null = element;
  while (at !== null && getComputedStyle(at).display === "contents") at = at.parentElement;
  cached = at !== null && at.checkVisibility({ visibilityProperty: true });
  shown.set(element, cached);
  return cached;
}

/** The stream's visible characters only, whitespace collapsed again, with the stream index of
 * each. */
function visibleText(stream: Stream): { text: string; map: number[] } {
  const chars: string[] = [];
  const map: number[] = [];
  for (let i = 0; i < stream.text.length; i++) {
    if (!visible(stream.nodes[i].parentElement)) continue;
    const c = stream.text[i];
    if (c === " " && (chars.length === 0 || chars[chars.length - 1] === " ")) continue;
    chars.push(c);
    map.push(i);
  }
  return { text: chars.join(""), map };
}

// --- Lines: runs of visible text in one block, as the page shows them. -----------------------

const INLINE = new Set(["inline", "inline-block", "inline-flex", "inline-grid", "contents", "ruby"]);
interface Line {
  start: number;
  end: number;
  element: Element;
}

function findLines(stream: Stream): Line[] {
  const blockOf = new Map<Element, Element>();
  const block = (element: Element): Element => {
    let found = blockOf.get(element);
    if (found !== undefined) return found;
    let at: Element = element;
    while (at !== document.body && at.parentElement !== null && INLINE.has(getComputedStyle(at).display)) {
      at = at.parentElement;
    }
    found = at;
    blockOf.set(element, found);
    return found;
  };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
    acceptNode: (node) =>
      node.nodeType === Node.ELEMENT_NODE && (node as Element).matches("script, style, noscript, template")
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT,
  });
  const lines: Line[] = [];
  let last: Element | null = null;
  let breakPending = true;
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if ((node as Element).tagName === "BR") breakPending = true;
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

// --- Readability's pieces: runs of text in one block of its article. -------------------------

const BLOCK = new Set(
  (
    "address article aside blockquote caption dd details dialog div dl dt fieldset figcaption figure footer form " +
    "h1 h2 h3 h4 h5 h6 header hgroup hr li main nav ol p pre section summary table tbody td tfoot th thead tr ul"
  ).split(" "),
);

/** Each run of text in one block, so a block's own text around nested blocks (a list item's
 * text above its sub-list) is a piece of its own, and a `<br>` ends a piece. */
/** Rendered math: MathJax, KaTeX and MathML. */
const MATH = "math, .MathJax, .MathJax_CHTML, mjx-container, .katex";

/** The attribute that numbers each element of the clone Readability reads. */
const ORIGIN = "data-lector-origin";

/** The runs of letters and digits in a text. */
const tokens = (text: string) => text.match(/[\p{L}\p{N}]+/gu) ?? [];

/** Whether every one of these words appears in that list, in order. */
function inOrder(wanted: string[], have: string[]): boolean {
  let k = 0;
  for (const word of have) if (k < wanted.length && word === wanted[k]) k++;
  return wanted.length > 0 && k === wanted.length;
}

function readabilityPieces(content: Element): { text: string; element: Element }[] {
  const out: { text: string; element: Element }[] = [];
  let buffer = "";
  let owner: Element = content;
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
        if (tag === "script" || tag === "style" || tag === "noscript" || tag === "template") continue;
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

// --- Reference lists. ---------------------------------------------------------------------

const REFERENCES_HEADING = /^(references|bibliography|works cited|literature cited|cited works|reference list|endnotes)$/i;
/** The sections after an article that aren't the article: a journal's back matter, links to
 * other pages, how to cite it. */
const BACK_MATTER_HEADING =
  /^(funding( information)?|ethics declarations|competing interests|conflicts? of interest|additional information|rights and permissions|reprints and permissions|about this article|publisher'?s note|supplementary (information|materials?)|author contributions|(article )?citation|cite this article|how to cite( this article)?)$/i;
/** Links to other pages, which end where prose starts again (a bio after them). */
const RELATED_HEADING = /^(related (content|articles?|posts?|reading|stories)|see also|further reading)$/i;
/** A section about the author, read when it is prose (a bio) and not when it is a list of names
 * and addresses. */
const AUTHOR_HEADING = /^(about the authors?|authors?|author information|author bio(graphy)?|biographies|contributors?)$/i;
const COMMENTS_HEADING = /^(\d+ )?(comments?|responses?|leave a (reply|comment))$/i;
/** An author section is prose when this share of its words are in sentences of at least
 * CONTINUED_PARAGRAPH_WORDS words. */
const PROSE_SHARE = 0.6;

/** The level of the heading a piece is, or 0: h1 to h6, or 7 for a paragraph that is all bold
 * text, which stands in for a heading on some sites. */
function headingLevel(live: Element): number {
  const heading = live.closest("h1, h2, h3, h4, h5, h6");
  if (heading !== null) return Number(heading.localName[1]);
  const block = live.closest("p");
  const bold = block !== null && block.querySelector("strong, b") !== null &&
    collapse(block.textContent ?? "") === collapse([...block.querySelectorAll("strong, b")].map((b) => b.textContent ?? "").join(" "));
  return bold ? 7 : 0;
}

/** A piece of prose: at least CONTINUED_PARAGRAPH_WORDS words with a sentence ending in them,
 * which a name, an address or a link's title lacks. */
function isProse(piece: Piece): boolean {
  const text = piece.text.replace(/(\[\d+\])+$/, "");
  return words(text) >= CONTINUED_PARAGRAPH_WORDS && (/[.!?]["”’)]?$/.test(text) || /[a-z][.!?]["”’)]? [A-Z]/.test(text));
}

/** Sections that aren't the article: everything from a heading such as "References",
 * "Acknowledgements" or "Comments" up to the next heading of the same or a higher level or the
 * end of the element around the heading, and anything inside an element named as a reference
 * list. A heading is an h1 to h6, a paragraph of bold text, or a piece that is one of these
 * names and opens its block. An author section is skipped only when it isn't prose, and a section of
 * related links ends where prose starts. */
function skipSections(pieces: Piece[], lives: Element[], container: Element | null): void {
  const kinds: { heading: RegExp; rule: string; unlessProse?: boolean; endsAtProse?: boolean }[] = [
    { heading: REFERENCES_HEADING, rule: "references" },
    { heading: BACK_MATTER_HEADING, rule: "back matter" },
    { heading: RELATED_HEADING, rule: "back matter", endsAtProse: true },
    { heading: AUTHOR_HEADING, rule: "back matter", unlessProse: true },
    { heading: COMMENTS_HEADING, rule: "comments" },
  ];
  type Open = { level: number; scope: Element; rule: string; unlessProse?: boolean; endsAtProse?: boolean; members: Piece[] };
  let open: Open | null = null;
  const close = () => {
    if (open === null) return;
    const [, ...body] = open.members;
    const total = body.reduce((n, p) => n + words(p.text), 0);
    const prose = body.filter(isProse).reduce((n, p) => n + words(p.text), 0);
    if (!(open.unlessProse && total > 0 && prose >= PROSE_SHARE * total)) {
      for (const p of open.members) if (p.rule === undefined) p.rule = open.rule;
    }
    open = null;
  };
  pieces.forEach((piece, i) => {
    const live = lives[i];
    const title = collapse(piece.text.replaceAll("\u00ad", "")).replace(/[:.]$/, "");
    const kind = kinds.find((k) => k.heading.test(title));
    // A block that opens with one of these names stands in for a heading; a label inside a
    // sentence or list item doesn't.
    const block = live.closest("p, div, li, td, section, article");
    const opens = block !== null && collapse(block.textContent ?? "").replaceAll("\u00ad", "").startsWith(collapse(piece.text.replaceAll("\u00ad", "")));
    const at = headingLevel(live) || (kind !== undefined && opens ? 7 : 0);
    if (open !== null && ((at > 0 && at <= open.level) || !open.scope.contains(live) || (open.endsAtProse && isProse(piece)))) close();
    if (kind !== undefined && at > 0 && open === null) {
      // The element around the heading: its nearest ancestor holding more than the heading and
      // a link beside it (Wikipedia's "[edit]").
      let scope: Element = live;
      while (scope.parentElement !== null && scope !== container && collapse(scope.textContent ?? "").length <= piece.text.length + 20) scope = scope.parentElement;
      open = { level: at, scope, rule: kind.rule, unlessProse: kind.unlessProse, endsAtProse: kind.endsAtProse, members: [] };
    }
    if (open !== null) open.members.push(piece);
    for (let el: Element | null = live; el !== null && el !== container && el !== document.body; el = el.parentElement) {
      // A heading's id is made from its own words ("Partial_bibliography"), so only its class counts.
      const name = /^h[1-6]$/.test(el.localName) ? (el.getAttribute("class") ?? "") : names(el);
      if (NAMED.references.test(name)) {
        if (piece.rule === undefined) piece.rule = "references";
        break;
      }
    }
  });
  close();
}

// --- The continued body. --------------------------------------------------------------------

/** Some sites split an article into several containers of one tag and class, with ads between
 * them, and Readability takes only the first. The container holding most of the read pieces
 * is found, and the text of each later visible container like it is read as body too, unless it
 * sits in comments, related links or navigation. Adds the pieces in page order and returns how
 * many it added. */
function continuedBody(stream: Stream, pieces: Piece[], readElements: Element[]): number {
  const holderOf = (piece: Piece) =>
    stream.nodes[piece.start].parentElement?.closest("p, li, h2, h3, h4, h5, h6, blockquote, pre")?.parentElement ?? null;
  const counts = new Map<Element, number>();
  for (const piece of pieces) {
    const holder = holderOf(piece);
    if (piece.hidden || holder === null || (holder.getAttribute("class") ?? "").trim() === "") continue;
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
  if (model === null) return 0;
  const cls = model.getAttribute("class");
  const firstNode = stream.nodes[pieces.find((p) => !p.hidden)?.start ?? 0];
  const covered = (start: number, end: number) => pieces.some((p) => p.start < end && start < p.end);
  const added: [Piece, Element][] = [];
  const seen = new Set(pieces.map((p) => p.text));
  for (const holder of document.body.getElementsByTagName(model.localName)) {
    if (holder.getAttribute("class") !== cls || !visible(holder)) continue;
    if (!(firstNode.compareDocumentPosition(holder) & Node.DOCUMENT_POSITION_FOLLOWING)) continue;
    const span = besideArticle(holder) ? null : spanOf(stream, holder);
    if (span === null || covered(span[0], span[1])) continue;
    // Only a container of prose: tags, product cards and sign-up boxes repeat a class too.
    const prose = [...holder.querySelectorAll("p")]
      .filter((p) => visible(p))
      .map((p) => words(collapse(p.textContent ?? "")))
      .filter((n) => n >= CONTINUED_PARAGRAPH_WORDS)
      .reduce((sum, n) => sum + n, 0);
    if (prose < CONTINUED_PROSE_WORDS) continue;
    let cursor = span[0];
    for (const run of readabilityPieces(holder)) {
      if (!visible(run.element) || seen.has(run.text)) continue;
      seen.add(run.text);
      const at = stream.text.indexOf(run.text, cursor);
      if (at < 0 || at + run.text.length > span[1]) continue;
      cursor = at + run.text.length;
      const piece: Piece = { start: at, end: cursor, role: "body", text: run.text, continued: true };
      if (run.element.closest("pre") !== null) piece.code = true;
      if (run.element.closest("table") !== null) piece.table = true;
      added.push([piece, run.element]);
    }
  }
  if (added.length === 0) return 0;
  const pairs: [Piece, Element][] = pieces.map((p, i) => [p, readElements[i]]);
  pairs.push(...added);
  pairs.sort((a, b) => a[0].start - b[0].start);
  pieces.splice(0, pieces.length, ...pairs.map((pair) => pair[0]));
  readElements.splice(0, readElements.length, ...pairs.map((pair) => pair[1]));
  return added.length;
}

/** Whether an element sits in comments, related links, a footer or navigation. */
function besideArticle(element: Element): boolean {
  for (let at: Element | null = element; at !== null && at !== document.body; at = at.parentElement) {
    if ([NAMED.comment, NAMED.related, NAMED.footer].some((n) => n.test(names(at))) || at.matches("nav, aside, footer, [role=navigation], [role=complementary]")) {
      return true;
    }
  }
  return false;
}

/** Readability drops some of an article's own headings: any element whose class says "header"
 * (Substack's `header-anchor-post`), a heading boxed with a link (Wikipedia's "[edit]"), and a
 * first heading it takes for a repeat of the title. A visible heading inside the element that
 * holds every read piece is read as body when it leads straight into read text: no more than
 * HEADING_GAP_WORDS unread words (other such headings aside) lie between it and the next read
 * piece. A heading that is a link (a related article's title), the page's first h1 or a repeat of
 * the title isn't. Adds
 * them in page order and returns how many it added. */
const HEADING_GAP_WORDS = 3;
function restoredHeadings(stream: Stream, pieces: Piece[], readElements: Element[], title: string | null): number {
  const shown = pieces.filter((p) => !p.hidden);
  if (shown.length < 2) return 0;
  let container: Element | null = stream.nodes[shown[0].start].parentElement;
  for (const piece of shown) {
    const live = stream.nodes[piece.start].parentElement;
    while (container !== null && live !== null && !container.contains(live)) container = container.parentElement;
  }
  if (container === null || container === document.body || container === document.documentElement) return 0;
  const covered = (start: number, end: number) => pieces.some((p) => p.start < end && start < p.end);
  // The page's first visible h1 is its title, which the header finder reads as the headline.
  const titleHeading = [...document.body.querySelectorAll("h1")].find((h) => visible(h));
  const candidates: [Piece, Element][] = [];
  for (const heading of container.querySelectorAll("h1, h2, h3, h4, h5, h6")) {
    if (heading === titleHeading || !visible(heading) || besideArticle(heading)) continue;
    const span = spanOf(stream, heading);
    if (span === null || covered(span[0], span[1])) continue;
    const text = collapse(stream.text.slice(span[0], span[1]));
    const linked = [...heading.querySelectorAll("a[href]")].reduce((n, a) => n + words(collapse(a.textContent ?? "")), 0);
    if (linked >= 0.8 * words(text) || (title !== null && similar(text, title))) continue;
    candidates.push([{ start: span[0], end: span[1], role: "body", text, restored: true }, heading]);
  }
  // Visible words in [from, to) that no candidate heading holds.
  const gapWords = (from: number, to: number) => {
    let n = 0;
    let inWord = false;
    for (let i = from; i < to; i++) {
      if (candidates.some(([c]) => c.start <= i && i < c.end) || !visible(stream.nodes[i].parentElement)) continue;
      const space = stream.text[i] === " ";
      if (!space && !inWord) n++;
      inWord = !space;
    }
    return n;
  };
  const added = candidates.filter(([c]) => {
    const next = shown.find((p) => p.start >= c.end);
    return next !== undefined && gapWords(c.end, next.start) <= HEADING_GAP_WORDS;
  });
  if (added.length === 0) return 0;
  const pairs: [Piece, Element][] = pieces.map((p, i) => [p, readElements[i]]);
  pairs.push(...added);
  pairs.sort((a, b) => a[0].start - b[0].start);
  pieces.splice(0, pieces.length, ...pairs.map((pair) => pair[0]));
  readElements.splice(0, readElements.length, ...pairs.map((pair) => pair[1]));
  return added.length;
}

// --- Alignment. ----------------------------------------------------------------------------

/** Where each needle starts in the text (-1 when it isn't placed): of all the places each
 * needle occurs, the in-order, non-overlapping choice that covers the most text. Taking each
 * needle's first occurrence after the last one instead lets a short or repeated needle that
 * also occurs far down the page drag every needle after it past its own place. */
function align(needles: string[], text: string): number[] {
  const MAX_OCCURRENCES = 64;
  const size = text.length + 2;
  // A Fenwick tree over end positions holding the best chain ending at or before each.
  const best = new Float64Array(size);
  const bestAt = new Int32Array(size).fill(-1);
  const insert = (end: number, score: number, candidate: number) => {
    for (let i = end + 1; i < size; i += i & -i) {
      if (score > best[i]) {
        best[i] = score;
        bestAt[i] = candidate;
      }
    }
  };
  const before = (start: number): [number, number] => {
    let score = 0;
    let candidate = -1;
    for (let i = start + 1; i > 0; i -= i & -i) {
      if (best[i] > score) {
        score = best[i];
        candidate = bestAt[i];
      }
    }
    return [score, candidate];
  };
  const candidates: { needle: number; start: number; end: number; score: number; previous: number }[] = [];
  needles.forEach((needle, n) => {
    const own: (typeof candidates)[number][] = [];
    for (let at = text.indexOf(needle); at >= 0 && own.length < MAX_OCCURRENCES; at = text.indexOf(needle, at + 1)) {
      const [score, previous] = before(at);
      own.push({ needle: n, start: at, end: at + needle.length, score: score + needle.length, previous });
    }
    // Inserted only after all are scored, so a chain never holds one needle twice.
    for (const candidate of own) {
      candidates.push(candidate);
      insert(candidate.end, candidate.score, candidates.length - 1);
    }
  });
  const starts = needles.map(() => -1);
  let at = -1;
  for (let i = 0; i < candidates.length; i++) if (at < 0 || candidates[i].score > candidates[at].score) at = i;
  for (; at >= 0; at = candidates[at].previous) starts[candidates[at].needle] = candidates[at].start;
  return starts;
}

// --- The header finder. --------------------------------------------------------------------

const MONTH =
  "(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\\.?";
const DATE = new RegExp(
  "(?:(?:Updated|Published|Posted)(?: on)?:?\\s+)?(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\\s+)?" +
    // A day may be a range: "15-18 October 2025", "October 15–18, 2025".
    `(?:${MONTH}\\s+\\d{1,2}(?:st|nd|rd|th)?(?:\\s*[-–]\\s*\\d{1,2})?,?\\s+\\d{4}|\\d{1,2}(?:st|nd|rd|th)?(?:\\s*[-–]\\s*\\d{1,2})?\\s+${MONTH},?\\s+\\d{4}|\\d{4}-\\d{2}-\\d{2}|${MONTH}\\s+\\d{4})`,
  "i",
);

const norm = (text: string) =>
  collapse(text)
    .toLowerCase()
    // Quote marks go, since a site may quote a name in the title and not on the page.
    .replace(/['"‘’“”]/g, "")
    .replace(/[\s.:;,!?]+$/, "");

function similar(a: string, b: string): boolean {
  const x = norm(a);
  const y = norm(b);
  if (x === "" || y === "") return false;
  return x === y || (x.length > 15 && y.startsWith(x)) || (y.length > 15 && x.startsWith(y));
}

/** A site's menu or a table of contents: navigation that isn't a breadcrumb and holds more
 * links than a section nav does. */
const SECTION_NAV_LINKS = 15;
function inMenu(element: Element): boolean {
  const nav = element.closest("nav, [role=navigation]");
  if (nav === null) return false;
  const label = `${names(nav)} ${nav.getAttribute("aria-label") ?? ""}`;
  if (/breadcrumb/i.test(label)) return false;
  return /(^|[-_ ])toc([-_ ]|$)|contents/i.test(label) || nav.querySelectorAll("a").length > SECTION_NAV_LINKS;
}

/** The element's own ancestors, up to three, with it. */
function near(element: Element): Element[] {
  const out: Element[] = [];
  for (let at: Element | null = element; at !== null && out.length < 4 && at !== document.body; at = at.parentElement) {
    out.push(at);
  }
  return out;
}

/** The stream span of an element's text. */
function spanOf(stream: Stream, element: Element): [number, number] | null {
  let first = -1;
  let end = -1;
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode() as Text | null; node !== null; node = walker.nextNode() as Text | null) {
    for (const index of stream.indexes.get(node) ?? []) {
      if (index < 0 || stream.text[index] === " ") continue;
      if (first < 0) first = index;
      end = index + 1;
    }
  }
  return first < 0 ? null : [first, end];
}

interface Unit {
  start: number;
  end: number;
  element: Element;
}

const CONTROL = "button, [role=button], select, input";
/** A control's label, which a byline box can hold besides the name. */
const CONTROL_TEXT = /^(share|save|follow|print|listen|bookmark|subscribe|show more)\b/i;
/** How surely a unit of text near the headline is a byline: 2 when it starts "By", or it or its
 * parent is named as an author, or it is mostly the byline Readability found; 1 when only an
 * element further out is (a byline box holding share buttons as well); 0 when nothing says so. */
function bylineStrength(stream: Stream, unit: Unit, byline: string | null): number {
  const text = stream.text.slice(unit.start, unit.end);
  if (text.length > 160 || CONTROL_TEXT.test(text)) return 0;
  const author = (e: Element) => NAMED.byline.test(names(e)) || e.matches("[rel=author], [itemprop=author]");
  const own = [unit.element, unit.element.parentElement].filter((e): e is Element => e !== null);
  if (
    /^by(\s|:|$)/i.test(text) ||
    own.some(author) ||
    unit.element.querySelector("[rel=author], [itemprop=author]") !== null ||
    (byline !== null && byline.length < 80 && text.includes(byline) && byline.length >= 0.5 * text.length)
  ) {
    return 2;
  }
  return near(unit.element).some(author) ? 1 : 0;
}

/** The byline's extent: the outermost author-named element around the unit (up to four levels)
 * that holds no date, control or more than 160 characters, so "By" and the name in elements of
 * their own, or a name and the writer's job, are read as one byline. It starts before the unit
 * only to take in a "By". */
function bylineBox(stream: Stream, unit: Unit, shown: Shown): [number, number] | null {
  let box: [number, number] | null = null;
  for (const e of near(unit.element)) {
    if (!(NAMED.byline.test(names(e)) || e.matches("[rel=author], [itemprop=author]"))) continue;
    if (e.querySelector(`time, ${CONTROL}`) !== null || e.closest(CONTROL) !== null) continue;
    const span = spanOf(stream, e);
    if (span === null || span[1] - span[0] > 160 || DATE.test(stream.text.slice(span[0], span[1]))) continue;
    if (span[0] <= unit.start && span[1] >= unit.end) box = span;
  }
  if (box !== null && box[0] < unit.start && !/^by:?$/i.test(shown(box[0], unit.start))) box = [unit.start, box[1]];
  return box;
}

/** The header items in a unit of text near the headline: a byline, a date, or both. A byline
 * needs at least minStrength (see bylineStrength). */
/** The shown text between two stream offsets, a space between lines. */
type Shown = (start: number, end: number) => string;

function bylineAndDate(stream: Stream, unit: Unit, byline: string | null, minStrength: number, shown: Shown): Piece[] {
  const text = stream.text.slice(unit.start, unit.end);
  if (text.length > 160) return [];
  const out: Piece[] = [];
  let date: [number, number] | null = null;
  const time = unit.element.closest("time") ?? unit.element.querySelector("time");
  if (time !== null) {
    const span = spanOf(stream, time);
    if (span !== null && span[0] >= unit.start && span[1] <= unit.end) date = span;
  }
  if (date === null) {
    const match = DATE.exec(text);
    if (match !== null) date = [unit.start + match.index, unit.start + match.index + match[0].length];
  }
  if (bylineStrength(stream, unit, byline) >= minStrength && minStrength > 0) {
    // The byline is its box, or else the unit without its date, trimmed of separators.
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
    if (/[\p{L}]/u.test(stream.text.slice(start, end))) {
      out.push({ start, end, role: "byline", text: shown(start, end) });
    }
  }
  if (date !== null) out.push({ start: date[0], end: date[1], role: "date", text: stream.text.slice(date[0], date[1]) });
  return out;
}

function findHeader(
  stream: Stream,
  lines: Line[],
  body: Piece[],
  meta: { title?: string | null; byline?: string | null; excerpt?: string | null; publishedTime?: string | null },
): { header: Piece[]; unplaced: Item[] } {
  const header: Piece[] = [];
  const unplaced: Item[] = [];
  const kept = body.filter((p) => p.rule === undefined && !p.hidden);
  if (kept.length === 0) return { header, unplaced };
  const textOf = (line: Line) => stream.text.slice(line.start, line.end);
  const shown: Shown = (start, end) =>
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
  const titled = title === "" ? -1 : kept.slice(0, 4).findIndex((piece) => similar(piece.text, title));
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
  if (headline < 0) {
    for (let i = bodyLine - 1; i >= Math.max(0, bodyLine - 60); i--) {
      if (lines[i].element.closest("h1") !== null) {
        headline = i;
        break;
      }
    }
  }
  // Or the body's first piece, when it is an h1 (a page whose title names only the site).
  if (headline < 0 && stream.nodes[kept[0].start].parentElement?.closest("h1") != null) {
    kept[0].role = "headline";
    headlineIsPiece = true;
    firstBody = 1;
    headline = bodyLine;
  }
  if (headline >= 0 && !headlineIsPiece) {
    const line = lines[headline];
    header.push({ start: line.start, end: line.end, role: "headline", text: textOf(line) });
  }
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
      (line.element.closest("a") !== null || near(line.element).some((e) => NAMED.kicker.test(names(e))))
    ) {
      header.push({ start: line.start, end: line.end, role: "section", text });
    }
  }
  // Between the headline and the body: the standfirst, the byline and the date. Readability
  // sometimes starts its body with them, so its first few pieces are looked at too.
  if (firstBody < kept.length) bodyLine = lineAt(kept[firstBody].start);
  // The header ends at the first piece of real prose, so header lines Readability dropped among
  // header pieces it kept (a byline between its standfirst and its date) are looked at too.
  const prose = kept.slice(firstBody, firstBody + 4).find((piece) => words(piece.text) >= 20);
  const headerEnd = prose === undefined ? bodyLine : Math.max(bodyLine, lineAt(prose.start));
  const units: Unit[] = [];
  const from = headline >= 0 ? headline + 1 : Math.max(0, bodyLine - 15);
  for (let i = from; i < headerEnd && i < from + 15; i++) {
    const line = lines[i];
    if (line.element.closest("figure, figcaption, nav") !== null) continue;
    // A line a kept piece holds whole is looked at as that piece.
    if (i >= bodyLine && kept.some((piece) => piece.start <= line.start && piece.end >= line.end)) continue;
    units.push(line);
  }
  // Readability sometimes keeps only the end of the body's first line ("on 28 July" from "By Jane
  // Doe on 28 July"), so that line is looked at whole too.
  if (firstBody < kept.length && bodyLine < lines.length && lines[bodyLine].start < kept[firstBody].start && headline < bodyLine) {
    units.push(lines[bodyLine]);
  }
  // The pieces Readability kept around the headline: any before it (a date above it, say) and
  // the first few after it.
  const leading = [...kept.slice(0, firstBody).filter((piece) => piece.role !== "headline"), ...kept.slice(firstBody, firstBody + 4)];
  let standfirst = false;
  const has = (role: Role) =>
    header.some((p) => p.role === role) || body.some((p) => p.role === role && (p.rule === undefined || p.rule === "header"));
  const consider = (unit: Unit, piece: Piece | null, afterHeadline: boolean, first = false) => {
    const text = stream.text.slice(unit.start, unit.end);
    // A piece the header items found already hold is read as them.
    if (piece !== null) {
      const held = header.reduce((sum, p) => sum + Math.max(0, Math.min(p.end, unit.end) - Math.max(p.start, unit.start)), 0);
      if (held > 0 && held >= 0.6 * (unit.end - unit.start)) {
        piece.rule = "header";
        return;
      }
    }
    // One byline and one date: the first found wins.
    const found = bylineAndDate(stream, unit, meta.byline ?? null, minStrength, shown).filter((p) => !has(p.role));
    // A body piece is taken as header only when the header items are most of it, so a
    // paragraph that mentions a date stays a paragraph.
    const covered = found.reduce((sum, p) => sum + p.end - p.start, 0);
    if (found.length > 0 && (piece === null || covered >= 0.6 * (unit.end - unit.start))) {
      if (piece !== null) {
        // A body piece that is all byline and date becomes them.
        piece.role = found[0].role;
        if (found.length === 1 && found[0].start === unit.start && found[0].end === unit.end) return;
        piece.rule = "header";
      }
      header.push(...found);
      return;
    }
    // A short sentence on the line right after the headline is a standfirst too.
    const dek = first && words(text) >= 3 && words(text) <= 40 && /[.!?]["”’)]?$/.test(text);
    if (
      !standfirst &&
      text.length <= 400 &&
      (dek ||
        (words(text) >= 6 &&
          (near(unit.element).some((e) => NAMED.standfirst.test(names(e))) ||
            (meta.excerpt != null && meta.excerpt.length > 30 && similar(text.slice(0, 60), meta.excerpt.slice(0, 60))) ||
            (piece === null && afterHeadline && unit.element.closest("h2") !== null))))
    ) {
      standfirst = true;
      if (piece !== null) piece.role = "standfirst";
      else header.push({ start: unit.start, end: unit.end, role: "standfirst", text });
    }
  };
  // A unit that is surely a byline wins over one that is only inside a byline box.
  const minStrength = units.some((unit) => bylineStrength(stream, unit, meta.byline ?? null) === 2) ? 2 : 1;
  units.forEach((unit, i) => consider(unit, null, i < 3, headline >= 0 && unit === lines[headline + 1]));
  for (const piece of leading) {
    const live = stream.nodes[piece.start].parentElement;
    if (live !== null) consider({ start: piece.start, end: piece.end, element: live }, piece, false, headline >= 0 && lineAt(piece.start) === headline + 1);
  }
  // Some sites put the byline and date above the headline.
  for (let i = headline - 1; i >= Math.max(0, headline - 4) && (!has("byline") || !has("date")); i--) {
    const line = lines[i];
    if (line.element.closest("figure, figcaption, nav") !== null) continue;
    if (header.some((p) => p.start === line.start)) continue;
    header.push(...bylineAndDate(stream, line, meta.byline ?? null, 1, shown).filter((p) => !has(p.role)));
  }
  // A byline Readability took from elsewhere on the page is read where it stands when the line
  // says "By" (an interview's "By Chloé Lula" at its end); a bare name in an author box after the
  // article is read with the header instead.
  if (!has("byline") && meta.byline != null && headline >= 0) {
    const want = collapse(meta.byline).toLowerCase();
    // Only inside the article: up to three lines past its last read piece, so a related
    // article's card further down isn't taken for it.
    const last = lineAt(kept[kept.length - 1].start);
    for (const line of lines.slice(headline + 1, last + 4)) {
      const text = textOf(line);
      if (/^by:?\s+/i.test(text) && text.replace(/^by:?\s+/i, "").toLowerCase() === want) {
        header.push({ start: line.start, end: line.end, role: "byline", text: textOf(line) });
        break;
      }
    }
  }
  if (!has("byline") && meta.byline != null && /\p{L}/u.test(meta.byline)) {
    unplaced.push({ role: "byline", text: collapse(meta.byline) });
  }
  if (!has("date") && meta.publishedTime != null) {
    const date = new Date(meta.publishedTime);
    if (!Number.isNaN(date.getTime())) {
      unplaced.push({
        role: "date",
        text: date.toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric", timeZone: "UTC" }),
      });
    }
  }
  return { header, unplaced };
}

// ---------------------------------------------------------------------------------------------

export function run(): Result {
  const started = performance.now();
  const stream = buildStream();
  const lines = findLines(stream);
  const visibleWords = lines.reduce((sum, line) => sum + words(stream.text.slice(line.start, line.end)), 0);
  const empty = (noArticle: string, meta: Result["meta"] = {}): Result => ({
    stream: { length: stream.text.length, hash: hash(stream.text) },
    meta,
    noArticle,
    pieces: [],
    unplaced: [],
    read: [],
    sentences: [],
    lines: lines.map((line) => [line.start, line.end]),
    misses: [],
    rangeMismatches: 0,
    rangesWithSilentText: 0,
    ruleCounts: {},
    continued: 0,
    restored: 0,
    words: { visible: visibleWords, read: 0, body: 0 },
    ms: performance.now() - started,
  });

  const blocked = blockPage(visibleWords, lines.map((line) => stream.text.slice(line.start, line.end)).join(" "));
  if (blocked !== null) return empty(blocked);

  let article: ReturnType<Readability<Element>["parse"]> = null;
  try {
    const clone = document.cloneNode(true) as Document;
    // Each clone element carries its place in the page, so a piece Readability has cut into can
    // be found on the live page again.
    let n = 0;
    for (const element of clone.getElementsByTagName("*")) element.setAttribute(ORIGIN, String(n++));
    article = new Readability<Element>(clone, { serializer: (element) => element as Element }).parse();
  } catch (error) {
    return empty(`Readability failed: ${error}`);
  }
  if (article?.content == null) return empty("Readability found no article");
  const meta = {
    title: article.title,
    byline: article.byline,
    excerpt: article.excerpt,
    publishedTime: article.publishedTime,
    siteName: article.siteName,
    lang: article.lang,
  };

  // Each of Readability's pieces, found in the visible text by the best in-order fit, or failing
  // that in the text the page doesn't show, between its placed neighbours.
  const shownText = visibleText(stream);
  const found = readabilityPieces(article.content);
  const fit = align(
    found.map((f) => f.text),
    shownText.text,
  );
  const spans: ([number, number] | null)[] = fit.map((at, i) =>
    at < 0 ? null : [shownText.map[at], shownText.map[at + found[i].text.length - 1] + 1],
  );
  const hiddenAt = new Set<number>();
  for (let i = 0; i < found.length; i++) {
    if (spans[i] !== null) continue;
    const after = spans.slice(0, i).findLast((s) => s !== null)?.[1] ?? 0;
    const before = spans.slice(i + 1).find((s) => s !== null)?.[0] ?? stream.text.length;
    const at = stream.text.indexOf(found[i].text, after);
    if (at >= 0 && at + found[i].text.length <= before) {
      spans[i] = [at, at + found[i].text.length];
      hiddenAt.add(i);
    }
  }
  // A piece that is still unplaced because Readability removed something inside it (Wikipedia's
  // pronunciation sits in a span whose class says "comment") is read as the whole of its element
  // on the live page, when that element shows the piece's words in order between its placed
  // neighbours.
  const recovered = new Map<number, string>();
  const liveElements = document.getElementsByTagName("*");
  for (let i = 0; i < found.length; i++) {
    if (spans[i] !== null) continue;
    const element = found[i].element;
    const origin = element.getAttribute(ORIGIN);
    if (origin === null || found.some((f, j) => j !== i && f.element === element)) continue;
    const live = liveElements[Number(origin)];
    // Not around math, whose rendered copy and hidden screen-reader copy would both be read.
    if (live === undefined || live.querySelector(MATH) !== null) continue;
    const span = visible(live) ? spanOf(stream, live) : null;
    if (span === null) continue;
    const after = spans.slice(0, i).findLast((s) => s !== null)?.[1] ?? 0;
    const before = spans.slice(i + 1).find((s) => s !== null)?.[0] ?? stream.text.length;
    if (span[0] < after || span[1] > before) continue;
    const text = collapse(
      shownText.map
        .map((at, k) => (at >= span[0] && at < span[1] ? shownText.text[k] : ""))
        .join(""),
    );
    if (!inOrder(tokens(found[i].text), tokens(text))) continue;
    spans[i] = span;
    recovered.set(i, text);
  }
  const pieces: Piece[] = [];
  const misses: string[] = [];
  const readElements: Element[] = [];
  for (let i = 0; i < found.length; i++) {
    const needle = recovered.get(i) ?? found[i].text;
    const span = spans[i];
    if (span === null) {
      misses.push(needle.length > 120 ? `${needle.slice(0, 120)}…` : needle);
      continue;
    }
    const [start, end] = span;
    const hidden = hiddenAt.has(i);
    const piece: Piece = { start, end, role: "body", text: needle };
    if (hidden) piece.hidden = true;
    if (collapse(stream.text.slice(start, end)) !== needle) piece.spansHidden = true;
    if (found[i].element.closest("pre") !== null) piece.code = true;
    if (found[i].element.closest("table") !== null) piece.table = true;
    pieces.push(piece);
    readElements.push(found[i].element);
  }

  // When what Readability chose holds no prose (arXiv's table of subjects and citations, with the
  // abstract in a blockquote it doesn't score), the page's description is read where the page
  // shows it, in place of that choice.
  const excerpt = collapse(meta.excerpt ?? "");
  const describedAt = excerpt === "" ? -1 : shownText.text.indexOf(excerpt);
  if (!pieces.some((p) => !p.hidden && isProse(p)) && describedAt >= 0 && isProse({ start: 0, end: 0, role: "body", text: excerpt })) {
    const start = shownText.map[describedAt];
    const end = shownText.map[describedAt + excerpt.length - 1] + 1;
    pieces.splice(0, pieces.length, { start, end, role: "body", text: excerpt });
    readElements.splice(0, readElements.length, stream.nodes[start].parentElement ?? document.body);
  }
  const continued = continuedBody(stream, pieces, readElements);
  const restored = restoredHeadings(stream, pieces, readElements, meta.title ?? null);

  // The skip rules, judged on the live page's elements between the piece and the container
  // that holds every piece.
  const lives = pieces.map((p) => stream.nodes[p.start].parentElement ?? document.body);
  let container: Element | null = lives[0] ?? null;
  for (const live of lives) while (container !== null && !container.contains(live)) container = container.parentElement;
  pieces.forEach((piece, i) => {
    const live = lives[i];
    const chain: Element[] = [];
    const stop = container !== null && container.contains(live) && container !== live ? container : document.body;
    for (let at: Element | null = live; at !== null && at !== stop; at = at.parentElement) chain.push(at);
    const rule = RULES.find((r) => r.skips({ live, chain, read: readElements[i], text: piece.text }));
    if (rule !== undefined) piece.rule = rule.name;
  });

  skipSections(pieces, lives, container);

  const { header, unplaced } = findHeader(stream, lines, pieces, meta);
  // A section label is found, so it isn't taken for the headline, but it isn't read: it is the
  // site's filing, not the article.
  for (const piece of [...header, ...pieces]) if (piece.role === "section" && piece.rule === undefined) piece.rule = "section label";
  const ruleCounts: Record<string, number> = {};
  for (const piece of [...pieces, ...header]) if (piece.rule !== undefined) ruleCounts[piece.rule] = (ruleCounts[piece.rule] ?? 0) + 1;
  const all = [...pieces, ...header].sort((a, b) => a.start - b.start);

  // A placed piece's range must hold exactly the stream text it claims. A `<style>` inside the
  // article (Wikipedia's citations have them) puts its rules in the range's toString(), though
  // nothing of it shows; those are counted apart, and checked without the rules.
  let rangeMismatches = 0;
  let rangesWithSilentText = 0;
  for (const piece of all) {
    const range = rangeOf(stream, piece.start, piece.end);
    const expected = collapse(stream.text.slice(piece.start, piece.end));
    if (collapse(range.toString()) === expected) continue;
    const contents = range.cloneContents();
    for (const silent of contents.querySelectorAll("script, style, noscript, template")) silent.remove();
    if (collapse(contents.textContent ?? "") === expected) rangesWithSilentText++;
    else rangeMismatches++;
  }

  const readPieces = all.filter((p) => p.rule === undefined && !p.hidden);
  const bodyWords = readPieces.filter((p) => p.role === "body").reduce((sum, p) => sum + words(p.text), 0);
  const noArticle = withheldByGate(bodyWords) ?? (bodyWords < MIN_ARTICLE_WORDS ? `the body has ${bodyWords} words` : null);
  const read = noArticle !== null ? [] : readOrder(
    readPieces.map((p) => {
      const item: Item = { role: p.role, text: p.text, at: [p.start, p.end] };
      if (p.code) item.code = true;
      return item;
    }),
    unplaced,
  );
  const sentences: Result["sentences"] = [];
  const located = locateSentences(read.map((item) => ({ text: item.text, nodes: [] })));
  for (const s of located) sentences.push({ text: s.text, item: s.block, code: read[s.block].code === true });
  const result: Result = {
    stream: { length: stream.text.length, hash: hash(stream.text) },
    meta,
    noArticle,
    pieces: all,
    unplaced,
    read,
    sentences,
    lines: lines.map((line) => [line.start, line.end]),
    misses,
    rangeMismatches,
    rangesWithSilentText,
    ruleCounts,
    continued,
    restored,
    words: { visible: visibleWords, read: read.reduce((sum, item) => sum + words(item.text), 0), body: bodyWords },
    ms: 0,
  };
  result.ms = Math.round(performance.now() - started);
  return result;
}

/** The page's visible lines with their text, for probing the header finder. */
function lineTexts(): { at: number; text: string; names: string }[] {
  const stream = buildStream();
  return findLines(stream).map((line) => ({
    at: line.start,
    end: line.end,
    text: stream.text.slice(line.start, line.end),
    names: `${line.element.tagName.toLowerCase()} ${names(line.element)}`.slice(0, 80),
    link: line.element.closest("a") !== null,
    kicker: near(line.element).some((e) => NAMED.kicker.test(names(e))),
    upper: getComputedStyle(line.element).textTransform === "uppercase",
    header: line.element.closest("header")?.querySelector("h1") ? "header with h1" : line.element.closest("header") ? "header" : "",
  }));
}

(window as unknown as { __extract: object }).__extract = { run, lineTexts };
