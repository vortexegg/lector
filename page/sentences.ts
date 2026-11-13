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

const segmenter = new Intl.Segmenter("en", { granularity: "sentence" });

/** Where each sentence in the text starts and ends. Line breaks are segmented as spaces,
 * one character for one so the offsets hold, and a break just after a title is joined. */
function sentenceSpans(text: string): [number, number][] {
  const spans: [number, number][] = [];
  let joinNext = false;
  for (const { segment, index } of segmenter.segment(text.replace(LINE_BREAKS, " "))) {
    const last = spans.at(-1);
    if (joinNext && last !== undefined) last[1] = index + segment.length;
    else spans.push([index, index + segment.length]);
    joinNext = TITLE.test(segment.trimEnd());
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

/** The text node and offset where a block's text offset falls. An end offset that falls
 * where one node meets the next stays in the earlier node, so a range ends where its text
 * does rather than at the start of whatever follows. */
function position(block: Block, offset: number, isEnd: boolean): [Text, number] {
  for (let index = block.nodes.length - 1; index >= 0; index--) {
    const { node, start } = block.nodes[index];
    if (isEnd ? start < offset : start <= offset) {
      return [node, Math.min(offset - start, node.data.length)];
    }
  }
  return [block.nodes[0].node, 0];
}

/** The sentence's range on the page. */
export function rangeOf(blocks: Block[], sentence: Located): Range {
  const block = blocks[sentence.block];
  const range = document.createRange();
  range.setStart(...position(block, sentence.start, false));
  range.setEnd(...position(block, sentence.end, true));
  return range;
}
