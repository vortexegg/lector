// The current sentence is drawn through the CSS Custom Highlight API, styled from an
// adopted style sheet, so neither touches the page's DOM. It's one Highlight for the
// script's life, emptied and refilled: Safari repaints a highlight when its ranges change,
// but not when its registry entry is replaced or deleted.

const HIGHLIGHT = "lector-sentence";

/** The sentence highlight on the page. */
export interface SentenceHighlight {
  /** Empties the highlight, then shows this range in it, if there is one. */
  show(range: Range | undefined): void;
  /** Takes the highlight and its style sheet off the page. */
  remove(): void;
}

/** Adds the highlight and its style sheet to the page, empty. */
export function createHighlight(): SentenceHighlight {
  const style = new CSSStyleSheet();
  style.replaceSync(`::highlight(${HIGHLIGHT}) { background-color: rgba(255, 214, 10, 0.3); }`);
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, style];
  const current = new Highlight();
  CSS.highlights.set(HIGHLIGHT, current);
  return {
    show(range) {
      current.clear();
      if (range !== undefined) current.add(range);
    },
    remove() {
      // Emptied first, so Safari repaints the sentence it last showed.
      current.clear();
      CSS.highlights.delete(HIGHLIGHT);
      document.adoptedStyleSheets = document.adoptedStyleSheets.filter((sheet) => sheet !== style);
    },
  };
}
