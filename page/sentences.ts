// Splits the article's blocks into sentences, and finds where each sentence is on the page.

import type { Block } from "./extract";

/** A sentence and where it is: its block, and its offsets in the block's text. */
export interface Located {
  text: string;
  block: number;
  start: number;
  end: number;
}

// Titles that come before a name, so a sentence break just after one is a false break.
const TITLE = /\b(?:Mr|Mrs|Ms|Mx|Dr|Prof|Rev|Gen|Col|Capt|Lt|Sgt|Gov|Sen|Rep)\.$/;
// Line breaks, which the segmenter takes as sentence ends even mid-sentence.
const LINE_BREAKS = /[\n\r\v\f\u0085\u2028\u2029]/g;
// A sentence must have a letter or a digit to be read.
const READABLE = /[\p{L}\p{N}]/u;
// The rest of a citation the segmenter cut inside its brackets: "2]" or "3][4]".
const CUT_CITATION = /^[^\]\s]{1,9}\](?:\[[^\]\s]{1,9}\])*/;

const segmenter = new Intl.Segmenter("en", { granularity: "sentence" });

/** Where each sentence in the text starts and ends. Line breaks are segmented as spaces,
 * one character for one so the offsets hold, and a break just after a title is joined. A
 * citation just after a full stop is cut inside its brackets ("chemistry.[" and "2] She"), so
 * the rest of its brackets go with the sentence they follow. */
function sentenceSpans(text: string): [number, number][] {
  const spans: [number, number][] = [];
  let joinNext = false;
  for (const { segment, index } of segmenter.segment(text.replace(LINE_BREAKS, " "))) {
    const last = spans.at(-1);
    if (joinNext && last !== undefined) last[1] = index + segment.length;
    else spans.push([index, index + segment.length]);
    joinNext = TITLE.test(segment.trimEnd());
  }
  for (const [k, span] of spans.entries()) {
    const next = spans[k + 1];
    if (next === undefined || !text.slice(span[0], span[1]).endsWith("[")) continue;
    const rest = CUT_CITATION.exec(text.slice(next[0], next[1]));
    if (rest === null) continue;
    span[1] = next[0] + rest[0].length;
    next[0] = span[1];
  }
  return spans;
}

export function locateSentences(blocks: Block[]): Located[] {
  const sentences: Located[] = [];
  blocks.forEach((block, index) => {
    for (const [from, to] of sentenceSpans(block.text)) {
      const raw = block.text.slice(from, to);
      const text = raw.trim();
      if (!READABLE.test(text)) continue;
      const start = from + raw.length - raw.trimStart().length;
      sentences.push({ text, block: index, start, end: start + text.length });
    }
  });
  return sentences;
}

/** The sentence's range on the page, from its first character to the end of its last, or
 * undefined when its block isn't on the page. */
export function rangeOf(blocks: Block[], sentence: Located): Range | undefined {
  const { nodes, offsets } = blocks[sentence.block];
  if (nodes.length === 0) return undefined;
  const range = document.createRange();
  range.setStart(nodes[sentence.start], offsets[sentence.start]);
  range.setEnd(nodes[sentence.end - 1], offsets[sentence.end - 1] + 1);
  return range;
}
