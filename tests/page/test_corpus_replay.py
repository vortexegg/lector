"""Every capture under data/corpus/ replays offline, and reading it leaves the page as it was,
with each sentence's range showing exactly its text, and nothing shown for a sentence that
isn't on the page. Skipped when there are no captures:
data/ is gitignored, so a fresh checkout has none."""

from pathlib import Path

import pytest
from corpus import captures, load, replay
from playwright.sync_api import Page
from test_page_script import init, inject, open_fixture

CAPTURED = captures()

# The text each sentence's highlight shows, whitespace collapsed: the text in its range that the
# page shows, by the test the page script uses (`checkVisibility`, looking through
# `display: contents`). Text the page hides is never painted however a range runs over it: a
# <style> Wikipedia keeps inside its article, a superscript a page's script hides, a
# screen-reader-only label inside a byline.
SHOWN = """count => {
    const shows = (element) => {
        let at = element;
        while (at !== null && getComputedStyle(at).display === "contents") at = at.parentElement;
        return at !== null && at.checkVisibility({ visibilityProperty: true });
    };
    const textOf = (range) => {
        const root = range.commonAncestorContainer;
        const nodes = [];
        if (root.nodeType === Node.TEXT_NODE) nodes.push(root);
        else {
            const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
            for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
                if (range.intersectsNode(node)) nodes.push(node);
            }
        }
        return nodes
            .filter((node) => shows(node.parentElement))
            .map((node) => {
                const start = node === range.startContainer ? range.startOffset : 0;
                const end = node === range.endContainer ? range.endOffset : node.length;
                return node.data.slice(start, end);
            })
            .join("");
    };
    const highlight = CSS.highlights.get("lector-sentence");
    const shown = [];
    for (let cur = 0; cur < count; cur++) {
        window.__lector.tick({ cur });
        const texts = [...highlight].map((range) => textOf(range).replace(/\\s+/g, " ").trim());
        shown.push(texts.join(" "));
    }
    return shown;
}"""


@pytest.mark.skipif(not CAPTURED, reason="no captures in data/corpus")
@pytest.mark.parametrize("directory", CAPTURED, ids=[path.name for path in CAPTURED])
def test_reading_a_capture_leaves_it_as_it_was_and_highlights_each_sentence(
    page: Page, directory: Path
) -> None:
    capture = load(directory)
    replay(page, capture.url, capture.html)
    before = page.evaluate("document.documentElement.outerHTML")
    inject(page)
    sentences = init(page)["sentences"]
    expected = ["" if sentence.get("unplaced") else sentence["t"] for sentence in sentences]
    shown = page.evaluate(SHOWN, len(sentences))
    assert page.evaluate("document.documentElement.outerHTML") == before
    assert [(t, s) for t, s in zip(expected, shown, strict=True) if t != s] == []


def test_a_highlight_shows_its_sentence_when_the_page_hides_text_inside_it(page: Page) -> None:
    """The author line holds a superscript the page hides, which the sentence leaves out and
    its range runs over."""
    open_fixture(page, "byline.html")
    inject(page)
    sentences = init(page)["sentences"]
    assert sentences[1]["t"] == "Mina Okafor · Orchards desk"
    assert page.evaluate(SHOWN, len(sentences)) == [sentence["t"] for sentence in sentences]
