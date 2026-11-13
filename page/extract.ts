// Finds the article in the live DOM: the blocks its text is read from, and the text nodes
// behind each block's text.

/** A block's text, and where each of its text nodes starts in it. */
export interface Block {
  text: string;
  nodes: { node: Text; start: number }[];
}

// The blocks text is read from, and what disqualifies one (by ancestor, or by an
// ancestor's class or id).
const BLOCKS = "h1, h2, h3, h4, h5, h6, p, li, blockquote, dd";
const SKIPPED =
  "nav, aside, footer, form, button, figure, script, style, noscript, [aria-hidden=true], [hidden]";
const SKIPPED_NAMES =
  /(comment|related|share|social|newsletter|promo|subscribe|cookie|consent|banner|advert|sidebar|byline-share|paywall)/i;
// Text inside these is never read: footnote markers, button labels, scripts and styles.
const UNREAD = "script, style, noscript, sup, button";
// A root with less paragraph text than this loses to the densest parent of paragraphs.
const MIN_ROOT_TEXT = 500;

function paragraphText(element: Element): number {
  let total = 0;
  for (const p of element.querySelectorAll("p")) total += (p.textContent ?? "").trim().length;
  return total;
}

/** The element holding the article: the article or main element with the most paragraph
 * text, or failing that the element that directly holds the most paragraph text. */
function findRoot(): Element {
  let best: Element | null = null;
  let bestText = 0;
  for (const candidate of document.querySelectorAll("article, [role=main], main")) {
    const text = paragraphText(candidate);
    if (text > bestText) {
      best = candidate;
      bestText = text;
    }
  }
  if (best !== null && bestText >= MIN_ROOT_TEXT) return best;
  const byParent = new Map<Element, number>();
  for (const p of document.querySelectorAll("p")) {
    const parent = p.parentElement;
    if (parent !== null) {
      byParent.set(parent, (byParent.get(parent) ?? 0) + (p.textContent ?? "").trim().length);
    }
  }
  let dense: Element | null = null;
  let denseText = 0;
  for (const [element, text] of byParent) {
    if (text > denseText) {
      dense = element;
      denseText = text;
    }
  }
  return dense ?? document.body;
}

function visible(element: Element): boolean {
  if (element.getClientRects().length === 0) return false;
  const style = getComputedStyle(element);
  return style.visibility !== "hidden" && style.display !== "none";
}

function skipped(element: Element, root: Element): boolean {
  for (
    let at: Element | null = element;
    at !== null && at !== root.parentElement;
    at = at.parentElement
  ) {
    if (at.matches(SKIPPED)) return true;
    const names = `${typeof at.className === "string" ? at.className : ""} ${at.id}`;
    if (at !== root && SKIPPED_NAMES.test(names)) return true;
  }
  return false;
}

function readBlock(element: Element): Block {
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) =>
      node.parentElement === null || node.parentElement.closest(UNREAD) !== null
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT,
  });
  const nodes: Block["nodes"] = [];
  let text = "";
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    nodes.push({ node: node as Text, start: text.length });
    text += (node as Text).data;
  }
  return { text, nodes };
}

/** The blocks to read, in page order: visible leaf blocks under the root, outside
 * anything skipped, led by the page's first visible h1 when the root has none. */
function findBlocks(): Element[] {
  const root = findRoot();
  const blocks = [...root.querySelectorAll(BLOCKS)].filter(
    (element) =>
      element.querySelector(BLOCKS) === null &&
      visible(element) &&
      !skipped(element, root) &&
      (element.textContent ?? "").trim().length > 1,
  );
  if (!blocks.some((element) => element.tagName === "H1")) {
    const heading = [...document.querySelectorAll("h1")].find(visible);
    if (heading !== undefined && !root.contains(heading)) blocks.unshift(heading);
  }
  return blocks;
}

/** The article's blocks, in page order. */
export function extract(): Block[] {
  return findBlocks().map(readBlock);
}
