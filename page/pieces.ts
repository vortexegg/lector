// A piece of the page's text the extractor may read, and the tests on text and elements that
// its steps share.

/** A piece of text: its span [start, end) in the page's text stream, and its text. A hidden
 * piece is found only in text the page doesn't show: it holds its place among the others but
 * isn't read. A piece a rule skips names the rule. */
export interface Piece {
  start: number;
  end: number;
  text: string;
  /** The element its text came from: in Readability's copy of the page, or on the page. */
  source: Element;
  hidden?: boolean;
  rule?: string;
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
