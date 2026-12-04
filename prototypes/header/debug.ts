// The prototype's debug export: runs the page script's own finder (the copy in ./page) on the
// replayed capture and answers, as the review view's result, every piece with the rule that
// skipped it, the page's metadata, what each metadata claim does on the page, and the
// measurements the flags rank pages by. It adds nothing to the page's DOM.

import { type Analysis, analyse } from "./page/extract";
import { findLines } from "./page/header";
import { type Item, similar, words } from "./page/pieces";
import { buildStream, collapse, hash, rangeOf, visibility, visibleText } from "./page/stream";

type Role = Item["role"];

interface Claim {
  /** What the metadata says it is. */
  kind: "author" | "date" | "title" | "site";
  value: string;
  /** Where the metadata says it: "json-ld", "meta author", "readability"... */
  source: string;
  /** A short line of the visible text that shows it, if one does. */
  line: string | null;
  /** The role the page script reads that line as; null when it reads none of it. */
  readAs: Role | null;
}

const MONTHS = [
  "january", "february", "march", "april", "may", "june",
  "july", "august", "september", "october", "november", "december",
];

/** A person's name, or a date, can appear in a line this short (a byline), not in a paragraph. */
const SHORT_LINE = 120;

function textOf(node: Element | null): string {
  return collapse(node?.textContent ?? "");
}

function namesIn(value: unknown): string[] {
  if (typeof value === "string") return [value];
  if (Array.isArray(value)) return value.flatMap(namesIn);
  if (value !== null && typeof value === "object") {
    const record = value as Record<string, unknown>;
    return namesIn(record.name);
  }
  return [];
}

interface JsonLd {
  headline: string[];
  author: string[];
  date: string[];
  publisher: string[];
}

/** What the page's JSON-LD says, from every object in it at any depth. */
function jsonLd(): JsonLd {
  const found: JsonLd = { headline: [], author: [], date: [], publisher: [] };
  const visit = (value: unknown): void => {
    if (Array.isArray(value)) return value.forEach(visit);
    if (value === null || typeof value !== "object") return;
    const record = value as Record<string, unknown>;
    if ("headline" in record) found.headline.push(...namesIn(record.headline));
    if ("author" in record) found.author.push(...namesIn(record.author));
    if ("creator" in record) found.author.push(...namesIn(record.creator));
    if ("datePublished" in record) found.date.push(...namesIn(record.datePublished));
    if ("publisher" in record) found.publisher.push(...namesIn(record.publisher));
    for (const child of Object.values(record)) visit(child);
  };
  for (const script of document.querySelectorAll('script[type="application/ld+json"]')) {
    try {
      visit(JSON.parse(script.textContent ?? ""));
    } catch {
      // A page's JSON-LD can be broken; it is read as it was.
    }
  }
  for (const key of Object.keys(found) as (keyof JsonLd)[]) {
    found[key] = [...new Set(found[key].map(collapse).filter((v) => v !== ""))];
  }
  return found;
}

const TAGS: [string, string][] = [
  ['meta[name="author" i]', "meta author"],
  ['meta[property="article:author"]', "meta article:author"],
  ['meta[name="parsely-author"]', "meta parsely-author"],
  ['meta[name="dc.creator" i]', "meta dc.creator"],
  ['meta[name="sailthru.author"]', "meta sailthru.author"],
  ['meta[property="article:published_time"]', "meta article:published_time"],
  ['meta[name="date" i]', "meta date"],
  ['meta[name="pubdate" i]', "meta pubdate"],
  ['meta[itemprop="datePublished"]', "meta datePublished"],
  ['meta[property="og:title"]', "meta og:title"],
  ['meta[name="twitter:title"]', "meta twitter:title"],
  ['meta[property="og:site_name"]', "meta og:site_name"],
];

function metaTags(): { source: string; value: string }[] {
  const out: { source: string; value: string }[] = [];
  for (const [selector, source] of TAGS) {
    for (const tag of document.querySelectorAll(selector)) {
      const value = collapse(tag.getAttribute("content") ?? "");
      if (value !== "") out.push({ source, value });
    }
  }
  const title = collapse(document.title);
  if (title !== "") out.push({ source: "title element", value: title });
  return out;
}

/** Whether the line shows this date, in the ways pages write one: "Nov 12, 2026",
 * "12 November 2026", "Thu 12 Nov 2026", "2026-11-12". The day may differ by one from the
 * metadata's, which is in UTC. */
function showsDate(line: string, date: Date): boolean {
  const lower = line.toLowerCase();
  const year = date.getUTCFullYear();
  if (!lower.includes(String(year))) return false;
  const month = date.getUTCMonth();
  const day = date.getUTCDate();
  if (lower.includes(`${year}-${String(month + 1).padStart(2, "0")}-`)) return true;
  const named = MONTHS[month];
  if (!lower.includes(named) && !new RegExp(`\\b${named.slice(0, 3)}\\b`).test(lower)) return false;
  return [day - 1, day, day + 1].some((d) => new RegExp(`(^|[^\\d])${d}([^\\d]|$)`).test(lower));
}

/** What the page script finds on a page where it finds no article: nothing is read. */
function nothing(): Analysis {
  const stream = buildStream(document.body);
  const visible = visibility();
  return {
    stream,
    shown: visibleText(stream, visible),
    visible,
    lines: findLines(stream, visible),
    pieces: [],
    unplaced: [],
    items: [],
    misses: [],
    article: {},
  };
}

export function run() {
  const started = performance.now();
  const analysed = analyse();
  const found = analysed ?? nothing();
  const { stream, shown, lines, pieces, unplaced, items, misses, article } = found;
  const text = (line: { start: number; end: number }) => stream.text.slice(line.start, line.end);
  const read = pieces.filter((piece) => piece.rule === undefined && !piece.hidden);

  /** The role a stream index is read as, or null when nothing read holds it. */
  const readAs = (index: number): Role | null =>
    read.find((piece) => piece.start <= index && index < piece.end)?.role ?? null;

  const short = lines.filter((line) => line.end - line.start <= SHORT_LINE);
  // `locate` answers where in a line the claim shows, or -1. What the claim is read as is what
  // the script reads at that place, not at the line's start: a line can hold a name that isn't
  // read and a date that is.
  const claim = (kind: Claim["kind"], value: string, source: string, locate: (line: string) => number): Claim => {
    const line = short.find((candidate) => locate(text(candidate)) >= 0);
    if (line === undefined) return { kind, value, source, line: null, readAs: null };
    return { kind, value, source, line: text(line), readAs: readAs(line.start + locate(text(line))) };
  };

  const ld = jsonLd();
  const tags = metaTags();
  const claims: Claim[] = [];
  const authors: [string, string][] = [
    ...ld.author.map((v): [string, string] => [v, "json-ld"]),
    ...(article.byline ? [[article.byline, "readability"] as [string, string]] : []),
    ...tags.filter((t) => /author|creator/.test(t.source)).map((t): [string, string] => [t.value, t.source]),
  ];
  const seen = new Set<string>();
  for (const [value, source] of authors) {
    // A list of names is claimed one by one, and a byline's own "By" is left off.
    for (const name of value.split(/\s*(?:,|;|&|\band\b|\|)\s*/i)) {
      const bare = collapse(name.replace(/^by:?\s+/i, ""));
      if (bare.length < 3 || bare.length > 60 || /^https?:/.test(bare) || !/\p{L}/u.test(bare) || seen.has(bare.toLowerCase())) continue;
      seen.add(bare.toLowerCase());
      claims.push(claim("author", bare, source, (line) => line.toLowerCase().indexOf(bare.toLowerCase())));
    }
  }
  const dates: [string, string][] = [
    ...ld.date.map((v): [string, string] => [v, "json-ld"]),
    ...(article.publishedTime ? [[article.publishedTime, "readability"] as [string, string]] : []),
    ...tags.filter((t) => /published|date|pubdate/.test(t.source)).map((t): [string, string] => [t.value, t.source]),
  ];
  const seenDates = new Set<string>();
  for (const [value, source] of dates) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) continue;
    const key = date.toISOString().slice(0, 10);
    if (seenDates.has(key)) continue;
    seenDates.add(key);
    claims.push(claim("date", value, source, (line) => (showsDate(line, date) ? line.indexOf(String(date.getUTCFullYear())) : -1)));
  }
  const headline = items.find((item) => item.role === "headline");
  const titles: [string, string][] = [
    ...(article.title ? [[article.title, "readability"] as [string, string]] : []),
    ...ld.headline.map((v): [string, string] => [v, "json-ld"]),
    ...tags.filter((t) => /title/.test(t.source)).map((t): [string, string] => [t.value, t.source]),
  ];
  for (const [value, source] of titles) {
    claims.push({ kind: "title", value, source, line: headline?.text ?? null, readAs: headline?.at === undefined ? null : "headline" });
  }
  const sites = [
    ...(article.siteName ? [[article.siteName, "readability"] as [string, string]] : []),
    ...ld.publisher.map((v): [string, string] => [v, "json-ld"]),
    ...tags.filter((t) => /site_name/.test(t.source)).map((t): [string, string] => [t.value, t.source]),
  ];
  for (const [value, source] of sites) claims.push({ kind: "site", value, source, line: null, readAs: null });

  // The headline read, against what the metadata says the page is called.
  const siteNames = [...new Set(sites.map(([v]) => v.toLowerCase()))];
  const headlineText = headline?.text ?? "";
  const titleAgrees =
    headlineText === "" ||
    titles.length === 0 ||
    titles.some(([v]) => similar(v, headlineText) || v.toLowerCase().startsWith(headlineText.toLowerCase()) || headlineText.toLowerCase().startsWith(v.toLowerCase()));
  const headlineIsSite = headlineText !== "" && siteNames.some((name) => similar(name, headlineText));

  // Read text inside a box fixed or stuck to an edge, or a dialog.
  const boxes = [...document.querySelectorAll("[data-lector-position]")].map((element) => {
    const inside = read.filter((piece) => element.contains(stream.nodes[piece.start]));
    const rect = element.getBoundingClientRect();
    return {
      tag: element.localName,
      names: `${element.getAttribute("class") ?? ""} ${element.id}`.trim().slice(0, 70),
      position: element.getAttribute("data-lector-position"),
      width: Math.round(rect.width),
      height: Math.round(rect.height),
      readWords: inside.reduce((sum, piece) => sum + words(piece.text), 0),
      text: textOf(element).slice(0, 80),
    };
  });
  const dialogs = [...document.querySelectorAll('dialog, [role="dialog"], [aria-modal="true"]')].map((element) => ({
    names: `${element.localName} ${element.getAttribute("class") ?? ""}`.trim().slice(0, 70),
    readWords: read.filter((piece) => element.contains(stream.nodes[piece.start])).reduce((sum, piece) => sum + words(piece.text), 0),
  }));

  // Read body text outside the smallest box that holds 80% of the body's words: a sidebar.
  const body = read.filter((piece) => piece.role === "body");
  const bodyWords = body.reduce((sum, piece) => sum + words(piece.text), 0);
  const holders = body.map((piece) => stream.nodes[piece.start].parentElement ?? document.body);
  let container: Element = document.body;
  if (holders.length > 0) {
    // The deepest ancestor of the first holder that holds 80% of the body's words.
    for (let at: Element | null = holders[0]; at !== null; at = at.parentElement) {
      const inside = body.filter((piece) => at?.contains(stream.nodes[piece.start]));
      if (inside.reduce((sum, piece) => sum + words(piece.text), 0) >= 0.8 * bodyWords) {
        container = at;
        break;
      }
    }
  }
  const outside = body.filter((piece) => !container.contains(stream.nodes[piece.start]));
  const outsideWords = outside.reduce((sum, piece) => sum + words(piece.text), 0);

  // A placed piece's range must hold exactly the stream text it claims.
  let rangeMismatches = 0;
  for (const piece of pieces) {
    const expected = collapse(stream.text.slice(piece.start, piece.end));
    const range = rangeOf(stream, piece.start, piece.end);
    if (collapse(range.toString()) === expected) continue;
    const contents = range.cloneContents();
    for (const silent of contents.querySelectorAll("script, style, noscript, template")) silent.remove();
    if (collapse(contents.textContent ?? "") !== expected) rangeMismatches++;
  }

  const ruleCounts: Record<string, number> = {};
  for (const piece of pieces) {
    if (piece.rule !== undefined) ruleCounts[piece.rule] = (ruleCounts[piece.rule] ?? 0) + 1;
  }
  const visibleWords = lines.reduce((sum, line) => sum + words(text(line)), 0);
  return {
    stream: { length: stream.text.length, hash: hash(stream.text) },
    noArticle: analysed === null ? "the page script finds no article" : null,
    pieces: pieces.map((p) => ({
      start: p.start,
      end: p.end,
      role: p.role,
      text: p.text,
      ...(p.rule === undefined ? {} : { rule: p.rule }),
      ...(p.hidden ? { hidden: true } : {}),
    })),
    unplaced,
    read: items,
    lines: lines.map((line) => [line.start, line.end]),
    misses: misses.map((m) => (m.length > 120 ? `${m.slice(0, 120)}…` : m)),
    ruleCounts,
    rangeMismatches,
    words: { visible: visibleWords, read: items.reduce((sum, item) => sum + words(item.text), 0), body: bodyWords },
    metadata: { readability: article, jsonLd: ld, tags, claims },
    headline: { text: headlineText, agreesWithTitle: titleAgrees, isSiteName: headlineIsSite },
    boxes,
    dialogs,
    sidebar: { outsideWords, pieces: outside.length, sample: outside.slice(0, 3).map((p) => p.text.slice(0, 80)) },
    ms: Math.round(performance.now() - started),
  };
}

(window as unknown as { __header: object }).__header = { run };
