# Lector Phase 2 · Slice 4 — Readability in the page script: Implementation Plan

The page script stops finding the article itself and asks Readability: Readability reads a copy of the page, and each piece of text it keeps is found again in what the live page shows, in order, so the highlight still lands on the page. The body steps the design session settled come with it: a paragraph Readability cut into is read from the page, the page's description stands in when Readability chose no prose, a body split over several containers is read whole, and headings Readability dropped are put back. The header finder, the skip rules and the "no article" rule are slice 5's; until it lands, most pages start straight into the body, and captions, reference lists and share boxes are read.

Source of truth for the design is [the spec](../specs/2026-11-12-lector-phase-2-reading-any-article-design.md) §4.1 steps 1–2, §4.2 and §5.1; the slice's scope is the Slice 4 entry in [the index](2026-11-12-lector-phase2-slices.md). The mechanism is the design session's prototype, [prototypes/extraction](../../../prototypes/extraction/README.md) (`stream.ts`, and `align()`, the recovery, `continuedBody` and `restoredHeadings` in `extract.ts`), ported for behaviour rather than structure.

Branch: `phase2-slice4-readability`, off `main` at `8ee8af2`.

## Global constraints

- **Files touched, and only these:** `package.json` and `package-lock.json` (written by `npm install`); `page/stream.ts` and `page/align.ts` (new), `page/extract.ts` (rewritten), `page/sentences.ts`; `tests/page/test_page_script.py`, `tests/page/test_corpus_replay.py` (rewritten), `tests/page/test_corpus_verdicts.py` (new), `tests/test_corpus.py`, `tests/contract/init-answer.json`; seven new fixtures under `tests/page/fixtures/` (`essay.html`, `nested-list.html`, `repeated.html`, `cut.html`, `described.html`, `continued.html`, `headings.html`). Then the agent's docs: this plan, the spec, the slice index, `AGENTS.md`, `README.md`.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in plan order. A file changed in several places (`page/extract.ts` in Tasks 2–5, `tests/page/test_page_script.py` in every task) is one whole-file Write, checked with `cmp` against the scratch-verified copy first; the plan shows its hunks as a diff.
- **Commands that aren't gates ask each time:** `npm install` (Task 1) and the smoke script. **The smoke script runs only when the owner says so at that moment**: the agent's real-Safari runs closed the owner's other Safari windows on 2026-11-12, cause not yet found (slice 8).

## Decisions made before planning

1. **The old `sentences.json` comparison goes** (owner, 2026-11-23, D1-a). Each capture's `sentences.json` records what the first phase's extractor read live, which this slice replaces. The replay test now checks, on every capture, that reading leaves the page as it was and that each sentence's range shows exactly its text, leaving out `script`, `style`, `noscript` and `template` (the design session's deferral to this slice: Wikipedia keeps a `<style>` in its article). The files stay on disk, unread; whether the capture scripts keep writing them goes to the next slice that touches them. **Deviation, found in scratch:** D1-a also named "no network request during `init`". On a replay that check is noise, not a guard: laying the page out, which working out visibility does, makes WebKit fetch the page's own web fonts and lazy images, and a pass that never runs the page script makes exactly the same requests ([the Guardian](https://www.theguardian.com/technology/2026/nov/12/nvidia-ceo-jensen-huang-resigns), [The Conversation](https://theconversation.com/when-a-walmart-closes-what-happens-to-nearby-stores-294847) and [pron.github.io](https://pron.github.io/posts/correctness-and-complexity) for fonts, [brickle-6924](http://127.0.0.1:8765/#brickle-6924) for images, sometimes inside `init`'s window and sometimes not). The request guard is instead a fixture test aimed at the one way the page script could fetch: Readability's copy giving a lazy image its real address.
2. **Slice 4 checks each verdict's body, in order** (owner, D2-a). Every item with role `body` in a verdict whose `article` is true is read, matched as a run of words, not by position ([brickle-11218](http://127.0.0.1:8765/#brickle-11218)'s saved positions include "[edit]"). What else is read isn't checked until slice 5. [brickle-7134](http://127.0.0.1:8765/#brickle-7134), kept as saved, is a strict expected failure.
3. **The reading between slices 4 and 5 is Readability's body** (owner, D3-a): no headline, byline or date on most pages, and the text the skip rules will remove is read meanwhile (about 5,600 words over 22 of the owner's 32 articles, 3,851 of them reference lists).
4. **A sentence's text is the page's text with whitespace collapsed** (owner, D4-a). The contract example loses its newline ("Most of his neighbours sold up long ago."), the line-break test reads "One sentence over two lines.", and a range's text is compared with whitespace collapsed. The close-out amends invariants 3 and 4.
5. **Readability 0.6.0, pinned exactly, under `dependencies`** (agent, research pass 2026-11-22). It is still the latest release (March 2025, Apache-2.0) and ships its own types. It goes under `dependencies` rather than `devDependencies` because it ships inside the bundle, unlike the build tools. Its options stay at their defaults: no element limit and a 500-character threshold took 12 ms per page at the median and 93 ms at most in WebKit.
6. **Pieces are placed by stream position, and a block is what shows of its piece** (agent). Readability's pieces are matched in the visible text, but each piece keeps its span in the whole text stream, as in the prototype, and the block read is the visible characters inside that span. On public-47 ([kottke](https://kottke.org/26/11/0049965-could-a-modern-chess-engi)) this reads "posted 7d ago by Jason Kottke" where the prototype read "posted 7d ago by Jason Kottke · gift link", since " · gift link" is hidden there.
7. **A piece found only in hidden text is placed but not read** (spec §4.1, kept on evidence). A port without it read 11 and 17 extra reference entries on [brickle-11218](http://127.0.0.1:8765/#brickle-11218) and [brickle-7309](http://127.0.0.1:8765/#brickle-7309): placed, a hidden piece bounds its neighbours, so a cut piece can't be recovered across it.
8. **A Readability exception isn't caught** (agent). The prototype turned one into "no article"; in the app it would hide a fault behind the no-article message, so `init` fails as an error instead.
9. **The tick-state example stays `{"cur": 3}`**, and the test that ticks it reads the expected sentence from the init-answer example, so slice 5 changing the article fixture's reading doesn't touch it.

**Found while verifying, proposed home: slice 6.** Readability keeps `<sup>`, which the first phase's extractor dropped, so a footnote marker after a full stop joins two sentences: "The first harvest filled a single crate.1 The second filled nine." is one sentence. It happens in 38 of the corpus's 16,380 sentences, on 4 pages (29 on brickle-3987, [review](http://127.0.0.1:8765/#brickle-3987); also [brickle-601](http://127.0.0.1:8765/#brickle-601), [brickle-12291](http://127.0.0.1:8765/#brickle-12291) and [Noahpinion](https://www.noahpinion.blog/p/there-is-no-indian-question)). The prototype read the same markers, so the verdicts aren't affected, only where sentences split. Slice 6 owns footnote numbers in what Kokoro hears, and is the place to decide whether the page script splits after one. The article fixture's contract example pins the join until then.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `8ee8af2` and run there, task by task in plan order, with each task's tests run red before its code. Each **Expected:** line was observed in that copy. The copy lacks this plan file, which `ruff format --check` counts, so the real tree's "files already formatted" is the scratch figure plus one: the figures below already include it.

Specifically checked, rather than assumed:

- **The port reads what the prototype read.** On all 128 captures, the port's body was compared with the prototype's before its skip rules and header finder: identical on 124 of 125, the difference being public-47 (decision 6). On the 3 bot-check pages ([one](https://www.nytimes.com/2026/11/12/us/politics/pete-hegseth-warrior-image.html), [two](https://www.nytimes.com/2026/11/12/business/nvidia-stock-price-jensen-huang-ceo-affair.html) and [three](https://www.nytimes.com/2026/11/12/business/nvidia-megaspeed-alice-huang.html) from the New York Times) Readability returns nothing and the port reads nothing; the prototype stopped earlier, at its block-page rule.
- **What each mechanism adds, on the owner's 31 checked articles** (the verdict test run at each task's code): 22 pass after Task 1, 22 after Task 2 ([brickle-11218](http://127.0.0.1:8765/#brickle-11218)'s recovered paragraph also needs its restored headings), 23 after Task 3 ([brickle-3469](http://127.0.0.1:8765/#brickle-3469), arXiv), 25 after Task 4 ([brickle-4437](http://127.0.0.1:8765/#brickle-4437) and [brickle-6157](http://127.0.0.1:8765/#brickle-6157)), all 31 after Task 5.
- **Each guard test fails when its mechanism is broken:** the best-fit test with `align` made greedy (first match after the last), the hidden-neighbour test with hidden placement removed, and the math test with the math check removed. Each time exactly that test failed.
- **Unplaceable pieces are rare.** On the 128 captures, 5 pages have pieces that can't be placed: [makepad](https://makepad.github.io/relax/)'s `<noscript>` text, MathJax on [pron.github.io](https://pron.github.io/posts/correctness-and-complexity), one [Paul Graham](https://paulgraham.com/want.html) footnote Readability altered, and two pages behind walls. So "every piece found" is asserted only on the fixtures.
- **Normalization isn't needed for alignment.** Non-breaking spaces, curly quotes, soft hyphens and zero-width characters reach both sides from the same DOM text; whitespace collapse is the only normalization, and every range check on the corpus holds with it. Indexes count UTF-16 units throughout (a test pins a sentence with an emoji).
- **Font and lazy-image requests on a replay come from layout, not the page script** (decision 1): a pass calling `checkVisibility()` on every element, with no page script, made the same requests on all four pages.
- **Readability on a cloned document fetches nothing:** a lazy image's `data-src`, which Readability turns into `src` in its copy, isn't requested (the fixture test).
- **Timing and size:** 12 ms per page at the median, 26 ms at the 90th percentile, 93 ms at most ([brickle-9594](http://127.0.0.1:8765/#brickle-9594)) in WebKit, Readability included; the bundle is 105 KB unminified (the spike's 89 KB had no alignment code).
- **The audio-device test** (`test_plays_silence_through_the_default_output_device`) failed once during planning, in both the scratch copy and the untouched real tree, and passed on every later run: the machine's output device, not this slice. If it fails at approval time, note what the Mac's output device was at that moment.

## Review focus

The inputs this slice's tests don't exercise that are most likely to bite in use:

1. **A real Safari page, not a replay.** Visibility comes from `checkVisibility()` over the page's real CSS rather than the capture's re-applied marks, and Readability runs on a clone in Safari's engine, not Playwright's WebKit. The smoke script (Task 7, on the owner's word) is the check.
2. **A very large page.** 93 ms at most in WebKit; Safari's time per `init` is unmeasured until the smoke script runs.
3. **Text in shadow DOM or iframes** isn't in the stream or Readability's copy, so it isn't read (the roadmap's extraction gaps).
4. **A page that isn't HTML** (an image or a PDF in the tab) has no `document.body`, and `init` answers no sentences.
5. **A Readability exception** reaches the app as an `init` failure (decision 8); nothing in the corpus raises one.

---

## Task 1: Readability reads the body

Readability runs on a copy of the page; each run of text it keeps (a block's own text, split at `<br>` and around nested blocks) is placed in the page's visible text by the best in-order fit; and each placed piece becomes a block of live text nodes. The first phase's extractor goes. The contract example, the replay test and the capture test follow. This is the biggest task: the remaining body steps are each a small addition to it.

- [x] **Step 1: Write the failing tests**

`tests/page/test_page_script.py` (one whole-file Write): a `paragraphs` helper; the expected counts and sentences on the article fixture follow from the contract example; the densest-parent test becomes a plain "read" test on the same fixture; the line-break test reads collapsed text; the highlight tests compare with whitespace collapsed and read their expected sentence from the example; and new tests for `<br>` paragraphs, a list item's own text, the best fit, fetching nothing, emoji and an empty page.

```diff
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -3,7 +3,7 @@
 from typing import Any
 
 import pytest
-from playwright.sync_api import Page
+from playwright.sync_api import Page, Request
 
 from lector.core.session import (
     ChangeSpeed,
@@ -46,6 +46,14 @@
     return [sentence["t"] for sentence in answer["sentences"]]
 
 
+def paragraphs(answer: Any) -> list[str]:
+    """The text read, one string to a block: its sentences joined with spaces."""
+    blocks: dict[int, list[str]] = {}
+    for sentence in answer["sentences"]:
+        blocks.setdefault(sentence["p"], []).append(sentence["t"])
+    return [" ".join(sentences) for sentences in blocks.values()]
+
+
 def highlighted(page: Page) -> list[str] | None:
     """The text of each range in Lector's highlight, or None when there's no highlight."""
     return page.evaluate(
@@ -123,26 +131,105 @@
     assert page.evaluate("window.__lector.token") == TOKEN
 
 
-@pytest.mark.parametrize(("fixture", "count"), [("article.html", 16), ("no-article.html", 6)])
+@pytest.mark.parametrize(("fixture", "count"), [("article.html", 17), ("no-article.html", 6)])
 def test_init_answers_meet_the_python_contract(page: Page, fixture: str, count: int) -> None:
     open_fixture(page, fixture)
     inject(page)
     assert len(parse_init(json.dumps(init(page)))) == count
 
 
-def test_without_an_article_the_densest_parent_is_read(page: Page) -> None:
+def test_a_page_with_no_article_element_is_read(page: Page) -> None:
     open_fixture(page, "no-article.html")
     inject(page)
     assert texts(init(page)) == [
-        "Notes on Rain",
         "Rain in the valley comes from the west.",
         "It arrives in the afternoon, mostly.",
         "Farmers here read the clouds over the ridge.",
         "A grey ridge means a wet evening.",
         "Nobody trusts the forecast on the radio.",
+        "Most read this week.",
+    ]
+
+
+def test_text_split_by_line_breaks_is_read_as_paragraphs(page: Page) -> None:
+    """Paul Graham's essays are text in a table cell, split into paragraphs by <br>s."""
+    open_fixture(page, "essay.html")
+    inject(page)
+    assert paragraphs(init(page)) == [
+        "November 2026",
+        "The best time to plant a tree was twenty years ago. The second best time is now, and"
+        " most people who say so have never planted one themselves.",
+        "Start with the hole. It should be twice as wide as the roots and no deeper than they"
+        " are, because a tree planted too deep slowly drowns.",
+        "Then water it every week for a year. Nobody remembers this part, and it is the part"
+        " that decides whether the tree lives.",
+    ]
+
+
+def test_a_list_items_own_text_is_read_above_its_sub_list(page: Page) -> None:
+    open_fixture(page, "nested-list.html")
+    inject(page)
+    assert paragraphs(init(page))[1:6] == [
+        "Batteries would get cheap enough to change how houses are heated.",
+        "Right about the price, wrong about the houses.",
+        "Heat pumps did more than batteries did.",
+        "Nobody would read long articles any more.",
+        "Wrong, and you are reading one.",
+    ]
+
+
+def test_each_piece_is_placed_in_order_not_at_its_first_match(page: Page) -> None:
+    """Readability keeps a teaser the page's style sheet hides, and the page shows the same
+    words again after the article. Placing each piece at its first match after the one before
+    would put the teaser there and lose every paragraph after it."""
+    open_fixture(page, "repeated.html")
+    inject(page)
+    assert paragraphs(init(page)) == [
+        "The ferry to the island runs twice a day in summer and once a day in winter, when the"
+        " crossing can take twice as long as the timetable says.",
+        "Most of the passengers are islanders coming back from the market on the mainland,"
+        " carrying more than the ferry company allows.",
+        "The captain has run the crossing for thirty years and has never once turned back,"
+        " though he has waited out a storm at the pier more than once.",
     ]
 
 
+def test_init_fetches_nothing(page: Page) -> None:
+    """Readability reads a copy of the page and gives lazy images their real address in it,
+    which must not load them."""
+    page.set_content(
+        "<article><p>The orchard was planted in 1961 and still bears fruit every autumn, though"
+        " nobody has pruned it for thirty years.</p>"
+        '<img src="data:," data-src="https://lector.invalid/lazy.jpg"></article>'
+    )
+    requested: list[str] = []
+
+    def record(request: Request) -> None:
+        requested.append(request.url)
+
+    page.on("request", record)
+    inject(page)
+    init(page)
+    assert requested == []
+
+
+def test_a_sentence_with_emoji_highlights_exactly_its_text(page: Page) -> None:
+    """Offsets count UTF-16 units, in which an emoji is two."""
+    page.set_content("<p>Apples 🍎 grow in the valley. Pears grow along the wall 🍐</p>")
+    inject(page)
+    sentences = texts(init(page))
+    assert sentences == ["Apples 🍎 grow in the valley.", "Pears grow along the wall 🍐"]
+    for index, text in enumerate(sentences):
+        tick(page, {"cur": index})
+        assert highlighted(page) == [text]
+
+
+def test_a_page_with_no_text_answers_no_sentences(page: Page) -> None:
+    page.set_content("<p>   </p>")
+    inject(page)
+    assert init(page)["sentences"] == []
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
@@ -159,7 +246,7 @@
 def test_a_line_break_inside_a_sentence_does_not_end_it(page: Page) -> None:
     page.set_content("<p>One sentence\nover two lines. And a\u2028second.</p>")
     inject(page)
-    assert texts(init(page)) == ["One sentence\nover two lines.", "And a\u2028second."]
+    assert texts(init(page)) == ["One sentence over two lines.", "And a second."]
 
 
 def test_injecting_again_replaces_the_earlier_page(page: Page) -> None:
@@ -182,8 +269,9 @@
     open_fixture(page, "article.html")
     inject(page)
     init(page)
-    tick(page, example("tick-state"))
-    assert highlighted(page) == ["She counted forty trees that still bore fruit."]
+    state = example("tick-state")
+    tick(page, state)
+    assert highlighted(page) == [example("init-answer")["sentences"][state["cur"]]["t"]]
 
 
 def test_each_sentence_highlights_exactly_its_text(page: Page) -> None:
@@ -192,15 +280,15 @@
     sentences = texts(init(page))
     for index, text in enumerate(sentences):
         tick(page, {"cur": index})
-        assert highlighted(page) == [text]
+        assert [" ".join(shown.split()) for shown in highlighted(page) or []] == [text]
 
 
 def test_a_current_sentence_outside_the_article_clears_the_highlight(page: Page) -> None:
     open_fixture(page, "article.html")
     inject(page)
-    init(page)
+    count = len(init(page)["sentences"])
     tick(page, {"cur": 2})
-    tick(page, {"cur": 16})
+    tick(page, {"cur": count})
     assert highlighted(page) == []
     tick(page, {"cur": 2})
     tick(page, {"cur": -1})
@@ -212,13 +300,13 @@
 def test_the_highlight_is_one_object_for_the_whole_reading(page: Page) -> None:
     open_fixture(page, "article.html")
     inject(page)
-    init(page)
+    first = texts(init(page))[0]
     tick(page, {"cur": 2})
     page.evaluate("() => { window.__first = CSS.highlights.get('lector-sentence'); }")
-    for cur in (5, 16, 0):
+    for cur in (5, 17, 0):
         tick(page, {"cur": cur})
     assert page.evaluate("() => CSS.highlights.get('lector-sentence') === window.__first")
-    assert highlighted(page) == ["The Quiet Orchard"]
+    assert highlighted(page) == [first]
 
 
 def test_destroy_empties_the_highlight_before_removing_it(page: Page) -> None:
```

`tests/page/fixtures/essay.html` (new): Paul Graham's layout, text in a table cell split by `<br>`.

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>How to Plant a Tree</title>
  </head>
  <body>
    <table><tr><td><font size="2" face="verdana">
      <img src="data:," alt="How to Plant a Tree"><br><br>
      November 2026<br><br>
      The best time to plant a tree was twenty years ago. The second best time is now, and
      most people who say so have never planted one themselves.<br><br>
      Start with the hole. It should be twice as wide as the roots and no deeper than they
      are, because a tree planted too deep slowly drowns.<br><br>
      Then water it every week for a year. Nobody remembers this part, and it is the part
      that decides whether the tree lives.
    </font></td></tr></table>
  </body>
</html>
```

`tests/page/fixtures/nested-list.html` (new): Dan Luu's predictions, list items with text above a sub-list.

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Predictions</title>
  </head>
  <body>
    <article>
      <h1>Predictions</h1>
      <p>These are the predictions I made ten years ago, with how each one turned out. Most of
        them were wrong in ways that are more interesting than the ones that were right.</p>
      <ul>
        <li>Batteries would get cheap enough to change how houses are heated.
          <ul>
            <li>Right about the price, wrong about the houses.</li>
            <li>Heat pumps did more than batteries did.</li>
          </ul>
        </li>
        <li>Nobody would read long articles any more.
          <ul>
            <li>Wrong, and you are reading one.</li>
          </ul>
        </li>
      </ul>
      <p>Next time I will make fewer predictions and check them more often than once a
        decade, which is the real lesson of the whole exercise.</p>
    </article>
  </body>
</html>
```

`tests/page/fixtures/repeated.html` (new): a teaser the style sheet hides, whose words the page shows again after the article.

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>The Ferry</title>
    <style>.teaser { display: none; }</style>
  </head>
  <body>
    <article>
      <p>The ferry to the island runs twice a day in summer and once a day in winter, when the
        crossing can take twice as long as the timetable says.</p>
      <p class="teaser">Read the full story</p>
      <p>Most of the passengers are islanders coming back from the market on the mainland,
        carrying more than the ferry company allows.</p>
      <p>The captain has run the crossing for thirty years and has never once turned back,
        though he has waited out a storm at the pier more than once.</p>
    </article>
    <div class="more"><a href="/ferry">Read the full story</a></div>
  </body>
</html>
```

`tests/contract/init-answer.json` (one whole-file Write): what the article fixture now reads. "The Quiet Orchard" (the `<h1>`) goes until the header finder; the share box and the caption are read until the skip rules; the footnote join is the finding above.

```json
{
  "sentences": [
    { "t": "How an old orchard came back", "p": 0 },
    { "t": "Dr. Ada Park walked the rows at dawn.", "p": 1 },
    { "t": "She counted forty trees that still bore fruit.", "p": 1 },
    { "t": "Share this essay.", "p": 2 },
    { "t": "Copy the link.", "p": 2 },
    { "t": "Mr. Lee had planted them in 1961, when the valley was still farmland.", "p": 3 },
    { "t": "Most of his neighbours sold up long ago.", "p": 3 },
    { "t": "The soil was tired, not dead.", "p": 4 },
    { "t": "Park said so in her first report.", "p": 4 },
    { "t": "An apple tree in bloom.", "p": 5 },
    { "t": "What grows there now", "p": 6 },
    { "t": "Russets, which keep until spring.", "p": 7 },
    { "t": "Bramleys for cooking.", "p": 8 },
    { "t": "They need a long season!", "p": 8 },
    { "t": "Nobody plants an orchard for themselves.", "p": 9 },
    { "t": "Is that why it lasts?", "p": 10 },
    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 11 }
  ]
}
```

`tests/page/test_corpus_replay.py` (rewritten):

```python
"""Every capture under data/corpus/ replays offline, and reading it leaves the page as it was,
with each sentence's range showing exactly its text. Skipped when there are no captures:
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
    sentences = [sentence["t"] for sentence in init(page)["sentences"]]
    shown = page.evaluate(SHOWN, len(sentences))
    assert page.evaluate("document.documentElement.outerHTML") == before
    assert [(t, s) for t, s in zip(sentences, shown, strict=True) if t != s] == []
```

`tests/test_corpus.py`, one line:

```diff
--- a/tests/test_corpus.py
+++ b/tests/test_corpus.py
@@ -170,7 +170,7 @@
     assert article.url == article.requested == targets[0].url
     assert article.settled
     assert article.differs_at is None
-    assert article.sentences[0] == {"t": "The Quiet Orchard", "p": 0}
+    assert article.sentences[0] == {"t": "How an old orchard came back", "p": 0}
     assert "data-lector-shown" in article.html
     # The page script was taken off the page before the capture.
     assert tab.page is not None
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/page/test_page_script.py tests/test_corpus.py tests/safari tests/page/test_capture.py tests/page/test_corpus_replay.py`
Expected: `67 failed, 188 passed`. Eleven are page-script, capture and bridge tests: `test_init_on_the_article_gives_its_contract_example`, `test_init_answers_meet_the_python_contract[article.html-17]`, `test_a_page_with_no_article_element_is_read`, `test_text_split_by_line_breaks_is_read_as_paragraphs`, `test_a_list_items_own_text_is_read_above_its_sub_list`, `test_each_piece_is_placed_in_order_not_at_its_first_match`, `test_a_line_break_inside_a_sentence_does_not_end_it`, `test_tick_highlights_the_sentence_in_the_contract_example`, `test_each_sentence_highlights_exactly_its_text`, `test_capturing_saves_each_page_with_what_it_read_live` and `test_start_injects_the_page_script_and_answers_its_sentences`. The other 56 are captures in the replay test, whose sentences keep the page's raw whitespace (brickle-1130) or leave out footnote markers their ranges hold (brickle-3987). The reasons: the essay reads nothing (no `<p>`), the list item's own text is missing, and every sentence text keeps the page's newlines ("Most of\n          his neighbours…"); the contract-example tests, the capture test and the bridge test see the old reading.

- [x] **Step 3: Add Readability**

Run: `npm install --save-exact @mozilla/readability@0.6.0`
Expected: `package.json` gains `"dependencies": { "@mozilla/readability": "0.6.0" }`, and `package-lock.json` the one package; "found 0 vulnerabilities".

- [x] **Step 4: Implement**

`page/stream.ts` (new): the page's text as one stream, and what of it shows.

```ts
// The page's text as one stream: every text node in the body outside script, style, noscript
// and template, in document order, with each run of whitespace collapsed to one space. Indexes
// count UTF-16 units, as JavaScript strings do. The visible text is the same stream with what
// the page doesn't show left out, and it is where the article's text is looked for.

export interface Stream {
  text: string;
  /** The text node and offset behind each index. */
  nodes: Text[];
  offsets: number[];
  /** For each text node, the index of each of its characters (-1 where it was collapsed). */
  indexes: Map<Text, Int32Array>;
}

/** The stream's visible characters, whitespace collapsed again, and the stream index of each. */
export interface Shown {
  text: string;
  map: number[];
}

const SILENT = "script, style, noscript, template";

export const collapse = (text: string): string => text.replace(/\s+/g, " ").trim();

export function buildStream(root: Element): Stream {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) =>
      node.parentElement?.closest(SILENT) != null
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT,
  });
  const chars: string[] = [];
  const nodes: Text[] = [];
  const offsets: number[] = [];
  const indexes = new Map<Text, Int32Array>();
  let lastSpace = false;
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    const text = node as Text;
    const own = new Int32Array(text.data.length).fill(-1);
    for (let i = 0; i < text.data.length; i++) {
      const space = /\s/.test(text.data[i]);
      if (space && lastSpace) continue;
      own[i] = chars.length;
      chars.push(space ? " " : text.data[i]);
      nodes.push(text);
      offsets.push(i);
      lastSpace = space;
    }
    indexes.set(text, own);
  }
  return { text: chars.join(""), nodes, offsets, indexes };
}

/** Whether an element shows, remembered for the life of the answer. A `display: contents`
 * element has no box of its own, so the element that holds it is asked instead. */
export function visibility(): (element: Element | null) => boolean {
  const known = new Map<Element, boolean>();
  return (element) => {
    if (element === null) return false;
    let shows = known.get(element);
    if (shows !== undefined) return shows;
    let at: Element | null = element;
    while (at !== null && getComputedStyle(at).display === "contents") at = at.parentElement;
    shows = at?.checkVisibility({ visibilityProperty: true }) ?? false;
    known.set(element, shows);
    return shows;
  };
}

export function visibleText(stream: Stream, visible: (element: Element | null) => boolean): Shown {
  const chars: string[] = [];
  const map: number[] = [];
  for (let i = 0; i < stream.text.length; i++) {
    if (!visible(stream.nodes[i].parentElement)) continue;
    const c = stream.text[i];
    if (c === " " && (chars.length === 0 || chars[chars.length - 1] === " ")) continue;
    chars.push(c);
    map.push(i);
  }
  return { text: chars.join(""), map };
}
```

`page/align.ts` (new): the best in-order fit, from the prototype's `align()`.

```ts
// Places pieces of text in a longer text, keeping their order.

/** A needle is looked for at no more than this many places. */
const MAX_OCCURRENCES = 64;

/** Where each needle starts in the text, or -1 where it isn't placed. Of all the places each
 * needle occurs, the choice taken is the in-order, non-overlapping one that covers the most
 * text: a weighted longest increasing subsequence, kept in a Fenwick tree over end positions.
 * Taking each needle's first occurrence after the last one instead would let a needle that
 * also occurs far down the page drag every needle after it past its own place. */
export function align(needles: string[], text: string): number[] {
  const size = text.length + 2;
  // For each end position, the best chain of placements ending at or before it.
  const best = new Float64Array(size);
  const bestAt = new Int32Array(size).fill(-1);
  const insert = (end: number, score: number, candidate: number) => {
    for (let i = end + 1; i < size; i += i & -i) {
      if (score > best[i]) {
        best[i] = score;
        bestAt[i] = candidate;
      }
    }
  };
  const before = (start: number): [number, number] => {
    let score = 0;
    let candidate = -1;
    for (let i = start + 1; i > 0; i -= i & -i) {
      if (best[i] > score) {
        score = best[i];
        candidate = bestAt[i];
      }
    }
    return [score, candidate];
  };
  const candidates: { needle: number; start: number; score: number; previous: number }[] = [];
  needles.forEach((needle, n) => {
    const own: { needle: number; start: number; score: number; previous: number }[] = [];
    for (
      let at = text.indexOf(needle);
      at >= 0 && own.length < MAX_OCCURRENCES;
      at = text.indexOf(needle, at + 1)
    ) {
      const [score, previous] = before(at);
      own.push({ needle: n, start: at, score: score + needle.length, previous });
    }
    // Inserted only once all are scored, so no chain holds one needle twice.
    for (const candidate of own) {
      candidates.push(candidate);
      insert(candidate.start + needle.length, candidate.score, candidates.length - 1);
    }
  });
  const starts = needles.map(() => -1);
  let at = -1;
  for (let i = 0; i < candidates.length; i++) {
    if (at < 0 || candidates[i].score > candidates[at].score) at = i;
  }
  for (; at >= 0; at = candidates[at].previous) {
    starts[candidates[at].needle] = candidates[at].start;
  }
  return starts;
}
```

`page/extract.ts` (rewritten):

```ts
// Finds the article's body. Readability reads a copy of the page and keeps the article's text,
// and each piece of that text is found again in what the live page shows, so it is read and
// highlighted where it is. The live page is only read: Readability changes the document it is
// given, so it gets a copy.

import { Readability } from "@mozilla/readability";
import { align } from "./align";
import { buildStream, collapse, type Shown, visibility, visibleText } from "./stream";

/** A block's text as the page shows it, whitespace collapsed, and the text node and offset
 * behind each of its characters. */
export interface Block {
  text: string;
  nodes: Text[];
  offsets: number[];
}

/** A piece of the body: its span [start, end) in the page's text stream, and its text. */
interface Piece {
  start: number;
  end: number;
  text: string;
}

/** A run of text in one block of an article, and the element holding it. */
interface Run {
  text: string;
  element: Element;
}

// Elements that start a block of their own, so the text either side of one is two pieces.
const BLOCK = new Set(
  (
    "address article aside blockquote caption dd details dialog div dl dt fieldset figcaption " +
    "figure footer form h1 h2 h3 h4 h5 h6 header hgroup hr li main nav ol p pre section " +
    "summary table tbody td tfoot th thead tr ul"
  ).split(" "),
);
const SILENT = new Set(["script", "style", "noscript", "template"]);

/** Each run of text in one block, so a block's own text around nested blocks (a list item's
 * text above its sub-list) is a piece of its own, and a `<br>` ends one. */
function runs(content: Element): Run[] {
  const out: Run[] = [];
  let buffer = "";
  let owner = content;
  const flush = () => {
    const text = collapse(buffer);
    if (/[\p{L}\p{N}]/u.test(text)) out.push({ text, element: owner });
    buffer = "";
  };
  const walk = (element: Element, block: Element) => {
    for (const child of element.childNodes) {
      if (child.nodeType === Node.TEXT_NODE) {
        if (buffer === "") owner = block;
        buffer += (child as Text).data;
      } else if (child.nodeType === Node.ELEMENT_NODE) {
        const tag = (child as Element).localName;
        if (SILENT.has(tag)) continue;
        if (tag === "br") flush();
        else if (BLOCK.has(tag)) {
          flush();
          walk(child as Element, child as Element);
          flush();
        } else walk(child as Element, block);
      }
    }
  };
  walk(content, content);
  flush();
  return out;
}

/** The span [start, end) in the visible text of what shows of a stream span, without its outer
 * spaces; empty when none of it shows. */
function shownSpan(shown: Shown, start: number, end: number): [number, number] {
  // The first visible character at or after the span's start.
  let from = 0;
  let high = shown.map.length;
  while (from < high) {
    const middle = (from + high) >> 1;
    if (shown.map[middle] < start) from = middle + 1;
    else high = middle;
  }
  let to = from;
  while (to < shown.map.length && shown.map[to] < end) to++;
  while (from < to && shown.text[from] === " ") from++;
  while (to > from && shown.text[to - 1] === " ") to--;
  return [from, to];
}

/** Readability's article, read from a copy of the page, or null when it finds none. */
function readArticle() {
  return new Readability<Element>(document.cloneNode(true) as Document, {
    serializer: (node) => node as Element,
  }).parse();
}

/** The article's body as blocks, in page order. */
export function extract(): Block[] {
  if (document.body === null) return [];
  const article = readArticle();
  if (article?.content == null) return [];
  const stream = buildStream(document.body);
  const shown = visibleText(stream, visibility());
  const found = runs(article.content);
  const pieces: (Piece | null)[] = align(
    found.map((run) => run.text),
    shown.text,
  ).map((at, i) => {
    if (at < 0) return null;
    const { text } = found[i];
    return { start: shown.map[at], end: shown.map[at + text.length - 1] + 1, text };
  });
  const body = pieces.filter((piece) => piece !== null);
  const blocks: Block[] = [];
  for (const piece of body) {
    const [from, to] = shownSpan(shown, piece.start, piece.end);
    if (from === to) continue;
    const at = shown.map.slice(from, to);
    blocks.push({
      text: shown.text.slice(from, to),
      nodes: at.map((index) => stream.nodes[index]),
      offsets: at.map((index) => stream.offsets[index]),
    });
  }
  return blocks;
}
```

`page/sentences.ts`: a block now carries a node and offset for each character, so a range is its first and last character's.

```diff
--- a/page/sentences.ts
+++ b/page/sentences.ts
@@ -47,24 +47,11 @@
   return sentences;
 }
 
-/** The text node and offset where a block's text offset falls. An end offset that falls
- * where one node meets the next stays in the earlier node, so a range ends where its text
- * does rather than at the start of whatever follows. */
-function position(block: Block, offset: number, isEnd: boolean): [Text, number] {
-  for (let index = block.nodes.length - 1; index >= 0; index--) {
-    const { node, start } = block.nodes[index];
-    if (isEnd ? start < offset : start <= offset) {
-      return [node, Math.min(offset - start, node.data.length)];
-    }
-  }
-  return [block.nodes[0].node, 0];
-}
-
-/** The sentence's range on the page. */
+/** The sentence's range on the page: from its first character to the end of its last. */
 export function rangeOf(blocks: Block[], sentence: Located): Range {
-  const block = blocks[sentence.block];
+  const { nodes, offsets } = blocks[sentence.block];
   const range = document.createRange();
-  range.setStart(...position(block, sentence.start, false));
-  range.setEnd(...position(block, sentence.end, true));
+  range.setStart(nodes[sentence.start], offsets[sentence.start]);
+  range.setEnd(nodes[sentence.end - 1], offsets[sentence.end - 1] + 1);
   return range;
 }
```

- [x] **Step 5: Run the gates**

Run: the six gates.
Expected: `399 passed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `66 files already formatted` (scratch 65, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 13 files … No fixes applied.`

- [x] **Step 6: Commit (owner)** — `Read the article's body with Readability, placed in the page's visible text by the best in-order fit`

## Task 2: A paragraph Readability cut into is read from the page

Readability deletes any element whose class says "comment", which took Wikipedia's pronunciation out of an opening paragraph, so the piece no longer matches the page. Each element of Readability's copy is numbered with its place among the page's elements, and a piece still unplaced is read as the whole of its live element, under the prototype's conditions: the element holds no other piece, shows, lies between the piece's placed neighbours, shows the piece's words in order, and holds no math. A piece found only in hidden text is placed first (decision 7), so a cut piece can't be recovered across one.

- [x] **Step 1: Write the failing tests**

`tests/page/test_page_script.py`:

```diff
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -228,8 +228,34 @@
     page.set_content("<p>   </p>")
     inject(page)
     assert init(page)["sentences"] == []
+
+
+def test_a_paragraph_readability_cut_into_is_read_whole_from_the_page(page: Page) -> None:
+    """Readability deletes any element whose class says "comment", which took Wikipedia's
+    pronunciation out of an opening paragraph."""
+    open_fixture(page, "cut.html")
+    inject(page)
+    assert paragraphs(init(page))[0] == (
+        "Ada Park (say AY-da) is a botanist who has spent thirty years bringing old orchards"
+        " back into fruit."
+    )
+
+
+def test_a_cut_paragraph_holding_math_is_not_read(page: Page) -> None:
+    """Rendered math comes with a hidden copy for screen readers, so both would be read."""
+    open_fixture(page, "cut.html")
+    inject(page)
+    assert not any(text.startswith("She measured") for text in paragraphs(init(page)))
 
 
+def test_a_cut_piece_is_not_read_across_a_piece_the_page_hides(page: Page) -> None:
+    """The reference's own text, cut into, would be read from its list item, but the list item
+    also holds a note the page hides, which Readability kept as a piece of its own."""
+    open_fixture(page, "cut.html")
+    inject(page)
+    assert not any(text.startswith("Park, A.") for text in paragraphs(init(page)))
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
```

`tests/page/fixtures/cut.html` (new): a pronunciation in a "comment" span, a paragraph with math, and a reference whose list item also holds a hidden note.

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Ada Park</title>
    <style>.note { display: none; }</style>
  </head>
  <body>
    <article>
      <p>Ada Park <span class="pronunciation-comment">(say AY-da)</span> is a botanist who
        has spent thirty years bringing old orchards back into fruit.</p>
      <p>Her first orchard was in the valley, where the soil had been worked so long that the
        farmers called it tired, and she proved them wrong within a decade.</p>
      <p>She measured growth as the speed <span class="katex">v = d / t</span> of new wood
        <span class="comment">(see note)</span> along each branch.</p>
      <p>Most of her work since has been with the trees nobody else wanted to save, which she
        says are the ones that teach her the most about soil and patience.</p>
      <ul>
        <li>Park, A. Tired Soil. <span class="comment">Archived.</span> Orchard Press,
          2001.<div class="note">Retrieved in 2001</div></li>
      </ul>
      <p>She is writing a book about it, which her publisher hopes to have out next spring,
        though she says the orchards keep giving her more to write.</p>
    </article>
  </body>
</html>
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/page/test_page_script.py`
Expected: `1 failed, 39 passed`: `test_a_paragraph_readability_cut_into_is_read_whole_from_the_page`, the reading starting at "Her first orchard…". The math and hidden-neighbour tests pass at this point because nothing is recovered yet; each was seen to fail with its condition removed.

- [x] **Step 3: Implement**

`page/stream.ts`: the stream span of an element's text.

```diff
--- a/page/stream.ts
+++ b/page/stream.ts
@@ -79,3 +79,19 @@
   }
   return { text: chars.join(""), map };
 }
+
+/** The stream span [start, end) of an element's text, without its outer spaces, or null when
+ * it holds none. */
+export function spanOf(stream: Stream, element: Element): [number, number] | null {
+  let first = -1;
+  let end = -1;
+  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
+  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
+    for (const index of stream.indexes.get(node as Text) ?? []) {
+      if (index < 0 || stream.text[index] === " ") continue;
+      if (first < 0) first = index;
+      end = index + 1;
+    }
+  }
+  return first < 0 ? null : [first, end];
+}
```

`page/extract.ts`:

```diff
--- a/page/extract.ts
+++ b/page/extract.ts
@@ -5,7 +5,15 @@
 
 import { Readability } from "@mozilla/readability";
 import { align } from "./align";
-import { buildStream, collapse, type Shown, visibility, visibleText } from "./stream";
+import {
+  buildStream,
+  collapse,
+  type Shown,
+  type Stream,
+  spanOf,
+  visibility,
+  visibleText,
+} from "./stream";
 
 /** A block's text as the page shows it, whitespace collapsed, and the text node and offset
  * behind each of its characters. */
@@ -15,11 +23,14 @@
   offsets: number[];
 }
 
-/** A piece of the body: its span [start, end) in the page's text stream, and its text. */
+/** A piece of the body: its span [start, end) in the page's text stream, and its text. A
+ * hidden piece is found only in text the page doesn't show: it holds its place among the
+ * others but isn't read. */
 interface Piece {
   start: number;
   end: number;
   text: string;
+  hidden?: boolean;
 }
 
 /** A run of text in one block of an article, and the element holding it. */
@@ -28,6 +39,8 @@
   element: Element;
 }
 
+type Visible = (element: Element | null) => boolean;
+
 // Elements that start a block of their own, so the text either side of one is two pieces.
 const BLOCK = new Set(
   (
@@ -37,7 +50,13 @@
   ).split(" "),
 );
 const SILENT = new Set(["script", "style", "noscript", "template"]);
+// Rendered math: MathJax, KaTeX and MathML.
+const MATH = "math, .MathJax, .MathJax_CHTML, mjx-container, .katex";
+// Numbers each element of the copy Readability reads with its place among the page's elements.
+const ORIGIN = "data-lector-origin";
 
+const tokens = (text: string): string[] => text.match(/[\p{L}\p{N}]+/gu) ?? [];
+
 /** Each run of text in one block, so a block's own text around nested blocks (a list item's
  * text above its sub-list) is a piece of its own, and a `<br>` ends one. */
 function runs(content: Element): Run[] {
@@ -89,11 +108,13 @@
   return [from, to];
 }
 
-/** Readability's article, read from a copy of the page, or null when it finds none. */
+/** Readability's article, read from a copy of the page whose elements are numbered with their
+ * place among the page's, or null when it finds none. */
 function readArticle() {
-  return new Readability<Element>(document.cloneNode(true) as Document, {
-    serializer: (node) => node as Element,
-  }).parse();
+  const copy = document.cloneNode(true) as Document;
+  let n = 0;
+  for (const element of copy.getElementsByTagName("*")) element.setAttribute(ORIGIN, String(n++));
+  return new Readability<Element>(copy, { serializer: (node) => node as Element }).parse();
 }
 
 /** The article's body as blocks, in page order. */
@@ -102,7 +123,8 @@
   const article = readArticle();
   if (article?.content == null) return [];
   const stream = buildStream(document.body);
-  const shown = visibleText(stream, visibility());
+  const visible = visibility();
+  const shown = visibleText(stream, visible);
   const found = runs(article.content);
   const pieces: (Piece | null)[] = align(
     found.map((run) => run.text),
@@ -112,9 +134,12 @@
     const { text } = found[i];
     return { start: shown.map[at], end: shown.map[at + text.length - 1] + 1, text };
   });
+  placeHidden(found, pieces, stream);
+  recoverCut(found, pieces, shown, stream, visible);
   const body = pieces.filter((piece) => piece !== null);
   const blocks: Block[] = [];
   for (const piece of body) {
+    if (piece.hidden) continue;
     const [from, to] = shownSpan(shown, piece.start, piece.end);
     if (from === to) continue;
     const at = shown.map.slice(from, to);
@@ -126,3 +151,62 @@
   }
   return blocks;
 }
+
+/** Where the nearest placed pieces before and after piece i end and start. */
+function between(pieces: (Piece | null)[], i: number, length: number): [number, number] {
+  const after = pieces.slice(0, i).findLast((piece) => piece !== null)?.end ?? 0;
+  const before = pieces.slice(i + 1).find((piece) => piece !== null)?.start ?? length;
+  return [after, before];
+}
+
+/** A piece not found in what the page shows is looked for in its hidden text, between its
+ * placed neighbours, since Readability judges visibility only by inline style and attributes.
+ * Found there, it holds its place, so the pieces either side of it can't be recovered across
+ * it, but it isn't read. */
+function placeHidden(found: Run[], pieces: (Piece | null)[], stream: Stream): void {
+  pieces.forEach((piece, i) => {
+    if (piece !== null) return;
+    const { text } = found[i];
+    const [after, before] = between(pieces, i, stream.text.length);
+    const at = stream.text.indexOf(text, after);
+    if (at >= 0 && at + text.length <= before) {
+      pieces[i] = { start: at, end: at + text.length, text, hidden: true };
+    }
+  });
+}
+
+/** A piece still unplaced because Readability cut something out of it (it deletes any element
+ * whose class says "comment", which took Wikipedia's pronunciation out of an opening
+ * paragraph) is read as the whole of its element on the live page. That holds only when the
+ * element holds no other piece, shows, lies between the piece's placed neighbours, shows the
+ * piece's words in order, and holds no math, whose rendered copy and hidden copy for screen
+ * readers would both be read. */
+function recoverCut(
+  found: Run[],
+  pieces: (Piece | null)[],
+  shown: Shown,
+  stream: Stream,
+  visible: Visible,
+): void {
+  const live = document.getElementsByTagName("*");
+  pieces.forEach((piece, i) => {
+    if (piece !== null) return;
+    const element = found[i].element;
+    const origin = element.getAttribute(ORIGIN);
+    if (origin === null || found.some((run, j) => j !== i && run.element === element)) return;
+    const counterpart = live[Number(origin)];
+    if (counterpart === undefined || counterpart.querySelector(MATH) !== null) return;
+    const span = visible(counterpart) ? spanOf(stream, counterpart) : null;
+    if (span === null) return;
+    const [after, before] = between(pieces, i, stream.text.length);
+    if (span[0] < after || span[1] > before) return;
+    const [from, to] = shownSpan(shown, span[0], span[1]);
+    const text = shown.text.slice(from, to);
+    const wanted = tokens(found[i].text);
+    let k = 0;
+    for (const word of tokens(text)) if (k < wanted.length && word === wanted[k]) k++;
+    if (wanted.length > 0 && k === wanted.length) {
+      pieces[i] = { start: span[0], end: span[1], text };
+    }
+  });
+}
```

- [x] **Step 4: Run the gates**

Run: the six gates.
Expected: `402 passed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `66 files already formatted` (scratch 65, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 13 files … No fixes applied.`

- [x] **Step 5: Commit (owner)** — `Read a paragraph Readability cut into from its element on the page, unless it holds math or crosses hidden text Readability kept`

## Task 3: The page's description stands in when Readability chose no prose

Readability doesn't score a `<blockquote>`, so on arXiv it took the table of subjects and citations over the abstract. When no piece it chose is prose (12 words or more, ending a sentence) and the page's description is prose and shows on the page, the description is read where it shows, instead.

- [x] **Step 1: Write the failing test**

`tests/page/test_page_script.py`:

```diff
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -256,6 +256,17 @@
     assert not any(text.startswith("Park, A.") for text in paragraphs(init(page)))
 
 
+def test_the_description_is_read_when_readability_chose_no_prose(page: Page) -> None:
+    """arXiv's abstract is in a blockquote, which Readability doesn't score, so it chose the
+    table of subjects and citations instead."""
+    open_fixture(page, "described.html")
+    inject(page)
+    assert paragraphs(init(page)) == [
+        "We show that orchards planted on soil farmers call tired recover within a decade when"
+        " the trees are watered weekly in their first year."
+    ]
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
```

`tests/page/fixtures/described.html` (new):

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Orchard recovery on tired soil</title>
    <meta name="description" content="We show that orchards planted on soil farmers call tired recover within a decade when the trees are watered weekly in their first year.">
  </head>
  <body>
    <h1>Orchard recovery on tired soil</h1>
    <blockquote class="abstract">We show that orchards planted on soil farmers call tired
      recover within a decade when the trees are watered weekly in their first year.</blockquote>
    <table class="metatable">
      <tr><td class="label">Subjects:</td><td>Populations and Evolution (q-bio.PE), Ecology</td></tr>
      <tr><td class="label">Cite as:</td><td>arXiv:2611.01234 [q-bio.PE], version one of three</td></tr>
      <tr><td class="label">Submitted:</td><td>Thursday, 12 November 2026, 09:14:07 UTC, by A. Park</td></tr>
    </table>
  </body>
</html>
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/page/test_page_script.py`
Expected: `1 failed, 40 passed`: `test_the_description_is_read_when_readability_chose_no_prose`: it reads the table, "Subjects:" first.

- [x] **Step 3: Implement** in `page/extract.ts`

```diff
--- a/page/extract.ts
+++ b/page/extract.ts
@@ -54,9 +54,24 @@
 const MATH = "math, .MathJax, .MathJax_CHTML, mjx-container, .katex";
 // Numbers each element of the copy Readability reads with its place among the page's elements.
 const ORIGIN = "data-lector-origin";
+// Prose is a run of at least this many words that ends a sentence.
+const PROSE_WORDS = 12;
 
+const words = (text: string): number =>
+  text.split(" ").filter((word) => /[\p{L}\p{N}]/u.test(word)).length;
+
 const tokens = (text: string): string[] => text.match(/[\p{L}\p{N}]+/gu) ?? [];
 
+/** At least PROSE_WORDS words with a sentence ending in them, which a name, an address or a
+ * link's title lacks. A citation mark at the end doesn't count. */
+function isProse(text: string): boolean {
+  const bare = text.replace(/(\[\d+\])+$/, "");
+  return (
+    words(bare) >= PROSE_WORDS &&
+    (/[.!?]["”’)]?$/.test(bare) || /[a-z][.!?]["”’)]? [A-Z]/.test(bare))
+  );
+}
+
 /** Each run of text in one block, so a block's own text around nested blocks (a list item's
  * text above its sub-list) is a piece of its own, and a `<br>` ends one. */
 function runs(content: Element): Run[] {
@@ -136,7 +151,8 @@
   });
   placeHidden(found, pieces, stream);
   recoverCut(found, pieces, shown, stream, visible);
-  const body = pieces.filter((piece) => piece !== null);
+  let body = pieces.filter((piece) => piece !== null);
+  body = describedInstead(body, shown, article.excerpt) ?? body;
   const blocks: Block[] = [];
   for (const piece of body) {
     if (piece.hidden) continue;
@@ -210,3 +226,21 @@
     }
   });
 }
+
+/** When nothing Readability chose is prose (it took arXiv's table of subjects and citations
+ * over the abstract in a blockquote, which it doesn't score) and the page shows its own
+ * description, that is read where it shows instead. Null when it doesn't apply. */
+function describedInstead(
+  body: Piece[],
+  shown: Shown,
+  excerpt: string | null | undefined,
+): Piece[] | null {
+  const description = collapse(excerpt ?? "");
+  if (!isProse(description) || body.some((piece) => !piece.hidden && isProse(piece.text))) {
+    return null;
+  }
+  const at = shown.text.indexOf(description);
+  if (at < 0) return null;
+  const end = shown.map[at + description.length - 1] + 1;
+  return [{ start: shown.map[at], end, text: description }];
+}
```

- [x] **Step 4: Run the gates**

Run: the six gates.
Expected: `403 passed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `66 files already formatted` (scratch 65, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 13 files … No fixes applied.`

- [x] **Step 5: Commit (owner)** — `Read the page's description where it shows when Readability chose no prose`

## Task 4: A body split over several containers is read whole

WIRED and the BBC split an article over several containers of one tag and class, each in wrappers of its own with ads between, and Readability takes the first. The container holding most of the body's pieces is the model; each later visible container with its tag and class is read too, when its paragraphs of prose hold 40 words and it isn't in comments, related links, a footer or navigation. Text already found isn't read twice.

- [x] **Step 1: Write the failing test**

`tests/page/test_page_script.py`:

```diff
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -264,6 +264,24 @@
     assert paragraphs(init(page)) == [
         "We show that orchards planted on soil farmers call tired recover within a decade when"
         " the trees are watered weekly in their first year."
+    ]
+
+
+def test_a_body_split_over_containers_is_read_whole(page: Page) -> None:
+    """The story's three chunks each sit in containers of their own with ads between them,
+    and Readability took only the first. The tag list in a fourth container like them holds no
+    prose, and the box beside the article isn't read either."""
+    open_fixture(page, "continued.html")
+    inject(page)
+    read = paragraphs(init(page))
+    assert [text[:30] for text in read] == [
+        "The ferry to the island runs t",
+        "Most of the passengers are isl",
+        "The captain has run the crossi",
+        "He says the sea has changed mo",
+        "The island's school has eleven",
+        "Without the ferry none of them",
+        "Next year the company plans a ",
     ]
 
 
```

`tests/page/fixtures/continued.html` (new): three chunks of a story in WIRED's nesting, a fourth container like them holding only tags, and a box beside the article with the same inner class.

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>The Long Crossing</title>
  </head>
  <body>
    <main>
      <div class="chunk"><div class="grid"><div class="column"><div class="body-text">
        <p>The ferry to the island runs twice a day in summer and once a day in winter, when the
          crossing can take twice as long as the timetable says it will.</p>
        <p>Most of the passengers are islanders coming back from the market on the mainland,
          carrying more than the ferry company allows, and the crew lets them.</p>
        <p>The captain has run the crossing for thirty years and has never once turned back,
          though he has waited out a storm at the pier more than once.</p>
        <p>He says the sea has changed more in those years than the island has, and that the
          winter storms come later and hit harder than they used to.</p>
      </div></div><div class="rail">Advertisement</div></div></div>
      <div class="ad-slot">Advertisement</div>
      <div class="chunk"><div class="grid"><div class="column"><div class="body-text">
        <p>The island's school has eleven pupils this year, two more than last, and the teacher
          counts each new family that arrives as a small victory for the place.</p>
        <p>Without the ferry none of them would stay, she says, because the island grows
          almost nothing and everything else has to come across the water.</p>
      </div></div><div class="rail">Advertisement</div></div></div>
      <div class="ad-slot">Advertisement</div>
      <div class="chunk"><div class="grid"><div class="column"><div class="body-text">
        <p>Next year the company plans a bigger boat, which the islanders welcome and the
          captain does not, since he will have to learn the crossing all over again, at his
          age, with a crew he has not chosen and a timetable written by people on the mainland.</p>
      </div></div></div></div>
      <div class="chunk"><div class="grid"><div class="column"><div class="body-text">
        <p>Tags: Islands, Ferries, Travel</p>
      </div></div></div></div>
      <aside><div class="body-text"><p>More stories about islands and the boats that serve
        them, chosen for you by our editors from everything we have published.</p></div></aside>
    </main>
  </body>
</html>
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/page/test_page_script.py`
Expected: `1 failed, 41 passed`: `test_a_body_split_over_containers_is_read_whole`: only the first chunk's four paragraphs are read.

- [x] **Step 3: Implement** in `page/extract.ts`

```diff
--- a/page/extract.ts
+++ b/page/extract.ts
@@ -56,12 +56,24 @@
 const ORIGIN = "data-lector-origin";
 // Prose is a run of at least this many words that ends a sentence.
 const PROSE_WORDS = 12;
+// A later container like the body's is read when its paragraphs of prose hold this many words.
+const CONTINUED_WORDS = 40;
+// Names of what sits beside an article rather than in it.
+const COMMENT = /comment|repl(y|ies)|discussion|disqus/i;
+const RELATED =
+  /related|recommend|more-?from|most-?(read|viewed|popular)|read-?next|trending|you-?may-?like/i;
+const FOOTER = /footer|colophon|site-?info/i;
+const BESIDE = "nav, aside, footer, [role=navigation], [role=complementary]";
 
 const words = (text: string): number =>
   text.split(" ").filter((word) => /[\p{L}\p{N}]/u.test(word)).length;
 
 const tokens = (text: string): string[] => text.match(/[\p{L}\p{N}]+/gu) ?? [];
 
+function names(element: Element): string {
+  return `${element.getAttribute("class") ?? ""} ${element.id}`;
+}
+
 /** At least PROSE_WORDS words with a sentence ending in them, which a name, an address or a
  * link's title lacks. A citation mark at the end doesn't count. */
 function isProse(text: string): boolean {
@@ -72,6 +84,18 @@
   );
 }
 
+/** Whether an element sits in comments, related links, a footer or navigation. */
+function besideArticle(element: Element): boolean {
+  for (let at: Element | null = element; at !== null && at !== document.body; ) {
+    const name = names(at);
+    if (COMMENT.test(name) || RELATED.test(name) || FOOTER.test(name) || at.matches(BESIDE)) {
+      return true;
+    }
+    at = at.parentElement;
+  }
+  return false;
+}
+
 /** Each run of text in one block, so a block's own text around nested blocks (a list item's
  * text above its sub-list) is a piece of its own, and a `<br>` ends one. */
 function runs(content: Element): Run[] {
@@ -153,6 +177,7 @@
   recoverCut(found, pieces, shown, stream, visible);
   let body = pieces.filter((piece) => piece !== null);
   body = describedInstead(body, shown, article.excerpt) ?? body;
+  body = withContinuedBody(body, stream, visible);
   const blocks: Block[] = [];
   for (const piece of body) {
     if (piece.hidden) continue;
@@ -243,4 +268,65 @@
   if (at < 0) return null;
   const end = shown.map[at + description.length - 1] + 1;
   return [{ start: shown.map[at], end, text: description }];
+}
+
+/** Puts added pieces among the body's, in page order. */
+function merged(body: Piece[], added: Piece[]): Piece[] {
+  return added.length === 0 ? body : [...body, ...added].sort((a, b) => a.start - b.start);
+}
+
+/** Whether any piece overlaps the stream span [start, end). */
+function covered(body: Piece[], start: number, end: number): boolean {
+  return body.some((piece) => piece.start < end && start < piece.end);
+}
+
+/** Some sites split an article over several containers of one tag and class, with ads between
+ * them, and Readability takes only the first. The container holding most of the body's pieces
+ * is the model, and each later visible container with its tag and class is read too, when its
+ * paragraphs of prose hold CONTINUED_WORDS words and it isn't beside the article. Text already
+ * found isn't read again. */
+function withContinuedBody(body: Piece[], stream: Stream, visible: Visible): Piece[] {
+  const read = body.filter((piece) => !piece.hidden);
+  const counts = new Map<Element, number>();
+  for (const piece of read) {
+    const holder =
+      stream.nodes[piece.start].parentElement?.closest("p, li, h2, h3, h4, h5, h6, blockquote, pre")
+        ?.parentElement ?? null;
+    if (holder === null || (holder.getAttribute("class") ?? "").trim() === "") continue;
+    counts.set(holder, (counts.get(holder) ?? 0) + 1);
+  }
+  let model: Element | null = null;
+  let most = 1;
+  for (const [holder, n] of counts) {
+    if (n > most) {
+      model = holder;
+      most = n;
+    }
+  }
+  if (model === null) return body;
+  const first = stream.nodes[read[0].start];
+  const seen = new Set(body.map((piece) => piece.text));
+  const added: Piece[] = [];
+  for (const holder of document.body.getElementsByTagName(model.localName)) {
+    if (holder.getAttribute("class") !== model.getAttribute("class") || !visible(holder)) continue;
+    if (!(first.compareDocumentPosition(holder) & Node.DOCUMENT_POSITION_FOLLOWING)) continue;
+    const span = besideArticle(holder) ? null : spanOf(stream, holder);
+    if (span === null || covered(body, span[0], span[1])) continue;
+    const prose = [...holder.querySelectorAll("p")]
+      .filter((p) => visible(p))
+      .map((p) => words(collapse(p.textContent ?? "")))
+      .filter((n) => n >= PROSE_WORDS)
+      .reduce((sum, n) => sum + n, 0);
+    if (prose < CONTINUED_WORDS) continue;
+    let cursor = span[0];
+    for (const run of runs(holder)) {
+      if (!visible(run.element) || seen.has(run.text)) continue;
+      seen.add(run.text);
+      const at = stream.text.indexOf(run.text, cursor);
+      if (at < 0 || at + run.text.length > span[1]) continue;
+      cursor = at + run.text.length;
+      added.push({ start: at, end: cursor, text: run.text });
+    }
+  }
+  return merged(body, added);
 }
```

- [x] **Step 4: Run the gates**

Run: the six gates.
Expected: `404 passed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `66 files already formatted` (scratch 65, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 13 files … No fixes applied.`

- [x] **Step 5: Commit (owner)** — `Read later containers of the body's tag and class when they hold prose`

## Task 5: Headings Readability dropped are read

Readability drops an element whose class says "header" (Substack's `header-anchor-post`), a heading boxed with a link (Wikipedia's "[edit]") and a first heading it takes for a repeat of the title. A visible heading inside the element holding the whole body is read when no more than 3 unread words lie between it and the next piece, unless it is mostly link text, is the page's first visible `<h1>` (the header finder's headline, in slice 5) or repeats the title.

- [x] **Step 1: Write the failing test**

`tests/page/test_page_script.py`:

```diff
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -285,6 +285,21 @@
     ]
 
 
+def test_headings_readability_dropped_are_read(page: Page) -> None:
+    """Substack's headings have a class saying "header", so Readability drops them. A repeat
+    of the title, a heading that is a link to another page, and one with a share bar between it
+    and the text stay unread."""
+    open_fixture(page, "headings.html")
+    inject(page)
+    assert [text[:30] for text in paragraphs(init(page))] == [
+        "Dr. Ada Park walked the rows a",
+        "Where the trees came from",
+        "Mr. Lee had planted them in 19",
+        "Most of his neighbours sold up",
+        "Russets and Bramleys, mostly, ",
+    ]
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
```

`tests/page/fixtures/headings.html` (new): Substack's dropped headings, one repeating the title, a linked heading and one with a share bar after it.

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>The Quiet Orchard</title>
  </head>
  <body>
    <article>
      <h1>The Quiet Orchard</h1>
      <div class="post">
        <h2 class="header-anchor-post">The Quiet Orchard</h2>
        <p>Dr. Ada Park walked the rows at dawn, counting the trees that still bore fruit after
          thirty years without anyone to prune them or pick what they grew.</p>
        <h2 class="header-anchor-post">Where the trees came from</h2>
        <p>Mr. Lee had planted them in 1961, when the valley was still farmland and every
          family on the road kept a few rows of apples for the winter.</p>
        <h3 class="header-link"><a href="/other">Another orchard you might like</a></h3>
        <p>Most of his neighbours sold up long ago, and their orchards went under houses, but
          he kept his and left it to the trust when he died.</p>
        <h2 class="header-anchor-post">What grows there now</h2>
        <div class="social-share-bar">Share this story with your friends and family today</div>
        <p>Russets and Bramleys, mostly, with a few pears along the wall that nobody can name,
          and which Park thinks are older than the orchard itself.</p>
      </div>
    </article>
  </body>
</html>
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/page/test_page_script.py`
Expected: `1 failed, 42 passed`: `test_headings_readability_dropped_are_read`: "Where the trees came from" isn't read.

- [x] **Step 3: Implement** in `page/extract.ts`

```diff
--- a/page/extract.ts
+++ b/page/extract.ts
@@ -58,6 +58,9 @@
 const PROSE_WORDS = 12;
 // A later container like the body's is read when its paragraphs of prose hold this many words.
 const CONTINUED_WORDS = 40;
+// A dropped heading is read when no more than this many unread words lie between it and the
+// body's next piece.
+const HEADING_GAP_WORDS = 3;
 // Names of what sits beside an article rather than in it.
 const COMMENT = /comment|repl(y|ies)|discussion|disqus/i;
 const RELATED =
@@ -82,6 +85,20 @@
     words(bare) >= PROSE_WORDS &&
     (/[.!?]["”’)]?$/.test(bare) || /[a-z][.!?]["”’)]? [A-Z]/.test(bare))
   );
+}
+
+/** Whether two lines of text say the same, or one starts the other, ignoring case, quote marks
+ * and closing punctuation. */
+function similar(a: string, b: string): boolean {
+  const norm = (text: string) =>
+    collapse(text)
+      .toLowerCase()
+      .replace(/['"‘’“”]/g, "")
+      .replace(/[\s.:;,!?]+$/, "");
+  const x = norm(a);
+  const y = norm(b);
+  if (x === "" || y === "") return false;
+  return x === y || (x.length > 15 && y.startsWith(x)) || (y.length > 15 && x.startsWith(y));
 }
 
 /** Whether an element sits in comments, related links, a footer or navigation. */
@@ -178,6 +195,7 @@
   let body = pieces.filter((piece) => piece !== null);
   body = describedInstead(body, shown, article.excerpt) ?? body;
   body = withContinuedBody(body, stream, visible);
+  body = withRestoredHeadings(body, shown, stream, visible, article.title);
   const blocks: Block[] = [];
   for (const piece of body) {
     if (piece.hidden) continue;
@@ -326,7 +344,69 @@
       if (at < 0 || at + run.text.length > span[1]) continue;
       cursor = at + run.text.length;
       added.push({ start: at, end: cursor, text: run.text });
+    }
+  }
+  return merged(body, added);
+}
+
+/** Readability drops some of an article's own headings: any element whose class says "header"
+ * (Substack's `header-anchor-post`), a heading boxed with a link (Wikipedia's "[edit]"), and a
+ * first heading it takes for a repeat of the title. A visible heading inside the element that
+ * holds the whole body is read when it leads into the body: no more than HEADING_GAP_WORDS
+ * shown words, other such headings aside, lie between it and the next piece. One that is
+ * mostly link text (a related article's title), the page's first h1 or a repeat of the title
+ * isn't. */
+function withRestoredHeadings(
+  body: Piece[],
+  shown: Shown,
+  stream: Stream,
+  visible: Visible,
+  title: string | null | undefined,
+): Piece[] {
+  const read = body.filter((piece) => !piece.hidden);
+  if (read.length < 2) return body;
+  let container: Element | null = stream.nodes[read[0].start].parentElement;
+  for (const piece of read) {
+    const live = stream.nodes[piece.start].parentElement;
+    while (container !== null && live !== null && !container.contains(live)) {
+      container = container.parentElement;
     }
   }
+  if (container === null || container === document.body || container === document.documentElement) {
+    return body;
+  }
+  // The page's first visible h1 is its title, which is read as the headline.
+  const titleHeading = [...document.body.querySelectorAll("h1")].find((h) => visible(h));
+  const candidates: Piece[] = [];
+  for (const heading of container.querySelectorAll("h1, h2, h3, h4, h5, h6")) {
+    if (heading === titleHeading || !visible(heading) || besideArticle(heading)) continue;
+    const span = spanOf(stream, heading);
+    if (span === null || covered(body, span[0], span[1])) continue;
+    const [from, to] = shownSpan(shown, span[0], span[1]);
+    const text = shown.text.slice(from, to);
+    const linked = [...heading.querySelectorAll("a[href]")].reduce(
+      (n, a) => n + words(collapse(a.textContent ?? "")),
+      0,
+    );
+    if (linked >= 0.8 * words(text) || (title != null && similar(text, title))) continue;
+    candidates.push({ start: span[0], end: span[1], text });
+  }
+  // Shown words in the stream span [from, to) that no candidate holds.
+  const gapWords = (from: number, to: number) => {
+    const [start, end] = shownSpan(shown, from, to);
+    let n = 0;
+    let inWord = false;
+    for (let i = start; i < end; i++) {
+      if (covered(candidates, shown.map[i], shown.map[i] + 1)) continue;
+      const space = shown.text[i] === " ";
+      if (!space && !inWord) n++;
+      inWord = !space;
+    }
+    return n;
+  };
+  const added = candidates.filter((candidate) => {
+    const next = read.find((piece) => piece.start >= candidate.end);
+    return next !== undefined && gapWords(candidate.end, next.start) <= HEADING_GAP_WORDS;
+  });
   return merged(body, added);
 }
```

- [x] **Step 4: Run the gates**

Run: the six gates.
Expected: `405 passed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `66 files already formatted` (scratch 65, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 13 files … No fixes applied.`

- [x] **Step 5: Commit (owner)** — `Read headings Readability dropped when they lead into the body`

## Task 6: Each of the owner's articles reads the body its verdict reads

The corpus check D2 settled. It passes as soon as it lands, since Tasks 1–5 built what it checks; at Task 1's code it failed on 9 of the 31 (see *What was verified*).

- [x] **Step 1: Write the test** in `tests/page/test_corpus_verdicts.py` (new)

```python
"""Each of the owner's captures that they judged an article reads every piece of body their
verdict reads, in order. Text read besides it (the header, captions, reference lists) isn't
checked here. Skipped when there are no verdicts: data/ is gitignored."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from corpus import captures, load, replay
from playwright.sync_api import Page
from test_page_script import init, inject, texts

# The owner kept this verdict as saved, though the extractor reads it differently, since they
# weren't sure what is right for a book on the Internet Archive.
KEPT_AS_SAVED = {"brickle-7134"}


def verdict(directory: Path) -> Any:
    return json.loads((directory / "verdict.json").read_text(encoding="utf-8"))


ARTICLES = [
    pytest.param(
        directory,
        id=directory.name,
        marks=[pytest.mark.xfail(strict=True, reason="kept as saved")]
        if directory.name in KEPT_AS_SAVED
        else [],
    )
    for directory in captures()
    if (directory / "verdict.json").exists() and verdict(directory)["article"]
]


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text)


def find(run: list[str], within: list[str], start: int) -> int:
    """Where the run of words first occurs in `within` at or after start, or -1."""
    for at in range(start, len(within) - len(run) + 1):
        if within[at : at + len(run)] == run:
            return at
    return -1


@pytest.mark.skipif(not ARTICLES, reason="no verdicts in data/corpus")
@pytest.mark.parametrize("directory", ARTICLES)
def test_a_capture_reads_the_body_its_verdict_reads(page: Page, directory: Path) -> None:
    capture = load(directory)
    replay(page, capture.url, capture.html)
    inject(page)
    read = words(" ".join(texts(init(page))))
    unread: list[str] = []
    position = 0
    for item in verdict(directory)["read"]:
        if item["role"] != "body":
            continue
        run = words(item["text"])
        at = find(run, read, position)
        if at < 0:
            unread.append(item["text"][:80])
        else:
            position = at + len(run)
    assert unread == []
```

- [x] **Step 2: Run it**

Run: `uv run pytest tests/page/test_corpus_verdicts.py`
Expected: `31 passed, 1 xfailed`

- [x] **Step 3: Run the gates**

Run: the six gates.
Expected: `436 passed, 1 xfailed, 3 warnings`; ruff `All checks passed!`; `67 files already formatted` (scratch 66, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 13 files … No fixes applied.`

- [x] **Step 4: Commit (owner)** — `Check that each of the owner's articles reads the body its verdict reads`

## Task 7: Close out the slice

- [x] **Review the slice's diffs end to end** (agent), against spec §4.1 steps 1–2 and the Slice 4 entry, and sweep this plan and the spec for anything deferred without a home.
- [x] **The smoke script in real Safari** (owner says when): `uv run python scripts/smoke_safari.py`. It opens its own window on the article fixture, checks `init` against the new contract example, a tick and `destroy`, and closes the window. Expected: "Smoke test passed." It is the first run of Readability and the alignment in Safari itself.
- [x] **Amend the spec** (agent): §4.1 step 2, pieces placed in the visible text but kept as stream spans, a hidden piece bounding its neighbours; §4.1's corpus, `sentences.json` no longer compared; §4.2 invariant 3, the text with whitespace collapsed, and invariant 4, the range check leaving out `script`, `style`, `noscript` and `template`; §7, this slice's deferrals marked done and the footnote join homed to slice 6, the capture scripts' `sentences.json` to the next slice touching them; §9's Readability-slice questions settled (no normalization but whitespace, UTF-16 throughout, default options, the timing above).
- [x] **README** (agent): the *Development* section's corpus paragraph names `tests/page/test_corpus_verdicts.py` beside the replay test.
- [x] **AGENTS.md stack notes** (agent): a replay's layout fetches the page's web fonts and lazy images, so a request check on a replay can't isolate the page script's own; Readability keeps `<sup>`.
- [x] **Write the slice index's Result note and tick this plan's boxes** (agent).
- [ ] **Merge (owner):** `git checkout main && git merge phase2-slice4-readability`

## Done when

- The 128 captures replay with the page left as it was and every sentence's range showing its text; the owner's 31 checked articles each read their verdict's body in order, and brickle-7134 fails as expected.
- The fixtures read as their tests say, each body step with its own.
- The smoke script passes in real Safari, when the owner says to run it.
- All six gates are green: 436 passed and 1 expected failure, ruff clean, 67 files formatted, basedpyright 0 errors, tsc clean, Biome 13 files.

## Self-review

- **Spec coverage.** §4.1 step 1 (Readability on a numbered copy): Tasks 1 and 2. Step 2's stream and best fit: Task 1; hidden placement and recovery: Task 2; the description: Task 3; restored headings and the continued body: Tasks 5 and 4. Steps 3–5 (header, skip rules, no article) and unplaced sentences are slice 5's. §4.2 invariant 1 on replays and invariant 4 on fixtures and corpus: Task 1; invariant 5: Task 1's fixture test. §6's alignment and corpus checks: Tasks 1 and 6. §9's Readability-slice questions: decision 5 and *What was verified*, written into §9 in Task 7.
- **The index's tests.** `<br>` text and a sub-list: Task 1. Alignment on every fixture and capture: the highlight tests and the replay test. The DOM-unchanged test on replays: the replay test. The corpus against `verdict.json`: Task 6. The `sentences.json` decision: decision 1.
- **Names across tasks.** `Block`, `extract()` and `rangeOf(blocks, sentence)` keep their signatures, so `main.ts` doesn't change. `Piece`, `Run`, `Visible`, `shownSpan`, `between`, `merged` and `covered` are each introduced once and used by later tasks under the same names.
- **Deferred, with homes:** the footnote join to slice 6; the header, skip rules, no-article rule and the 16 "not an article" verdicts to slice 5; whether the capture scripts keep writing `sentences.json` to the next slice touching them.
