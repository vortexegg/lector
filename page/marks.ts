// What only the page can tell about a sentence's text, for what is spoken: which characters are
// a footnote marker, and where two of the page's boxes meet with nothing between them in its
// text ("40" in one box and "trees" in the next read as "40trees").

import type { Block } from "./extract";
import { collapse } from "./stream";

// Elements that hold a footnote or citation marker: a superscript, a link to a note, or a box
// named for one.
const MARKER =
  'sup, a[href*="#fn"], a[href*="#footnote"], a[href*="#_edn"], a[href*="#_ftn"], ' +
  'a[href*="#cite_note"], a[href*="#note"], [class*="footnote"], [class*="fn-ref"]';
// A marker's whole text is short: numbers ("5", "1,2", "3–5"), or one letter or sign, either
// perhaps in brackets. A superscript "th" or a footnote's own paragraph isn't one.
const MARKER_TEXT = /^\[?[\d,–\- ]{1,9}\]?$|^\[?[a-z*†‡]\]?$/i;

/** The [start, end) offsets in the sentence block.text[start, end) of each footnote marker. */
export function marksOf(block: Block, start: number, end: number): [number, number][] {
  const marks: [number, number][] = [];
  const known = new Map<Element, boolean>();
  for (let i = start; i < end; i++) {
    const element = block.nodes[i]?.parentElement;
    if (element == null) continue;
    let marker = known.get(element);
    if (marker === undefined) {
      const holder = element.closest(MARKER);
      marker = holder !== null && MARKER_TEXT.test(collapse(holder.textContent ?? ""));
      known.set(element, marker);
    }
    if (!marker) continue;
    const last = marks.at(-1);
    if (last !== undefined && last[1] === i - start) last[1]++;
    else marks.push([i - start, i - start + 1]);
  }
  return marks;
}

/** The offsets in the sentence block.text[start, end) where two boxes meet with no space. */
export function breaksOf(block: Block, start: number, end: number): number[] {
  const breaks: number[] = [];
  const boxes = new Map<Element, Element>();
  const boxOf = (element: Element): Element => {
    let box = boxes.get(element);
    if (box === undefined) {
      box = layoutBox(element);
      boxes.set(element, box);
    }
    return box;
  };
  for (let i = start + 1; i < end; i++) {
    const before = block.nodes[i - 1]?.parentElement;
    const after = block.nodes[i]?.parentElement;
    if (before == null || after == null || before === after) continue;
    if (block.text[i - 1] === " " || block.text[i] === " ") continue;
    if (boxOf(before) !== boxOf(after)) breaks.push(i - start);
  }
  return breaks;
}

/** The box an element's text is laid out in: the nearest element that isn't inline, or an
 * item of a flex or grid box, which is a box of its own whatever its display. An element
 * with `display: contents` has no box. */
function layoutBox(element: Element): Element {
  for (let at: Element | null = element; at !== null; at = at.parentElement) {
    const display = getComputedStyle(at).display;
    if (display === "contents") continue;
    if (!display.startsWith("inline")) return at;
    const parent = at.parentElement;
    if (parent !== null && /flex|grid/.test(getComputedStyle(parent).display)) return at;
  }
  return document.body;
}
