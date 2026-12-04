// The page's text as one stream: every text node in the body outside script, style, noscript
// and template, in document order, with each run of whitespace collapsed to one space. Indexes
// count UTF-16 units, as JavaScript strings do. The visible text is the same stream with what
// the page doesn't show left out, and it is where the article's text is looked for.

export interface Stream {
  text: string;
  /** The text node and offset behind each index. */
  nodes: Text[];
  offsets: number[];
  /** For each text node, the index of each of its characters (-1 where it was collapsed). */
  indexes: Map<Text, Int32Array>;
}

/** The stream's visible characters, whitespace collapsed again, and the stream index of each. */
export interface Shown {
  text: string;
  map: number[];
}

const SILENT = "script, style, noscript, template";

export const collapse = (text: string): string => text.replace(/\s+/g, " ").trim();

export function buildStream(root: Element): Stream {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) =>
      node.parentElement?.closest(SILENT) != null
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT,
  });
  const chars: string[] = [];
  const nodes: Text[] = [];
  const offsets: number[] = [];
  const indexes = new Map<Text, Int32Array>();
  let lastSpace = false;
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    const text = node as Text;
    const own = new Int32Array(text.data.length).fill(-1);
    for (let i = 0; i < text.data.length; i++) {
      const space = /\s/.test(text.data[i]);
      if (space && lastSpace) continue;
      own[i] = chars.length;
      chars.push(space ? " " : text.data[i]);
      nodes.push(text);
      offsets.push(i);
      lastSpace = space;
    }
    indexes.set(text, own);
  }
  return { text: chars.join(""), nodes, offsets, indexes };
}

/** Whether an element shows, remembered for the life of the answer. A `display: contents`
 * element has no box of its own, so the element that holds it is asked instead. */
export function visibility(): (element: Element | null) => boolean {
  const known = new Map<Element, boolean>();
  return (element) => {
    if (element === null) return false;
    let shows = known.get(element);
    if (shows !== undefined) return shows;
    let at: Element | null = element;
    while (at !== null && getComputedStyle(at).display === "contents") at = at.parentElement;
    shows = at?.checkVisibility({ visibilityProperty: true }) ?? false;
    known.set(element, shows);
    return shows;
  };
}

export function visibleText(stream: Stream, visible: (element: Element | null) => boolean): Shown {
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

/** The stream span [start, end) of an element's text, without its outer spaces, or null when
 * it holds none. */
export function spanOf(stream: Stream, element: Element): [number, number] | null {
  let first = -1;
  let end = -1;
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    for (const index of stream.indexes.get(node as Text) ?? []) {
      if (index < 0 || stream.text[index] === " ") continue;
      if (first < 0) first = index;
      end = index + 1;
    }
  }
  return first < 0 ? null : [first, end];
}

// --- Added for the prototype's review view, which rebuilds the stream and paints ranges. ---

/** FNV-1a over the text's UTF-16 units, so two runs can tell they built the same stream. */
export function hash(text: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return (h >>> 0).toString(16).padStart(8, "0");
}

/** A range over stream indexes [start, end). */
export function rangeOf(stream: Stream, start: number, end: number): Range {
  const range = document.createRange();
  range.setStart(stream.nodes[start], stream.offsets[start]);
  range.setEnd(stream.nodes[end - 1], stream.offsets[end - 1] + 1);
  return range;
}
