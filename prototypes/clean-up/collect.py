"""Collects every sentence the real page script reads on every capture, replayed offline, with
a little context from the page: whether it's code, the column heading of a table cell, and any
<sup> text inside it. Writes data/clean-up/sentences.json.

    uv run python prototypes/clean-up/collect.py      # from the repo root; uv rebuilds the script
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from corpus import captures, load, replay  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from lector.safari import page_script  # noqa: E402

OUT = ROOT / "data" / "clean-up"

CONTEXT = """
() => {
  const collapse = (s) => s.replace(/\\s+/g, " ").trim();
  const answer = window.__lector.init({ token: "clean-up" });
  return answer.sentences.map((sentence, i) => {
    const out = { t: sentence.t, p: sentence.p, unplaced: !!sentence.unplaced };
    if (sentence.unplaced) return out;
    window.__lector.tick({ cur: i });
    const highlight = CSS.highlights.get("lector-sentence");
    const range = highlight && [...highlight][0];
    if (!range) return out;
    const node = range.startContainer;
    const element = node.nodeType === 1 ? node : node.parentElement;
    out.code = !!element.closest("pre, code");
    const cell = element.closest("td, th");
    if (cell) {
      const table = cell.closest("table");
      const head = table.tHead?.rows[0] ?? ([...table.rows[0].cells].every((c) => c.tagName === "TH") ? table.rows[0] : null);
      out.table = true;
      if (head && cell.parentElement !== head && head.cells[cell.cellIndex]) {
        out.heading = collapse(head.cells[cell.cellIndex].textContent);
      }
    }
    const sups = [...range.cloneContents().querySelectorAll("sup")].map((s) => collapse(s.textContent));
    if (sups.length) out.sup = sups;
    // Walk the range's text, collapsing whitespace as the sentence text is, and note where a
    // footnote marker's characters are and where two boxes meet with nothing between them.
    let text = "", pending = false, lastBox = null;
    const marks = [], joins = [];
    const root = range.commonAncestorContainer.nodeType === 1 ? range.commonAncestorContainer : range.commonAncestorContainer.parentElement;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (!range.intersectsNode(n) || n.parentElement.closest("script, style, noscript, template")) continue;
      const from = n === range.startContainer ? range.startOffset : 0;
      const to = n === range.endContainer ? range.endOffset : n.data.length;
      const slice = n.data.slice(from, to);
      if (!slice) continue;
      const nodeBox = box(n.parentElement);
      const holder = n.parentElement.closest(MARKER);
      const marker = holder && /^\\[?[\\d,–\\- ]{1,9}\\]?$|^\\[?[a-z*†‡]\\]?$/i.test(collapse(holder.textContent));
      let first = true;
      for (const ch of slice) {
        if (/\\s/.test(ch)) { pending = text.length > 0; continue; }
        if (pending) { text += " "; pending = false; }
        else if (first && lastBox && nodeBox !== lastBox && text.length) joins.push(text.length);
        first = false;
        if (marker) {
          const last = marks[marks.length - 1];
          if (last && last[1] === text.length) last[1] += ch.length; else marks.push([text.length, text.length + ch.length]);
        }
        text += ch;
      }
      lastBox = nodeBox;
    }
    if (text !== sentence.t) out.walkDiffers = true;
    if (marks.length) out.marks = marks;
    if (joins.length) out.joins = joins;
    return out;
  });
}
"""

# Elements that hold a footnote or citation marker: a superscript, a link to a note, or a box
# named for one.
MARKER = (
    'sup, a[href*="#fn"], a[href*="#footnote"], a[href*="#_edn"], a[href*="#_ftn"], '
    'a[href*="#cite_note"], a[href*="#note"], [class*="footnote"], [class*="fn-ref"]'
)

BOX = """
const MARKER = %s;
// The box an element's text is laid out in: the nearest ancestor that isn't inline, or an
// item of a flex or grid box, which is a box of its own whatever its display.
function box(el) {
  for (; el; el = el.parentElement) {
    if (!getComputedStyle(el).display.startsWith("inline")) return el;
    const parent = el.parentElement && getComputedStyle(el.parentElement).display;
    if (parent && /flex|grid/.test(parent)) return el;
  }
  return document.body;
}
""" % json.dumps(MARKER)

CONTEXT = CONTEXT.replace("() => {", "() => {\n" + BOX, 1)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pages = []
    with sync_playwright() as playwright:
        browser = playwright.webkit.launch()
        for directory in captures():
            capture = load(directory)
            # A context per page: one reused for many loads fails in streaks.
            context = browser.new_context()
            page = context.new_page()
            try:
                replay(page, capture.url, capture.html)
                page.evaluate("script => (0, eval)(script)", page_script())
                sentences = page.evaluate(CONTEXT)
            finally:
                context.close()
            meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
            pages.append({"id": capture.id, "url": capture.url, "title": meta["title"], "sentences": sentences})
            print(f"{capture.id}: {len(sentences)} sentences", flush=True)
        browser.close()
    (OUT / "sentences.json").write_text(json.dumps(pages, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{sum(len(p['sentences']) for p in pages)} sentences on {len(pages)} pages")


if __name__ == "__main__":
    main()
