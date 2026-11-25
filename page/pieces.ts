// A piece of the page's text the extractor may read, and the tests on text and elements that
// its steps share.

import { collapse } from "./stream";

/** What a piece is to the listener. A section label is found so it isn't taken for the
 * headline, but it isn't read. */
export type Role = "section" | "headline" | "standfirst" | "byline" | "date" | "body";

/** A piece of text: its span [start, end) in the page's text stream, and its text. A hidden
 * piece is found only in text the page doesn't show: it holds its place among the others but
 * isn't read. A piece a rule skips names the rule. */
export interface Piece {
  start: number;
  end: number;
  text: string;
  role: Role;
  /** The element its text came from: in Readability's copy of the page, or on the page. */
  source: Element;
  hidden?: boolean;
  rule?: string;
}

/** What is read, in order. A placed item has its span in the text stream; one without is read
 * with nothing on the page to highlight, such as a byline that is only in the page's
 * metadata. */
export interface Item {
  role: Role;
  text: string;
  at?: [number, number];
}

// Prose is a run of at least this many words that ends a sentence.
export const PROSE_WORDS = 12;
// Names of related links, recommendations and lists of what's popular.
export const RELATED =
  /related|recommend|more-?from|most-?(read|viewed|popular)|read-?next|trending|you-?may-?like/i;

export const words = (text: string): number =>
  text.split(" ").filter((word) => /[\p{L}\p{N}]/u.test(word)).length;

export function names(element: Element): string {
  return `${element.getAttribute("class") ?? ""} ${element.id}`;
}

/** At least PROSE_WORDS words with a sentence ending in them, which a name, an address or a
 * link's title lacks. A citation mark at the end doesn't count. */
export function isProse(text: string): boolean {
  const bare = text.replace(/(\[\d+\])+$/, "");
  return (
    words(bare) >= PROSE_WORDS &&
    (/[.!?]["”’)]?$/.test(bare) || /[a-z][.!?]["”’)]? [A-Z]/.test(bare))
  );
}

/** Whether two lines of text say the same, or one starts the other, ignoring case, quote marks
 * and closing punctuation. */
export function similar(a: string, b: string): boolean {
  const norm = (text: string) =>
    collapse(text)
      .toLowerCase()
      .replace(/['"‘’“”]/g, "")
      .replace(/[\s.:;,!?]+$/, "");
  const x = norm(a);
  const y = norm(b);
  if (x === "" || y === "") return false;
  return x === y || (x.length > 15 && y.startsWith(x)) || (y.length > 15 && x.startsWith(y));
}
