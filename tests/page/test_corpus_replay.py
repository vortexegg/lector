"""Every capture under data/corpus/ replays offline, and reading it leaves the page as it was,
with each sentence's range showing exactly its text, and nothing shown for a sentence that
isn't on the page. Skipped when there are no captures:
data/ is gitignored, so a fresh checkout has none."""

from pathlib import Path

import pytest
from corpus import captures, load, replay
from playwright.sync_api import Page
from test_page_script import init, inject

CAPTURED = captures()

# The text each sentence's highlight shows, whitespace collapsed, leaving out what never shows
# however a range runs: scripts, styles, noscript and templates. Wikipedia keeps a <style>
# inside its article.
SHOWN = """count => {
    const highlight = CSS.highlights.get("lector-sentence");
    const shown = [];
    for (let cur = 0; cur < count; cur++) {
        window.__lector.tick({ cur });
        shown.push([...highlight].map((range) => {
            const copy = range.cloneContents();
            for (const silent of copy.querySelectorAll("script, style, noscript, template")) {
                silent.remove();
            }
            return copy.textContent.replace(/\\s+/g, " ").trim();
        }).join(" "));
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
