// The page's text as one stream: every text node in the body outside script, style, noscript
// and template, in document order, with runs of whitespace collapsed to one space. Indexes
// count UTF-16 units. The stream depends only on the DOM, not on styles, so the review page
// rebuilds exactly the stream the offline run indexed, whatever style sheets it loads.

export interface Stream {
  text: string;
  // The text node and offset behind each index.
  nodes: Text[];
  offsets: number[];
  // For each text node, the stream index of each of its characters (-1 where collapsed).
  indexes: Map<Text, Int32Array>;
}

const SILENT = "script, style, noscript, template";

export function buildStream(root: Element = document.body): Stream {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) =>
      node.parentElement?.closest(SILENT) != null ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT,
  });
  const chars: string[] = [];
  const nodes: Text[] = [];
  const offsets: number[] = [];
  const indexes = new Map<Text, Int32Array>();
  let lastSpace = false;
  for (let node = walker.nextNode() as Text | null; node !== null; node = walker.nextNode() as Text | null) {
    const data = node.data;
    const own = new Int32Array(data.length).fill(-1);
    for (let i = 0; i < data.length; i++) {
      const space = /\s/.test(data[i]);
      if (space && lastSpace) continue;
      own[i] = chars.length;
      chars.push(space ? " " : data[i]);
      nodes.push(node);
      offsets.push(i);
      lastSpace = space;
    }
    indexes.set(node, own);
  }
  return { text: chars.join(""), nodes, offsets, indexes };
}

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

export const collapse = (text: string): string => text.replace(/\s+/g, " ").trim();
