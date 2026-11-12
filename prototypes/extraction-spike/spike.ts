// Throwaway spike code: capture formats (S1) and Readability mapped to live nodes (S2).
import { Readability } from "@mozilla/readability";

const BLOCKS = "h1, h2, h3, h4, h5, h6, p, li, blockquote, dd";

function visible(element: Element): boolean {
  if (element.getClientRects().length === 0) return false;
  const style = getComputedStyle(element);
  return style.visibility !== "hidden" && style.display !== "none";
}

/** The page as HTML. "marked" stamps elements invisible on the live page and hides them by
 * rule, so a replay without the page's own CSS sees the same visibility. */
function capture(mode: "plain" | "marked" | "marked-noscript-only"): string {
  if (mode === "plain") return `<!doctype html>${document.documentElement.outerHTML}`;
  const copy = document.documentElement.cloneNode(true) as Element;
  const live = [document.documentElement, ...document.documentElement.querySelectorAll("*")];
  const copies = [copy, ...copy.querySelectorAll("*")];
  if (live.length !== copies.length) throw new Error("clone differs");
  let hidden = 0;
  live.forEach((element, index) => {
    // Only elements that render can be judged; head and its children never do.
    if (element.closest("head") !== null || element === document.documentElement) return;
    // Record what the cascade computed, not whether it has boxes: a `display: contents`
    // wrapper has none, yet its children show.
    const computed = getComputedStyle(element);
    if (computed.display === "none") {
      copies[index].setAttribute("data-lector-hidden", "display");
      hidden++;
    } else if (computed.visibility === "hidden") {
      copies[index].setAttribute("data-lector-hidden", "visibility");
      hidden++;
    } else if (computed.visibility === "visible") {
      copies[index].setAttribute("data-lector-shown", "");
    }
  });
  for (const script of copy.querySelectorAll("script")) script.remove();
  if (mode === "marked-noscript-only") return `<!doctype html>${copy.outerHTML}`;
  const style = document.createElement("style");
  style.textContent =
    "[data-lector-hidden=display] { display: none !important; }" +
    " [data-lector-hidden=visibility] { visibility: hidden !important; }" +
    " [data-lector-shown] { visibility: visible !important; }";
  (copy.querySelector("head") ?? copy).append(style);
  return `<!doctype html>${copy.outerHTML}<!-- hidden: ${hidden} -->`;
}

/** Readability's article, mapped back to the live page's leaf blocks. */
function readability(): {
  ok: boolean;
  blocks: string[];
  rawWords: number;
  mappedWords: number;
  ms: number;
} {
  const started = performance.now();
  const live = [...document.querySelectorAll("*")];
  const doc = document.cloneNode(true) as Document;
  doc.querySelectorAll("*").forEach((element, index) => {
    element.setAttribute("data-lector-i", String(index));
  });
  const article = new Readability<Element>(doc, { serializer: (element) => element as Element }).parse();
  if (article === null || article.content === undefined || article.content === null) {
    return { ok: false, blocks: [], rawWords: 0, mappedWords: 0, ms: performance.now() - started };
  }
  const kept = new Set<Element>();
  for (const element of article.content.querySelectorAll("[data-lector-i]")) {
    const original = live[Number(element.getAttribute("data-lector-i"))];
    if (original !== undefined) kept.add(original);
  }
  const blocks = [...document.querySelectorAll(BLOCKS)]
    .filter((element) => kept.has(element) && element.querySelector(BLOCKS) === null && visible(element))
    .map((element) => (element.textContent ?? "").replace(/\s+/g, " ").trim())
    .filter((text) => text.length > 1);
  const words = (text: string) => text.split(/\s+/).filter(Boolean).length;
  return {
    ok: true,
    blocks,
    rawWords: words(article.textContent ?? ""),
    mappedWords: blocks.reduce((sum, block) => sum + words(block), 0),
    ms: performance.now() - started,
  };
}

/** Which leaf blocks are visible, in document order. */
function blockVisibility(): boolean[] {
  return [...document.querySelectorAll(BLOCKS)]
    .filter((element) => element.querySelector(BLOCKS) === null)
    .map(visible);
}

/** The live page's text, whitespace collapsed, with the text node and offset behind each
 * character of it. */
function liveText(): { text: string; at: [Text, number][] } {
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) =>
      node.parentElement?.closest("script, style, noscript, template") != null
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT,
  });
  let text = "";
  const at: [Text, number][] = [];
  for (let node = walker.nextNode() as Text | null; node !== null; node = walker.nextNode() as Text | null) {
    for (let i = 0; i < node.data.length; i++) {
      const ch = /\s/.test(node.data[i]) ? " " : node.data[i];
      if (ch === " " && text.endsWith(" ")) continue;
      text += ch;
      at.push([node, i]);
    }
  }
  return { text, at };
}

/** Readability's paragraphs, found in order in the live page's text and made into ranges. */
function readabilityAligned(): {
  ok: boolean;
  blocks: number;
  found: number;
  words: number;
  foundWords: number;
  rangesMatch: number;
  missed: string[];
  texts?: string[];
  ms: number;
} {
  const started = performance.now();
  const doc = document.cloneNode(true) as Document;
  const article = new Readability<Element>(doc, { serializer: (element) => element as Element }).parse();
  const empty = { ok: false, blocks: 0, found: 0, words: 0, foundWords: 0, rangesMatch: 0, missed: [], ms: 0 };
  if (article?.content == null) return empty;
  const leaves = [...article.content.querySelectorAll(`${BLOCKS}, pre, td, figcaption`)].filter(
    (element) => element.querySelector(`${BLOCKS}, pre, td, figcaption`) === null,
  );
  const texts = leaves
    .map((element) => (element.textContent ?? "").replace(/\s+/g, " ").trim())
    .filter((text) => text.length > 1);
  const live = liveText();
  const words = (text: string) => text.split(" ").filter(Boolean).length;
  let cursor = 0;
  let found = 0;
  let foundWords = 0;
  let rangesMatch = 0;
  const missed: string[] = [];
  for (const text of texts) {
    const index = live.text.indexOf(text, cursor);
    if (index < 0) {
      missed.push(text.slice(0, 80));
      continue;
    }
    found++;
    foundWords += words(text);
    cursor = index + text.length;
    const range = document.createRange();
    const [startNode, startOffset] = live.at[index];
    const [endNode, endOffset] = live.at[index + text.length - 1];
    range.setStart(startNode, startOffset);
    range.setEnd(endNode, endOffset + 1);
    if (range.toString().replace(/\s+/g, " ").trim() === text) rangesMatch++;
  }
  return {
    ok: true,
    blocks: texts.length,
    found,
    words: texts.reduce((sum, text) => sum + words(text), 0),
    foundWords,
    rangesMatch,
    missed: missed.slice(0, 8),
    texts,
    ms: performance.now() - started,
  };
}

const INLINE = new Set(["inline", "inline-block", "inline-flex", "inline-grid", "contents", "ruby"]);

/** Every visible line of text on the page, marked by which candidates read it:
 * H today's extractor, R Readability, X the hybrid (Readability without captions, led by
 * whatever today's extractor reads before Readability's first paragraph). */
function compare(heuristic: string[]): {
  meta: Record<string, unknown>;
  lines: { text: string; words: number; h: boolean; r: boolean; x: boolean; caption: boolean }[];
  located: { h: string; r: string };
} {
  // The text stream, as liveText builds it, plus the line each character belongs to.
  const blockOf = new Map<Element, Element>();
  const blockAncestor = (element: Element): Element => {
    let found = blockOf.get(element);
    if (found !== undefined) return found;
    let at: Element | null = element;
    while (at !== null && at !== document.body && INLINE.has(getComputedStyle(at).display)) {
      at = at.parentElement;
    }
    found = at ?? document.body;
    blockOf.set(element, found);
    return found;
  };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
    acceptNode: (node) =>
      node.nodeType === Node.ELEMENT_NODE && (node as Element).matches("script, style, noscript, template")
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT,
  });
  let text = "";
  const lineAt: number[] = [];
  const lineVisible: boolean[] = [];
  let line = -1;
  let lastBlock: Element | null = null;
  let breakPending = true;
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    if (node.nodeType !== Node.TEXT_NODE) {
      if ((node as Element).tagName === "BR") breakPending = true;
      continue;
    }
    const data = (node as Text).data;
    if (data.trim() === "") {
      if (!text.endsWith(" ") && text !== "") {
        text += " ";
        lineAt.push(line);
      }
      continue;
    }
    const parent = (node as Text).parentElement;
    if (parent === null) continue;
    const block = blockAncestor(parent);
    if (breakPending || block !== lastBlock) {
      line++;
      lineVisible.push(visible(parent));
      breakPending = false;
      lastBlock = block;
    }
    for (const ch of data) {
      const c = /\s/.test(ch) ? " " : ch;
      if (c === " " && text.endsWith(" ")) continue;
      text += c;
      lineAt.push(line);
    }
  }
  const lineCount = line + 1;
  const marks = { h: new Uint8Array(text.length), r: new Uint8Array(text.length), cap: new Uint8Array(text.length) };
  const locate = (pieces: string[], mark: Uint8Array, flags?: boolean[], flagMark?: Uint8Array) => {
    let cursor = 0;
    let found = 0;
    pieces.forEach((piece, i) => {
      const needle = piece.replace(/\s+/g, " ").trim();
      if (needle === "") return;
      const index = text.indexOf(needle, cursor);
      if (index < 0) return;
      found++;
      mark.fill(1, index, index + needle.length);
      if (flags?.[i] && flagMark) flagMark.fill(1, index, index + needle.length);
      cursor = index + needle.length;
    });
    return `${found}/${pieces.length}`;
  };
  const locatedH = locate(heuristic, marks.h);
  // Readability's leaf paragraphs, each flagged when it sits in a figure or caption.
  const doc = document.cloneNode(true) as Document;
  const article = new Readability<Element>(doc, { serializer: (element) => element as Element }).parse();
  const leafSelector = `${BLOCKS}, pre, td, th, figcaption`;
  const leaves = article?.content
    ? [...article.content.querySelectorAll(leafSelector)].filter((e) => e.querySelector(leafSelector) === null)
    : [];
  const rTexts = leaves.map((e) => e.textContent ?? "");
  const rCaption = leaves.map((e) => e.closest("figure, figcaption, picture") !== null);
  const locatedR = locate(rTexts, marks.r, rCaption, marks.cap);
  const firstR = marks.r.indexOf(1);
  // One pass: each line's characters, and how many of them each candidate reads.
  const before = firstR < 0 ? 0 : firstR;
  const linesText: string[] = Array.from({ length: lineCount }, () => "");
  const total = new Uint32Array(lineCount);
  const hitH = new Uint32Array(lineCount);
  const hitR = new Uint32Array(lineCount);
  const hitCap = new Uint32Array(lineCount);
  const hitHead = new Uint32Array(lineCount);
  for (let i = 0; i < text.length; i++) {
    const l = lineAt[i];
    if (l < 0) continue;
    linesText[l] += text[i];
    if (text[i] === " ") continue;
    total[l]++;
    if (marks.h[i]) hitH[l]++;
    if (marks.r[i]) hitR[l]++;
    if (marks.cap[i]) hitCap[l]++;
    if (marks.h[i] && i < before) hitHead[l]++;
  }
  const lines = [];
  for (let l = 0; l < lineCount; l++) {
    if (!lineVisible[l] || total[l] === 0) continue;
    const t = linesText[l].trim();
    const half = total[l] / 2;
    const h = hitH[l] > half;
    const r = hitR[l] > half;
    const caption = hitCap[l] > half;
    const x = (r && !caption) || hitHead[l] > half;
    lines.push({ text: t, words: t.split(" ").length, h, r, x, caption });
  }
  return {
    meta: {
      title: article?.title,
      byline: article?.byline,
      excerpt: article?.excerpt,
      published: article?.publishedTime,
      site: article?.siteName,
    },
    lines,
    located: { h: locatedH, r: locatedR },
  };
}

(window as unknown as { __spike: object }).__spike = {
  compare,
  capture,
  readability,
  readabilityAligned,
  blockVisibility,
};
