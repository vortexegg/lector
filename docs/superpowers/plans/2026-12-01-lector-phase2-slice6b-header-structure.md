# Lector Phase 2 · Slice 6b — Header and page structure: Plan

The header finder was tuned on the owner's 48 bookmarks, and the owner's first listening walk on nine live public pages (2026-12-01) found it failing on most of them: a byline or date on the page left unread while a copy from the page's metadata is read with nothing to highlight, a site title read as the headline, and a sidebar read as the post. (A pop-up read straight after the headline was reported too; it is pinned, below.) This slice settles what is read there in an interactive design session on whole pages, as slice 3 did, and then lands the agreed rules in the page script through the approval gate. Before the session, three small gated tasks make the captures able to show what the session needs: a capture keeps the page's JSON-LD and records which boxes are fixed or sticky, stops recording `sentences.json`, and can be taken of one page in the owner's Safari. Re-renders, navigations and dialogs are slice 7's; tabs are slice 8's.

Source of truth for the design is [the spec](../specs/2026-11-12-lector-phase-2-reading-any-article-design.md) §5.1 (what gets read; the header finder's rules) and §7 (the capture-script items homed to "the next slice that touches" them); the slice's scope is the Slice 6b entry in [the index](2026-11-12-lector-phase2-slices.md); the walk's findings are the roadmap's *Header and page-structure failures on live public pages*. The extraction session's prototype ([prototypes/extraction](../../../prototypes/extraction/README.md)) holds the review view this session reuses.

Branch: `phase2-slice6b-header-structure`, off `main` at `08a7fae`. (`main` was 2 commits ahead of `origin/main`, the slice's index and roadmap entries, so there was nothing to pull.)

The plan has three parts. **Part 1** (Tasks 1–3) is gated code, written out in full below. **Part 2** is the design session, ungated, under `prototypes/header/`. **Part 3** is the gated tasks that land the session's rules; they are written into this plan after the session, verified in scratch like Part 1, and presented for sign-off before they are built.

## Global constraints

- **Files touched in Part 1, and only these:** `page/capture.ts`, `scripts/corpus.py`, `scripts/capture_corpus.py`; `tests/page/fixtures/overlaid.html` (new), `tests/page/test_capture.py`, `tests/test_corpus.py`, `tests/test_capture_corpus.py`. Part 3 names its own. Then the agent's docs: this plan, the spec, the slice index, the roadmap, AGENTS.md.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in the order each task lists them (tests first). A new file is one Write. A changed file is shown as a diff, which `git apply` takes, so the scratch copy can be rebuilt from this plan alone; a file changed in several places is one whole-file Write, checked with `cmp` against the scratch-verified copy first.
- **The session is ungated and outside the app.** Everything it builds is under `prototypes/header/`, with its own `package.json` and build, and nothing the gates cover changes during it. It is committed at the session's end on the owner's say-so.
- **Article text stays in `data/`.** Results go to `data/header/`, verdicts to `data/corpus/<id>/verdict.json`; anything quoted in chat from a capture is short.
- **The owner's Safari is the owner's.** The agent never drives it. The Safari capture in Step 2 and the walk in Part 3 are owner-run, each step listed in the chat turn. The review server listens on `127.0.0.1` only.

## Decisions made before planning

1. **A1: the session judges captures, in slice 3's review view, extended** (owner, 2026-12-01). A capture holds still while it is judged and a test can replay it; a live page changes under its verdict (the New Yorker's already has). Replaying the nine walk pages' captures with today's page script reproduces seven of the owner's nine reports (below, *What was verified*). The two it can't show need the next two decisions.
2. **A capture keeps the page's JSON-LD** (owner, 2026-12-01, with A1). It is data, not code (a `<script type="application/ld+json">` never runs), and Readability reads it for the title, byline, date and description, which the header finder uses to find the headline and the byline on the page. A capture without it isn't the page the owner's Safari read. The public set is retaken with it (Step 1); the owner's 48 captures are not, since their verdicts are bound to their text, and they keep reading as they do.
3. **B2: verdicts for the nine walk pages, then the public pages the prototype flags, failures first** (owner, 2026-12-01). Pages with no flag stay unjudged, and AGENTS.md's note that the public set is unjudged is narrowed to them at close-out. Every verdict is checked by the verdict test, which already runs on any capture holding one.
4. **C1: the pop-up page is captured in the owner's Safari** (owner, 2026-12-01). The owner remembers it as the Guardian's Nvidia story but isn't sure; it was one of the nine. Loaded fresh in Playwright's WebKit (2026-12-01), the Guardian is the only one of the nine with a visible box over the page when a reading starts: a fixed `aside`, 408 px tall at the window's foot, "Please support us this Giving Tuesday…". WebKit's reading doesn't read it, though the owner's Safari did, so only a capture from Safari can show why. Task 3 lets `capture_corpus.py` take one page by its address, kept as `data/corpus/safari-guardian/`. **Result, then pinned (owner, 2026-12-02):** the capture holds the banner's text with the box not displayed (hidden by `display` and `visibility`; it waits for the page to be idle), so a replay reads none of it. The owner then said the Guardian page shows no pop-up but a randomly loading interstitial inside the article's text, at different places. The report is pinned in the roadmap (*An interstitial inside the Guardian's article text*), to pick up at the start of the misbehaving-pages slice, and this slice makes no rule for pop-ups or overlays. `safari-guardian` stays as a page to judge for its header.
5. **A byline or date is never read from metadata** (owner, 2026-12-01: "never right"); one on the page is found and read where it stands. The rule's reach includes three of the owner's own verdicts, each of which loses one item read with nothing to highlight: [brickle-1286](http://127.0.0.1:8765/#brickle-1286)'s byline "(c) Copyright skillsyouneed.com 2011-2026", [brickle-4332](http://127.0.0.1:8765/#brickle-4332)'s "Kuroshima, Hika" (Nature) and [brickle-4437](http://127.0.0.1:8765/#brickle-4437)'s date "April 11, 2018". The session shows these three pages whole before the verdicts change. A headline read without a highlight (Paul Graham's essays, whose title shows only as an image) isn't covered by the direction and stays unless the session shows otherwise.
6. **A capture records which boxes are fixed or sticky** (agent, proposed with this plan for the owner's sign-off). The session's question for pop-ups is what marks one (spec, slice 6b's entry: a fixed box over the page, a dialog role, a consent or support box by name), and a capture today drops position with the page's style sheets, so a replay can't show a fixed box and no test could pin a rule that uses one. Recording it now, as the display and visibility marks are, means the public set is retaken once rather than twice. A replay re-applies it (`position: fixed !important`), so the page script sees in a replay what it sees live. Dropping it costs nothing if the session settles on a rule that doesn't need it.
7. **Two capture-script items homed here by spec §7** (from slice 4 and slice 3's retakes): captures stop recording `sentences.json` (nothing reads it; the capture no longer runs the page script at all), and a capture refuses a tab still at `about:blank`. Old captures keep their `sentences.json`, which `load` ignores.
8. **The prototype copies the page script rather than composing it** (agent; prototypes/README: copy-and-fixture is right when the session changes the components themselves). `prototypes/header/page/` starts as a copy of `page/` at Task 3's commit, with a debug export of every piece (role, rule, stream span, placed or not) and the page's metadata, and the session edits it. The review server and page are slice 3's, copied and extended. Part 3 ports the agreed behaviour back into `page/` through the gate.

## What was verified before this plan was written

Every line of code in Part 1 was applied to a disposable copy of the repo at `08a7fae` and run there, task by task, each task's tests run red before its code, with the corpus under `data/` linked in so the corpus tests ran. Each **Expected:** line was observed in that copy. The copy lacks this plan file, which `ruff format --check` counts, so the real tree's "files already formatted" is the scratch figure plus one; the figures below already include it.

Specifically checked, rather than assumed:

- **The gates on `main` at `08a7fae`:** 580 passed and 2 expected failures, ruff clean, 71 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.
- **What the nine walk pages' captures read today** (each replayed with the real page script, the opening sentences, "unplaced" marking a sentence with nothing to highlight):
  - [public-16](http://127.0.0.1:8765/#public-16) (Ars Technica): "Too slow" (the section label), the headline, the standfirst, the date; the author on the page isn't read.
  - [public-28](http://127.0.0.1:8765/#public-28) (The Conversation, weather): "Jonas Gamso" unplaced, from the `<meta name="author">` a capture keeps; the date on the page isn't read.
  - [public-29](http://127.0.0.1:8765/#public-29) (The Conversation, Walmart): "Vivek Astvansh" unplaced; the three names and the date on the page aren't read.
  - [public-40](http://127.0.0.1:8765/#public-40) (Julia Evans): "Julia Evans" unplaced.
  - [public-42](http://127.0.0.1:8765/#public-42) (Simon Willison): "Simon Willison's Weblog" read as the headline, then "Simon Willison" unplaced.
  - [public-47](http://127.0.0.1:8765/#public-47) (kottke.org): the title unplaced, then six sidebar lines ("This site is made possible by member support."…) as the post.
  - [public-70](http://127.0.0.1:8765/#public-70) (Google, Gemini 4): the date, "Koray Kavukcuoglu" unplaced, then "16 min read" and "Listen to article".
  - [public-11](http://127.0.0.1:8765/#public-11) (The New Yorker): 5 sentences, none of them the article.
  - [public-00](http://127.0.0.1:8765/#public-00) (The Guardian): reads right; the capture (WebKit, 2026-11-18) has no pop-up in it.
- **What captures hold today:** none of the nine holds JSON-LD (every `<script>` is removed); `<meta>` tags are kept, which is why a replay still reads an author from metadata.
- **The pop-up survey** (decision 4): each of the nine loaded live in Playwright's WebKit at 1280×900, 4 s after load, listing fixed and sticky boxes and dialogs holding 30 or more characters. Besides the Guardian's `aside`: consent dialogs not shown (public-11, public-16), sticky navigation bars (public-11, public-16, public-70) and Google's sticky "In this article" sidebar (public-70), kottke's hidden comment modals; none visible over the text, and none read but two lines of kottke's that also occur outside its modals.
- **Readability reads JSON-LD** from the document it is given (`_getJSONLD`, `@mozilla/readability` 0.6.0, unless `disableJSONLD`), and the page script gives it a clone of the page, so JSON-LD kept in a capture reaches it in a replay.
- **The new fixture shows the session's two problems on its own:** read live, `overlaid.html` reads "Mara Quill" and "November 30, 2026" from its JSON-LD, unplaced, and its fixed appeal box as the last paragraph. It is only a capture fixture here; Part 3 may reuse it.
- **No test or tool other than the prototypes reads `sentences.json` or `Capture.sentences`**: `prototypes/extraction/run.py` does (slice 3's flag for "the first phase read differently"), so it stops working after Task 2; it isn't rerun, and Step 3 doesn't need it.
- **The capture script's tests never open the owner's brickle library:** before Task 3, argparse rejects `--url` before the library is read; after it, the `--url` path doesn't read it.

---

# Part 1 — Captures that show what the session needs

## Task 1: A capture keeps the page's JSON-LD and which boxes are fixed or sticky

A replay is meant to be the page the owner's Safari read. Without the page's JSON-LD, Readability finds a different title and byline than it did live, so the header finder starts from different hints; without positions, a pop-up fixed over the page is just another box in the flow, and no rule about it could be tested. This task keeps both.

- [x] **Step 1: Write the fixture** `tests/page/fixtures/overlaid.html` (new)

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>The Lighthouse Log</title>
    <script type="application/ld+json">
      {"@context": "https://schema.org", "@type": "NewsArticle", "headline": "The Lighthouse Log",
       "author": {"@type": "Person", "name": "Mara Quill"}, "datePublished": "2026-11-30T09:00:00Z"}
    </script>
    <script>window.fixtureScriptRan = true;</script>
    <style>
      .masthead { position: sticky; top: 0; }
      .appeal { position: fixed; bottom: 0; left: 0; right: 0; }
    </style>
  </head>
  <body>
    <header class="masthead"><p>The Harbour Gazette</p></header>
    <main>
      <article>
        <h1>The Lighthouse Log</h1>
        <p>For forty years the keeper wrote one line in the log each night, whatever the weather.</p>
        <p>Most nights the line was about the wind. Some nights it was about the ships that passed
          close to the rocks, and once it was about a whale.</p>
        <p>The log is now in the town museum, open at the page for the night of the great storm.</p>
      </article>
    </main>
    <div class="appeal"><p>Keep the harbour's stories coming: give what you can this winter.</p></div>
  </body>
</html>
```

- [x] **Step 2: Write the failing tests** in `tests/page/test_capture.py`

```diff
diff --git a/tests/page/test_capture.py b/tests/page/test_capture.py
index 922c387..1be3536 100644
--- a/tests/page/test_capture.py
+++ b/tests/page/test_capture.py
@@ -105,7 +105,7 @@ def test_a_style_sheet_can_show_what_the_pages_own_rule_hides(page: Page) -> Non
 
 
 @pytest.mark.parametrize(
-    "name", ["article.html", "no-article.html", "styled.html", "overridden.html"]
+    "name", ["article.html", "no-article.html", "styled.html", "overridden.html", "overlaid.html"]
 )
 def test_a_captured_fixture_replays_as_it_read_live(page: Page, name: str) -> None:
     opened = read_opened(page, name)
@@ -145,6 +145,33 @@ def test_a_capture_leaves_out_scripts_and_event_handler_attributes(page: Page) -
     assert "Tell a friend" in html
 
 
+def test_a_capture_keeps_the_pages_json_ld_and_no_other_script(page: Page) -> None:
+    open_fixture(page, "overlaid.html")
+    html = capture(page)["html"]
+    assert html.count("<script") == 1
+    assert '<script type="application/ld+json">' in html
+    assert "fixtureScriptRan" not in html
+
+
+def test_a_replay_has_the_json_ld_and_the_boxes_fixed_or_sticky_on_the_page(page: Page) -> None:
+    """Readability reads a page's JSON-LD for its title, author and date, and a box fixed over
+    the page is placed by its position, which the page's style sheets set."""
+    open_fixture(page, "overlaid.html")
+    replayed = page.context.new_page()
+    replay(replayed, f"{SITE}/overlaid.html", capture(page)["html"])
+    author = replayed.evaluate(
+        """() => JSON.parse(
+            document.querySelector("script[type='application/ld+json']").textContent
+        ).author.name"""
+    )
+    assert author == "Mara Quill"
+    positions = replayed.evaluate(
+        """() => [".masthead", ".appeal", "article"].map(
+            (selector) => getComputedStyle(document.querySelector(selector)).position)"""
+    )
+    assert positions == ["sticky", "fixed", "static"]
+
+
 def test_capturing_leaves_the_page_as_it_was(page: Page) -> None:
     open_fixture(page, "styled.html")
     before = page.evaluate(SNAPSHOT)
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest -q tests/page/test_capture.py`
Expected: FAIL, 3 failed and 16 passed: `overlaid.html` replays without its two unplaced sentences (`At index 2 diff: … != {'t': 'Mara Quill', 'p': 2, 'unplaced': True}`), the capture holds no `<script` (`assert 0 == 1`), and the replay has no JSON-LD (`TypeError: null is not an object`).

- [x] **Step 4: Implement** in `page/capture.ts`

```diff
diff --git a/page/capture.ts b/page/capture.ts
index d5b4b2e..e746eff 100644
--- a/page/capture.ts
+++ b/page/capture.ts
@@ -1,16 +1,20 @@
 // Captures the page as HTML that replays offline with the same text showing. The page's own
 // style sheets and scripts won't load in a replay, so the copy records each element's computed
-// display and visibility as attributes, re-applied by style rules, and leaves out scripts and
-// event-handler attributes. It reads the live page and changes nothing in it. The build calls
-// `capture()` and makes its answer, as JSON, the script's completion value.
+// display, visibility and fixed or sticky position as attributes, re-applied by style rules, and
+// leaves out scripts and event-handler attributes. It keeps the page's JSON-LD, which is data
+// that Readability reads, not code. It reads the live page and changes nothing in it. The build
+// calls `capture()` and makes its answer, as JSON, the script's completion value.
 
 const HIDDEN = "data-lector-hidden";
 const SHOWN = "data-lector-shown";
 const DISPLAY = "data-lector-display";
+const POSITION = "data-lector-position";
 const RULES =
   `[${HIDDEN}=display] { display: none !important; }` +
   ` [${HIDDEN}=visibility] { visibility: hidden !important; }` +
-  ` [${SHOWN}] { visibility: visible !important; }`;
+  ` [${SHOWN}] { visibility: visible !important; }` +
+  ` [${POSITION}=fixed] { position: fixed !important; }` +
+  ` [${POSITION}=sticky] { position: sticky !important; }`;
 
 /** The page as HTML, and where that HTML, read back, first differs from the page (null when
  * it doesn't). A script can arrange elements in ways HTML can't express, such as a box
@@ -39,8 +43,14 @@ export function capture(): { html: string; differsAt: string | null } {
     }
     if (style.visibility === "hidden") copies[index].setAttribute(HIDDEN, "visibility");
     else if (style.visibility === "visible") copies[index].setAttribute(SHOWN, "");
+    // A box fixed over the page, or stuck to an edge as it scrolls, such as a pop-up.
+    if (style.position === "fixed" || style.position === "sticky") {
+      copies[index].setAttribute(POSITION, style.position);
+    }
   });
-  for (const script of copy.querySelectorAll("script")) script.remove();
+  for (const script of copy.querySelectorAll("script:not([type='application/ld+json'])")) {
+    script.remove();
+  }
   // Event handlers such as `onerror` would run the page's code in a replay.
   for (const element of copy.querySelectorAll("*")) {
     for (const name of element.getAttributeNames()) {
```

- [x] **Step 5: Run the gates**

Run: `uv run pytest -q tests/page/test_capture.py`, then all six gates.
Expected: 19 passed; then 583 passed and 2 expected failures, ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

- [x] **Step 6: Commit (owner)** — `Keep a page's JSON-LD and its fixed and sticky boxes in a capture`

## Task 2: Captures stop recording what the page script read, and refuse a blank tab

`sentences.json` recorded what the first phase's extractor read on the live page; slice 4 replaced that extractor, and nothing has read the file since. A capture no longer runs the page script at all. A tab that never left `about:blank` is now a failure rather than a saved blank page (one of slice 3's retakes saved one twice).

- [x] **Step 1: Write the failing tests** in `tests/test_corpus.py`

```diff
diff --git a/tests/test_corpus.py b/tests/test_corpus.py
index 2ddef39..00349e3 100644
--- a/tests/test_corpus.py
+++ b/tests/test_corpus.py
@@ -30,18 +30,20 @@ CAPTURE = Capture(
     settled=True,
     differs_at=None,
     html="<!DOCTYPE html><html><body><p>Words.</p></body></html>",
-    sentences=[{"t": "Words.", "p": 0}],
 )
 
 
 def test_a_saved_capture_loads_as_it_was(tmp_path: Path) -> None:
     directory = save(CAPTURE, tmp_path)
     assert directory == tmp_path / "public-07"
-    assert sorted(path.name for path in directory.iterdir()) == [
-        "meta.json",
-        "page.html",
-        "sentences.json",
-    ]
+    assert sorted(path.name for path in directory.iterdir()) == ["meta.json", "page.html"]
+    assert load(directory) == CAPTURE
+
+
+def test_a_capture_saved_with_what_was_read_live_loads_without_it(tmp_path: Path) -> None:
+    """Captures taken before the page script's reading stopped being kept still hold it."""
+    directory = save(CAPTURE, tmp_path)
+    (directory / "sentences.json").write_text('[{"t": "Words.", "p": 0}]\n')
     assert load(directory) == CAPTURE
 
 
@@ -149,15 +151,30 @@ def test_a_page_safari_could_not_load_is_a_failure_and_is_not_saved(
     assert captures(tmp_path) == []
 
 
+def test_a_tab_still_blank_is_a_failure_and_is_not_saved(
+    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    monkeypatch.setattr(corpus, "LIMIT_S", 0.5)
+
+    class Blank(Probed):
+        def javascript(self, script: str) -> str | None:
+            if "location.href, document.title" in script:
+                return json.dumps(["about:blank", ""])
+            return super().javascript(script)
+
+    tab = Blank((1.0, "complete", "about:blank", 0))
+    outcome = capture_all([Target("a", "https://a.example/")], tab, "brickle", tmp_path)
+    assert outcome.failed == [("a", "the page never loaded: the tab is still blank")]
+    assert captures(tmp_path) == []
+
+
 @pytest.fixture
 def quick(monkeypatch: pytest.MonkeyPatch) -> None:
     """A page counts as settled after a short quiet spell, so the tests run quickly."""
     monkeypatch.setattr(corpus, "QUIET_S", 0.3)
 
 
-def test_capturing_saves_each_page_with_what_it_read_live(
-    browser: Browser, tmp_path: Path, quick: None
-) -> None:
+def test_capturing_saves_each_page(browser: Browser, tmp_path: Path, quick: None) -> None:
     targets = [
         Target("fixture-article", (FIXTURES / "article.html").as_uri()),
         Target("fixture-styled", (FIXTURES / "styled.html").as_uri()),
@@ -170,11 +187,7 @@ def test_capturing_saves_each_page_with_what_it_read_live(
     assert article.url == article.requested == targets[0].url
     assert article.settled
     assert article.differs_at is None
-    assert article.sentences[0] == {"t": "The Quiet Orchard", "p": 0}
     assert "data-lector-shown" in article.html
-    # The page script was taken off the page before the capture.
-    assert tab.page is not None
-    assert tab.page.evaluate("typeof window.__lector") == "undefined"
 
 
 def test_a_page_captured_before_is_kept(browser: Browser, tmp_path: Path, quick: None) -> None:
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest -q tests/test_corpus.py`
Expected: FAIL at collection, `TypeError: Capture.__init__() missing 1 required positional argument: 'sentences'`. (In scratch, with the change below applied but the blank-tab check left out, the blank-tab test failed on its own as it should: the blank page was captured, and the fake tab's answer couldn't be parsed, `Expecting value: line 1 column 1 (char 0)`.)

- [x] **Step 3: Implement** in `scripts/corpus.py` (several regions: one whole-file Write)

```diff
--- a/scripts/corpus.py
+++ b/scripts/corpus.py
@@ -1,9 +1,10 @@
 """The extraction corpus: pages captured from Safari or WebKit and replayed offline in WebKit.
 
 Each capture is a directory `data/corpus/<id>/` holding `page.html` (the page as the capture
-code copied it), `sentences.json` (what the page script's `init` read on the live page) and
-`meta.json` (where the page came from, and when). `data/` is gitignored: captures hold other
-people's text, and the owner's hold their own browsing.
+code copied it) and `meta.json` (where the page came from, and when). Captures taken before
+2026-12-01 also hold `sentences.json`, what the page script then read on the live page, which
+nothing reads. `data/` is gitignored: captures hold other people's text, and the owner's hold
+their own browsing.
 
 The capture scripts, the page tests and the extraction prototypes all use this module.
 """
@@ -14,12 +15,10 @@
 from dataclasses import asdict, dataclass, field
 from datetime import UTC, datetime
 from pathlib import Path
-from typing import Any, Protocol
+from typing import Protocol
 
 from playwright.sync_api import Browser, BrowserContext, Page, Route
 
-from lector.safari import page_script
-
 CORPUS = Path(__file__).parents[1] / "data" / "corpus"
 # The capture code, bundled from page/capture.ts by `npm run build`.
 CAPTURE_SCRIPT = Path(__file__).with_name("capture.js")
@@ -66,8 +65,6 @@
     # paragraph, and a replay of such a page isn't the page that was read.
     differs_at: str | None
     html: str
-    # The sentences the page script's `init` answered on the live page.
-    sentences: list[Any]
 
 
 class TabGone(Exception):
@@ -115,11 +112,7 @@
     directory = root / capture.id
     directory.mkdir(parents=True, exist_ok=True)
     (directory / "page.html").write_text(capture.html, encoding="utf-8")
-    sentences = json.dumps(capture.sentences, indent=1, ensure_ascii=False)
-    (directory / "sentences.json").write_text(sentences + "\n", encoding="utf-8")
-    meta = {
-        key: value for key, value in asdict(capture).items() if key not in ("html", "sentences")
-    }
+    meta = {key: value for key, value in asdict(capture).items() if key != "html"}
     meta_text = json.dumps(meta, indent=1, ensure_ascii=False)
     (directory / "meta.json").write_text(meta_text + "\n", encoding="utf-8")
     return directory
@@ -127,11 +120,7 @@
 
 def load(directory: Path) -> Capture:
     meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
-    return Capture(
-        **meta,
-        html=(directory / "page.html").read_text(encoding="utf-8"),
-        sentences=json.loads((directory / "sentences.json").read_text(encoding="utf-8")),
-    )
+    return Capture(**meta, html=(directory / "page.html").read_text(encoding="utf-8"))
 
 
 def captures(root: Path = CORPUS) -> list[Path]:
@@ -242,26 +231,21 @@
         if capture.differs_at is not None:
             notes.append(f"its HTML reads back differently from {capture.differs_at}")
         noted = "".join(f" ({note})" for note in notes)
-        print(f"{target.id}: {len(capture.sentences)} sentences{noted}", flush=True)
+        print(f"{target.id}: captured{noted}", flush=True)
     return outcome
 
 
 def capture_one(target: Target, tab: Tab, source: str) -> Capture:
-    """Loads the target in the tab, waits for it to settle, and captures it, with the
-    sentences the page script reads on it."""
+    """Loads the target in the tab, waits for it to settle, and captures it."""
     previous = _origin(tab)
     tab.load(target.url)
     settled = settle(tab, previous)
     url, title = json.loads(_ask(tab, "JSON.stringify([location.href, document.title])"))
+    if url == "about:blank":
+        raise RuntimeError("the page never loaded: the tab is still blank")
     if url.startswith("safari-resource:"):
         # Safari's own error page, shown when the page couldn't be loaded.
         raise RuntimeError(f"Safari couldn't load the page, and showed {url}")
-    if _ask(tab, page_script()) != "ok":
-        raise RuntimeError("the page script didn't load")
-    sentences = json.loads(
-        _ask(tab, "JSON.stringify(window.__lector.init({token: 'corpus'}).sentences)")
-    )
-    _ask(tab, "window.__lector.destroy(), 'ok'")
     captured = json.loads(_ask(tab, capture_script()))
     return Capture(
         id=target.id,
@@ -273,7 +257,6 @@
         settled=settled,
         differs_at=captured["differsAt"],
         html=captured["html"],
-        sentences=sentences,
     )
 
 
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest -q tests/test_corpus.py`, then all six gates.
Expected: 13 passed; then 585 passed and 2 expected failures, ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

- [x] **Step 5: Commit (owner)** — `Stop recording sentences.json in a capture, and refuse a tab still blank`

## Task 3: Capture one page in the owner's Safari by its address

The pop-up showed only in the owner's Safari, so its capture has to come from there. `capture_corpus.py` gains `--url` and `--id`: one page, kept under the name given, with `source` "safari", and the brickle library isn't opened. A dry run names the page and touches nothing.

- [x] **Step 1: Write the failing tests** in `tests/test_capture_corpus.py`

```diff
diff --git a/tests/test_capture_corpus.py b/tests/test_capture_corpus.py
index 3642cf3..c5ddc5a 100644
--- a/tests/test_capture_corpus.py
+++ b/tests/test_capture_corpus.py
@@ -112,6 +112,19 @@ def test_a_dry_run_lists_the_sample(tmp_path: Path, capsys: pytest.CaptureFixtur
     )
 
 
+def test_a_dry_run_of_one_page_names_it(capsys: pytest.CaptureFixture[str]) -> None:
+    assert main(["--url", "https://news.example/story", "--id", "safari-story", "--dry-run"]) == 0
+    assert capsys.readouterr().out == (
+        "safari-story  https://news.example/story\n1 page; Safari wasn't touched.\n"
+    )
+
+
+def test_one_page_needs_the_name_to_keep_it_under(capsys: pytest.CaptureFixture[str]) -> None:
+    with pytest.raises(SystemExit):
+        main(["--url", "https://news.example/story", "--dry-run"])
+    assert "--url needs --id" in capsys.readouterr().err
+
+
 SET_URL = re.compile(
     r'tell application "Safari" to set URL of tab 1 of window id 7 to (".*")', re.S
 )
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest -q tests/test_capture_corpus.py -k one_page`
Expected: FAIL, 2 failed: `error: unrecognized arguments: --url https://news.example/story --id safari-story` (`SystemExit: 2`), and the same for the second, whose message lacks "--url needs --id".

- [x] **Step 3: Implement** in `scripts/capture_corpus.py` (several regions: one whole-file Write)

```diff
diff --git a/scripts/capture_corpus.py b/scripts/capture_corpus.py
index 185ca1c..bb24721 100644
--- a/scripts/capture_corpus.py
+++ b/scripts/capture_corpus.py
@@ -3,6 +3,7 @@ corpus. Only the owner runs this: it reads the brickle library and drives their
 
     uv run scripts/capture_corpus.py --dry-run    # list the sample; Safari isn't touched
     uv run scripts/capture_corpus.py              # capture it
+    uv run scripts/capture_corpus.py --url URL --id NAME   # capture one page, as data/corpus/NAME/
 
 The sample is 50 bookmarks, taken in turn from each year they were saved, at most two from
 any one site, drawn with a fixed seed so every run picks the same ones. Banished bookmarks
@@ -148,24 +149,36 @@ def main(argv: list[str] | None = None) -> int:
     parser.add_argument("--count", type=int, default=COUNT)
     parser.add_argument("--seed", type=int, default=SEED)
     parser.add_argument("--library", type=Path, default=BRICKLE)
+    parser.add_argument("--url", help="capture this one page instead of the sample")
+    parser.add_argument("--id", help="with --url, the name its capture is kept under")
     args = parser.parse_args(argv)
-    chosen = sample(bookmarks(args.library), args.count, seed=args.seed)
-    if args.dry_run:
-        for bookmark in chosen:
-            title = bookmark.title or bookmark.url
-            print(f"{bookmark.year}  brickle-{bookmark.item}  {site(bookmark.url)}  {title}")
-        print(f"{len(chosen)} in the sample; Safari wasn't touched.")
-        return 0
-    targets = [Target(f"brickle-{bookmark.item}", bookmark.url) for bookmark in chosen]
+    if args.url is not None:
+        # One page, as the owner's Safari shows it; the library isn't opened.
+        if args.id is None:
+            parser.error("--url needs --id, the name its capture is kept under")
+        if args.dry_run:
+            print(f"{args.id}  {args.url}\n1 page; Safari wasn't touched.")
+            return 0
+        targets, source = [Target(args.id, args.url)], "safari"
+    else:
+        chosen = sample(bookmarks(args.library), args.count, seed=args.seed)
+        if args.dry_run:
+            for bookmark in chosen:
+                title = bookmark.title or bookmark.url
+                print(f"{bookmark.year}  brickle-{bookmark.item}  {site(bookmark.url)}  {title}")
+            print(f"{len(chosen)} in the sample; Safari wasn't touched.")
+            return 0
+        targets = [Target(f"brickle-{bookmark.item}", bookmark.url) for bookmark in chosen]
+        source = "brickle"
     if {target.id for target in targets} <= {directory.name for directory in captures()}:
-        print("Every bookmark in the sample has been captured.")
+        print("Every page asked for has been captured: delete its directory to take it again.")
         return 0
     if run_applescript('return (application "Safari" is running) as text') != "true":
         print("Safari isn't running: open it, then run this again.", file=sys.stderr)
         return 1
     window = CaptureWindow.open()
     try:
-        outcome = capture_all(targets, window, "brickle")
+        outcome = capture_all(targets, window, source)
     except TabGone:
         print("The capture window was closed, so the run stopped. Run it again to carry on.")
         return 1
```

- [x] **Step 4: Name the new source** in `scripts/corpus.py`

```diff
--- a/scripts/corpus.py
+++ b/scripts/corpus.py
@@ -49,7 +49,8 @@
     """One captured page, as kept in `data/corpus/<id>/`."""
 
     id: str
-    # "brickle" for the owner's bookmarks, "public" for the public set.
+    # "brickle" for the owner's bookmarks, "public" for the public set, "safari" for a page
+    # the owner captured in their Safari by its address.
     source: str
     # The URL asked for, and where the page ended up after any redirect, which is where a
     # replay serves it.
```

- [x] **Step 5: Run the gates**

Run: `uv run pytest -q tests/test_capture_corpus.py`, then all six gates.
Expected: 10 passed; then 587 passed and 2 expected failures, ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

- [x] **Step 6: Commit (owner)** — `Let the Safari capture script take one page by its address`

---

# Part 2 — The design session

## Step 1: Retake the public set (agent)

- [x] Move the current public captures aside, as slice 3's retake did: `mkdir data/corpus-before-jsonld && mv data/corpus/public-* data/corpus-before-jsonld/` (per-command approval).
- [x] Run `uv run scripts/capture_public.py` (about 80 ordinary requests to the public pages, no cookies). Record how many were taken and failed, and which pages now hold JSON-LD and fixed or sticky boxes.
- [x] Run the gates: the replay invariants on the new captures. A page that has changed or gone since 2026-11-18 is reported, not chased; a failure is named before anything else happens.

## Step 2: The Safari capture of the pop-up page (owner)

- [x] The agent lists every step in the chat turn: open the Guardian story in Safari and look for the "support us" box; if it doesn't show, remove theguardian.com's website data (Safari ▸ Settings ▸ Privacy ▸ Manage Website Data…) and reload; once it shows, leave it, and run `uv run scripts/capture_corpus.py --url <the story's URL> --id safari-guardian --dry-run`, then without `--dry-run`; close the capture window when it says to. If the box doesn't show even then, the owner says so, and the other walk pages are tried the same way.
- [x] The agent checks the capture holds the box and that a replay reads it as the owner heard it. **Result:** it holds the box's text but not displayed, and the replay reads 45 sentences with none of it; pinned (decision 4).

## Step 3: First pass (agent)

- [x] Build `prototypes/header/`: a copy of `page/` at Task 3's commit with a debug export of every piece (role, the rule that skipped it, its stream span, placed or not) and the page's metadata (JSON-LD and `<meta>` author, date and title), bundled by its own esbuild; `run.py`, which replays every capture in WebKit and writes `data/header/`; and slice 3's review server and page, copied, with two additions: the metadata shown in the panel, and fixed and sticky boxes outlined.
- [x] **Flags**, which rank the list (most first): a byline or date read with nothing to highlight; a name or date from the metadata that shows on the page and isn't read (the walk's commonest failure); a headline that differs from the metadata's title or matches the site's name; read text inside a fixed or sticky box or a dialog; read text outside the box holding most of the body (a sidebar); a share of the page's text read under 15% or over 80%; a verdict the reading disagrees with.
- [x] Verify the harness before showing it: the review page rebuilds the offline stream on every capture, every read range covers exactly its text, and the copy reads exactly as `page/` does on all captures before any rule changes.
- [x] Report: the counts per flag, the flagged public pages by link, and the URL to open. **Result (2026-12-02):** 129 captures run (48 owner's, 80 public, `safari-guardian`) in 37 s; parity with `page/` on all 129, the review pages rebuild the same stream on all 129, 0 range mismatches. Flags: share 47, not-read 31, unplaced 23, verdict 18, no-headline 14, headline-differs 11, html-differs 9, in-box 6, no-article 3, sidebar 2, site-name 1. 52 of 80 public pages flagged; 8 of the walk's nine (all but public-00).

## Step 4: First look (owner, with the agent)

- [x] The owner starts the server and opens the review view in Safari; the agent lists each step of the first look in the chat turn.
- [x] Fix whatever the harness gets wrong before judging anything.

## Step 5: Rules, walk pages first (owner and agent, iterating)

- [x] The nine walk pages and `safari-guardian` first, then the three verdicts decision 5 changes, then the flagged public pages. The owner says what's wrong in their own words; the agent turns it into a rule, reruns, and reports every page whose reading changed (with links, marked against verdicts), so a rule's reach is seen before it is kept. A ruling on one page that would change a rule everywhere is brought as the rule, with its reach and options (AGENTS.md).
- [x] Settle: finding a byline and date on the page; the header's order; what a site title is (so it isn't read as the headline); what a sidebar is. Pop-ups and overlays are pinned, not settled here (decision 4).
- [x] The owner's 48 verdicts guard every change: any of them a rule moves is shown before the rule is kept.
- [x] The owner batches notes as they like; the agent holds its reply until they say they're done.

## Step 6: Verdicts (owner)

- [x] The nine walk pages and `safari-guardian`, then each flagged public page, get a `verdict.json`. The three owner verdicts decision 5 changes are saved again, with a note saying why.
- [x] Close on named exceptions (prototypes/README): when the remaining pages stop changing rules, the agent offers to wrap up, and each page left disagreeing is named with a reason and a home.

## Step 7: Close the session (agent, then owner)

- [x] The prototype's README: the slice it served, what it answered, how to run it, what Part 3 ports and what is throwaway.
- [x] Write the rules into the spec (§5.1) and the slice index; record anything decided not to handle, each with its home.
- [x] Run the gates (nothing they cover has changed).
- [x] Commit (owner): the prototype, `Add the header design session's prototype: the page script's copy, the review view and the flags`.

---

# Part 3 — The rules in the page script

Written into this plan after Step 7 by the planning model, then verified in scratch like Part 1 (each task's tests red before its code, the corpus linked in, every **Expected:** observed) and presented for sign-off before Task 4 starts. The implementation model builds it.

The session settled four rules (the spec's §5.1, *Header and page structure, as settled in slice 6b*): nothing is read from metadata; the author's name on the page is the byline; a short line above the headline is a section label whatever its markup; a box fixed to the window or stuck to an edge is a pop-up. It also kept three smaller changes made for public-11 and public-28 earlier in the session: Readability is asked again when a class name deleted the article, a piece is placed without a separator the page hides, and a figure that holds the headline is the page's header. Part 3 lands them in six tasks, each with its fixture, test-first, and ends with the owner's walk of the nine pages in Safari.

The verdict test is the slice's measure. At `243206d` it fails on 29 of the 59 judged articles, because the owner's verdicts now say what the rules will do. Task 4 names those 29 as expected failures (strict, so a page a rule puts right fails the test until it leaves the list); each later task takes off the pages it puts right, and the last gives the 13 that stay their reasons. Every task ends with every gate green.

## Decisions made before planning Part 3

9. **The rules and their reach** (owner, 2026-12-04): all of the byline (R1), pop-up (R2) and section-label (R3) rules, with the costs measured on the 129 captures and shown with them: [brickle-4253](http://127.0.0.1:8765/#brickle-4253)'s "Fake Friends" isn't read, [public-68](http://127.0.0.1:8765/#public-68)'s sticky downloads list isn't read, [public-27](http://127.0.0.1:8765/#public-27)'s "Authors" label isn't read. The gaps the session didn't build are in the roadmap's *Known gaps in page extraction*, numbered, for a later review pass.
10. **Nothing from metadata, and the `unplaced` field stays** (owner, 2026-12-04, choosing between keeping and removing it). The page script stops producing unplaced items; the contract's optional `unplaced: true` and its Python check stay as a seam with no producer, and its comment says so. The contract example drops its two unplaced sentences, from 18 to 16. `scripts/smoke_safari.py` ticks sentence 3, which is now "She counted forty trees that still bore fruit.", placed, so it needs no change (it isn't run by any gate; its check is the owner's walk).
11. **Hidden text inside a sentence: the replay check compares what shows** (owner, 2026-12-04, choosing over highlighting a sentence in pieces or not reading such a line). An author line can hold text the page hides: Nature's affiliation superscripts, hidden once its script runs ([brickle-4332](http://127.0.0.1:8765/#brickle-4332)), and a screen-reader-only "ORCID: orcid.org/…" ([public-75](http://127.0.0.1:8765/#public-75)). A sentence's text leaves it out, its one highlight range runs over it, and hidden text isn't painted, so what the owner sees is right; the replay test's check that each range holds its sentence's text now counts only the text that shows, by the page script's own visibility test. The roadmap records it for the word highlight, whose offsets must skip such text.
12. **Two verdicts saved by accident are restored** (owner, 2026-12-04). [brickle-6266](http://127.0.0.1:8765/#brickle-6266) and [brickle-11236](http://127.0.0.1:8765/#brickle-11236) were re-saved from the review view as articles; both are "not an article" again, which the verdict test doesn't check (done in `data/`, which isn't tracked; the earlier files are in the scratch directory).
13. **The pages still read differently are named** (owner, 2026-12-04): each is a strict expected failure in the verdict test with its reason and its gap's number in the roadmap, as brickle-7134 already is.
14. **Two verdicts' author lines hold what the page shows** (agent, a harness fault, 2026-12-04). The review view gave [brickle-4332](http://127.0.0.1:8765/#brickle-4332)'s and [public-75](http://127.0.0.1:8765/#public-75)'s author lines with the hidden text of decision 11 in them, so their verdicts quoted it; each now holds the line as it shows, with a note in the verdict. public-75's date, above its headline, now follows the authors, as the existing rule for a date above the headline reads it (it had followed the headline only because the authors were body text).
15. **Two corrections to the session's code, found in scratch** (agent; each disclosed again at its task):
    - *The standfirst's 60 words.* The session raised the standfirst on the line after the headline from 40 words to 60 for public-11's. In scratch that made `header-above.html`'s 45-word first paragraph a standfirst, so its byline and date, which sit above the headline, were read after the paragraph. A paragraph of more than 40 words that shares its parent with the body's next piece is now the body's opening, not a standfirst. Measured on the 129 captures in the prototype: no reading changes, public-11 keeps its standfirst. The prototype's `page/header.ts` has it too (uncommitted).
    - *The order of a byline and a date above the headline.* The prototype's `readOrder` sorted them byline first; a simpler version in scratch dropped the sort, and the port keeps it, so that order is unchanged.

## What was verified before Part 3 was written

Two disposable copies of the repo at `243206d`, each with `data/` and `wheels/` linked in: one with the whole port applied at once, one built task by task from the plan's own edits (a script applies each task's edits in order; after Task 9 the three page files are byte-identical to the whole port's). The figures below are observed in the second, run in full after the last change to any task.

- **At `243206d`:** 588 passed, 31 failed (all the verdict test), 2 expected failures; ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files. With decision 12's two verdicts restored, 29 of the verdict test fail.
- **Each task's new or changed tests fail on the code before it, for the reason they name** (the **Expected:** lines quote the messages), and pass after it; then all six gates.
- **The verdict test's list after each task** (pages put right, by task): Task 5, 11 (brickle-1286, brickle-4437, public-24, 25, 40, 41, 45, 58, 59, 67, 74: each read a title, byline or date from metadata); Task 6, 2 (brickle-4332, public-75); Task 7 adds brickle-4253 (decision 9); Task 8, 2 (public-20, public-32); Task 9, 1 (public-11). 13 public pages and brickle-4253 stay, each with its reason.
- **The replay invariants hold on all 129 captures** after Task 6's change to the check, and the changed check fails on the byline fixture's hidden superscript with the check as it was.
- **Each fixture reads wrongly before its task and rightly after**, replayed in WebKit with the page script at `243206d` and with the port: `byline.html` reads the metadata's "Mina Okafor" unplaced, then the line on the page; `initials.html` "MO By Mina Okafor", then "By Mina Okafor"; `authors.html` "Authors Mina Okafor Ada Park", then "Mina Okafor Ada Park"; `late-byline.html` the metadata's name unplaced, then the name on the page (and no name at all with Task 6's other changes but not its longer header); `label.html` "Too early" read, then not; `figure-header.html` no date, then "Published: November 12, 2026"; `long-dek.html` the standfirst unread, then read; `overlaid.html` the appeal read last, then not; `fixed-page.html` read whole both times; `wrapper.html` the teasers, then the article; `separator.html` the role unread, then read.
- **Readability's own retry matters to the fixtures.** Readability tries again with its unlikely-candidate step off when its article is under 500 characters, so `late-byline.html`'s article and `wrapper.html`'s teaser are each over 500 characters; below that, the fixture reads rightly before the task too. `wrapper.html`'s teaser is a `<footer>`, as public-11's was: with Readability's clean-up off it would otherwise be read with the article.
- **The rules' reach on the 129 captures**, measured in the prototype before the owner chose them (the session's feedback note): 20 pages change what they read, 5 move closer to their verdicts, 3 further (decision 9's costs), none of the eight lines a plain "the line holds the name" rule would have read wrongly (public-40, 41, 64, 68, brickle-2339, 3278, 9594, 3469) changes.

## Global constraints for Part 3

- **Files touched, and only these:** `page/header.ts`, `page/extract.ts`, `page/skip.ts`, `page/contract.d.ts`; `tests/page/test_page_script.py`, `tests/page/test_corpus_verdicts.py`, `tests/page/test_corpus_replay.py`, `tests/contract/init-answer.json`; new fixtures in `tests/page/fixtures/`: `byline.html`, `initials.html`, `authors.html`, `late-byline.html`, `label.html`, `figure-header.html`, `long-dek.html`, `fixed-page.html`, `wrapper.html`, `separator.html`. Then the agent's docs.
- **Part 1's rules hold:** tests before code in each task; one file per approval; a file changed in more than one place is one whole-file write, checked with `cmp` against the scratch copy first, its hunks shown below as a diff (each step says when); every gate green at each task's end; the owner commits each task.
- **`page/extract.ts` holds escapes** (`\u2013\u2014` in Task 9's separator pattern): a whole-file write is checked with `cmp` and the escapes restored if the write turned them into characters (AGENTS.md).
- **`data/` already holds the verdicts these tasks are measured against** (decisions 12 and 14, made 2026-12-04). A fresh checkout skips the corpus tests.

## Task 4: The verdict test names every page read differently

The verdict test fails on 29 pages at `243206d`, all because the owner's verdicts already say what the rules will read. Naming them as strict expected failures makes the gates green again, and makes each later task show which pages it puts right: a page a rule reads as judged then fails the test until it leaves the list.

- [x] **Step 1: Run the verdict test and watch it fail**

Run: `uv run pytest -q tests/page/test_corpus_verdicts.py`
Expected: FAIL, 29 failed, 30 passed, 2 expected failures: brickle-1286, 4332, 4437, public-11, 16, 17, 20, 24, 25, 27, 28, 29, 30, 31, 32, 40, 41, 42, 45, 46, 47, 58, 59, 64, 67, 68, 70, 74, 75.

- [x] **Step 2: Name them** in `tests/page/test_corpus_verdicts.py`

```diff
diff --git a/tests/page/test_corpus_verdicts.py b/tests/page/test_corpus_verdicts.py
--- a/tests/page/test_corpus_verdicts.py
+++ b/tests/page/test_corpus_verdicts.py
@@ -13,11 +13,47 @@ from corpus import captures, load, replay
 from playwright.sync_api import Page
 from test_page_script import init, inject, texts
 
+# Read differently from their verdicts until the header and page-structure rules land: each rule
+# takes the pages it puts right off the list below.
+PENDING = "waits for the header and page-structure rules"
+
 # Pages read differently from their verdicts, on purpose. The owner kept brickle-7134's verdict
 # as saved, unsure what is right for a book on the Internet Archive, and brickle-9594, an
 # Amazon book page, reads its ratings and product details as well, which the roadmap's
 # extraction gaps pin for later.
-KNOWN = {"brickle-7134": "kept as saved", "brickle-9594": "a store page, pinned in the roadmap"}
+KNOWN = {
+    "brickle-7134": "kept as saved",
+    "brickle-9594": "a store page, pinned in the roadmap",
+    "brickle-1286": PENDING,
+    "brickle-4332": PENDING,
+    "brickle-4437": PENDING,
+    "public-11": PENDING,
+    "public-16": PENDING,
+    "public-17": PENDING,
+    "public-20": PENDING,
+    "public-24": PENDING,
+    "public-25": PENDING,
+    "public-27": PENDING,
+    "public-28": PENDING,
+    "public-29": PENDING,
+    "public-30": PENDING,
+    "public-31": PENDING,
+    "public-32": PENDING,
+    "public-40": PENDING,
+    "public-41": PENDING,
+    "public-42": PENDING,
+    "public-45": PENDING,
+    "public-46": PENDING,
+    "public-47": PENDING,
+    "public-58": PENDING,
+    "public-59": PENDING,
+    "public-64": PENDING,
+    "public-67": PENDING,
+    "public-68": PENDING,
+    "public-70": PENDING,
+    "public-74": PENDING,
+    "public-75": PENDING,
+}
 
 
 def verdict(directory: Path) -> Any:
```

- [x] **Step 3: Run the gates**

Run: `uv run pytest -q tests/page/test_corpus_verdicts.py`, then all six gates.
Expected: 30 passed and 31 expected failures (the 29 and the two kept from before); then 588 passed and 31 expected failures, ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

- [x] **Step 4: Commit (owner)** — `Name the pages the verdict test reads differently until the header rules land`

## Task 5: Nothing is read from metadata

A headline, byline or date that only the page's metadata holds was read with nothing highlighted, after the header. The owner's direction is that it is never read (decision 10): the metadata only says what to look for. `findHeader` stops collecting unplaced items and `readOrder` stops placing them; a byline or date above the headline is still read after the header, byline first. Five fixture tests read a title the page shows only in its `<title>` (Paul Graham's essays have it only as an image) and lose it, and the contract example loses its byline and date.

- [x] **Step 1: Change the tests** in `tests/page/test_page_script.py`

One whole-file write; its 6 hunks:

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -131,7 +131,7 @@ def test_init_on_the_article_gives_its_contract_example(page: Page) -> None:
     assert page.evaluate("window.__lector.token") == TOKEN
 
 
-@pytest.mark.parametrize(("fixture", "count"), [("article.html", 18), ("no-article.html", 7)])
+@pytest.mark.parametrize(("fixture", "count"), [("article.html", 16), ("no-article.html", 7)])
 def test_init_answers_meet_the_python_contract(page: Page, fixture: str, count: int) -> None:
     open_fixture(page, fixture)
     inject(page)
@@ -157,7 +157,6 @@ def test_text_split_by_line_breaks_is_read_as_paragraphs(page: Page) -> None:
     open_fixture(page, "essay.html")
     inject(page)
     assert paragraphs(init(page)) == [
-        "How to Plant a Tree",
         "November 2026",
         "The best time to plant a tree was twenty years ago. The second best time is now, and"
         " most people who say so have never planted one themselves.",
@@ -187,7 +186,6 @@ def test_each_piece_is_placed_in_order_not_at_its_first_match(page: Page) -> Non
     open_fixture(page, "repeated.html")
     inject(page)
     assert paragraphs(init(page)) == [
-        "The Ferry",
         "The ferry to the island runs twice a day in summer and once a day in winter, when the"
         " crossing can take twice as long as the timetable says.",
         "Most of the passengers are islanders coming back from the market on the mainland,"
@@ -238,7 +236,7 @@ def test_a_paragraph_readability_cut_into_is_read_whole_from_the_page(page: Page
     pronunciation out of an opening paragraph."""
     open_fixture(page, "cut.html")
     inject(page)
-    assert paragraphs(init(page))[1] == (
+    assert paragraphs(init(page))[0] == (
         "Ada Park (say AY-da) is a botanist who has spent thirty years bringing old orchards"
         " back into fruit."
     )
@@ -279,7 +277,6 @@ def test_a_body_split_over_containers_is_read_whole(page: Page) -> None:
     inject(page)
     read = paragraphs(init(page))
     assert [text[:30] for text in read] == [
-        "The Long Crossing",
         "The ferry to the island runs t",
         "Most of the passengers are isl",
         "The captain has run the crossi",
@@ -382,27 +379,23 @@ def test_a_byline_and_date_above_the_headline_are_read_after_it(page: Page) -> N
     ]
 
 
-def test_a_title_the_page_does_not_show_is_read_first_with_nothing_highlighted(
-    page: Page,
-) -> None:
-    """Paul Graham's essays show their title only as an image."""
+def test_a_title_the_page_does_not_show_is_not_read(page: Page) -> None:
+    """Paul Graham's essays show their title only as an image, so only the metadata has it."""
     open_fixture(page, "essay.html")
     inject(page)
-    first = init(page)["sentences"][0]
-    assert first == {"t": "How to Plant a Tree", "p": 0, "unplaced": True}
-    tick(page, {"cur": 1})
-    tick(page, {"cur": 0})
-    assert highlighted(page) == []
+    assert init(page)["sentences"][0] == {"t": "November 2026", "p": 0}
 
 
-def test_a_byline_and_date_only_in_the_metadata_are_read_after_the_headline(page: Page) -> None:
+def test_a_byline_and_date_only_in_the_metadata_are_not_read(page: Page) -> None:
+    """The fixture's meta tags name an author and a date that the page doesn't show."""
     open_fixture(page, "article.html")
     inject(page)
     sentences = init(page)["sentences"]
-    assert sentences[1:3] == [
-        {"t": "Mina Okafor", "p": 1, "unplaced": True},
-        {"t": "November 12, 2026", "p": 2, "unplaced": True},
+    assert sentences[:2] == [
+        {"t": "The Quiet Orchard", "p": 0},
+        {"t": "How an old orchard came back", "p": 1},
     ]
+    assert not any(sentence.get("unplaced") for sentence in sentences)
 
 
 def test_a_table_is_read_a_row_to_a_paragraph_and_a_cell_to_a_sentence(page: Page) -> None:
```

- [x] **Step 2: Change the contract example** `tests/contract/init-answer.json`

```diff
diff --git a/tests/contract/init-answer.json b/tests/contract/init-answer.json
--- a/tests/contract/init-answer.json
+++ b/tests/contract/init-answer.json
@@ -1,22 +1,20 @@
 {
   "sentences": [
     { "t": "The Quiet Orchard", "p": 0 },
-    { "t": "Mina Okafor", "p": 1, "unplaced": true },
-    { "t": "November 12, 2026", "p": 2, "unplaced": true },
-    { "t": "How an old orchard came back", "p": 3 },
-    { "t": "Dr. Ada Park walked the rows at dawn.", "p": 4 },
-    { "t": "She counted forty trees that still bore fruit.", "p": 4 },
-    { "t": "Mr. Lee had planted them in 1961, when the valley was still farmland.", "p": 5 },
-    { "t": "Most of his neighbours sold up long ago.", "p": 5 },
-    { "t": "The soil was tired, not dead.", "p": 6 },
-    { "t": "Park said so in her first report.", "p": 6 },
-    { "t": "What grows there now", "p": 7 },
-    { "t": "Russets, which keep until spring.", "p": 8 },
-    { "t": "Bramleys for cooking.", "p": 9 },
-    { "t": "They need a long season!", "p": 9 },
-    { "t": "Nobody plants an orchard for themselves.", "p": 10 },
-    { "t": "Is that why it lasts?", "p": 11 },
-    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 12, "marks": [[40, 41]] },
-    { "t": "40trees still bear fruit.", "p": 13, "breaks": [2] }
+    { "t": "How an old orchard came back", "p": 1 },
+    { "t": "Dr. Ada Park walked the rows at dawn.", "p": 2 },
+    { "t": "She counted forty trees that still bore fruit.", "p": 2 },
+    { "t": "Mr. Lee had planted them in 1961, when the valley was still farmland.", "p": 3 },
+    { "t": "Most of his neighbours sold up long ago.", "p": 3 },
+    { "t": "The soil was tired, not dead.", "p": 4 },
+    { "t": "Park said so in her first report.", "p": 4 },
+    { "t": "What grows there now", "p": 5 },
+    { "t": "Russets, which keep until spring.", "p": 6 },
+    { "t": "Bramleys for cooking.", "p": 7 },
+    { "t": "They need a long season!", "p": 7 },
+    { "t": "Nobody plants an orchard for themselves.", "p": 8 },
+    { "t": "Is that why it lasts?", "p": 9 },
+    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 10, "marks": [[40, 41]] },
+    { "t": "40trees still bear fruit.", "p": 11, "breaks": [2] }
   ]
 }
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest -q tests/page -k "contract_example or meet_the_python or line_breaks or first_match or cut_into or split_over or does_not_show or only_in_the_metadata or tick_highlights"`
Expected: FAIL, 9 failed and 2 passed (`no-article.html`'s contract count, and the alt-keys test, which the selection also catches). The contract example (`… != {'sentences':…`, and `assert 18 == 16`); the four fixtures that lead with a title only their `<title>` holds (`'How to Plant a Tree'`, `'The Ferry'`, `'The Long Crossing'`, and `cut.html`'s `'Ada Park'` heading where its opening paragraph is now first); the two rewritten tests (`{'t': 'How to…placed': True} == {'t': 'November 2026', 'p': 0}`, and `… 'placed': True}] == [… 'How an old orchard came back', 'p': 1}]`); and the tick test, whose example sentence 3 is now "She counted forty trees…" (`['How an old …rd came back'] == ['She counted… bore fruit.']`).

- [x] **Step 4: Implement** in `page/header.ts`

One whole-file write; its 4 hunks:

```diff
diff --git a/page/header.ts b/page/header.ts
--- a/page/header.ts
+++ b/page/header.ts
@@ -1,7 +1,7 @@
 // The header finder: the headline, the standfirst, the byline and the date near the top of the
 // article, found in the page's visible lines, and the section label just above the headline,
-// found so it isn't taken for the headline. What the page's metadata names but the page doesn't
-// show is read without a highlight.
+// found so it isn't taken for the headline. The page's metadata only says what to look for: what
+// the page doesn't show isn't read.
 
 import { type Item, names, type Piece, type Role, similar, words } from "./pieces";
 import { collapse, type Stream, spanOf } from "./stream";
@@ -249,19 +249,13 @@ function bylineAndDate(
   return out;
 }
 
-/** The header around the body's pieces: header pieces found on the page, and items the
- * metadata names that the page doesn't show. A body piece found to be a header item takes its
- * role, and one the header items hold most of is skipped as "header". */
-export function findHeader(
-  stream: Stream,
-  lines: Line[],
-  body: Piece[],
-  meta: Meta,
-): { header: Piece[]; unplaced: Item[] } {
+/** The header around the body's pieces, found on the page. The metadata only says what to look
+ * for: a headline, byline or date the page doesn't show isn't read. A body piece found to be a
+ * header item takes its role, and one the header items hold most of is skipped as "header". */
+export function findHeader(stream: Stream, lines: Line[], body: Piece[], meta: Meta): Piece[] {
   const header: Piece[] = [];
-  const unplaced: Item[] = [];
   const kept = body.filter((p) => p.rule === undefined && !p.hidden);
-  if (kept.length === 0) return { header, unplaced };
+  if (kept.length === 0) return header;
   const textOf = (line: Line) => stream.text.slice(line.start, line.end);
   const lineAsPiece = (line: Line, role: Role): Piece => ({
     start: line.start,
@@ -332,7 +326,6 @@ export function findHeader(
     headline = bodyLine;
   }
   if (headline >= 0 && !headlineIsPiece) header.push(lineAsPiece(lines[headline], "headline"));
-  if (headline < 0 && title !== "") unplaced.push({ role: "headline", text: collapse(title) });
   // The section label: a short line just above the headline, in a link or a kicker's class.
   if (headline > 0) {
     const line = lines[headline - 1];
@@ -483,52 +476,22 @@ export function findHeader(
       }
     }
   }
-  // Otherwise the metadata's byline and date are read with the header, without a highlight.
-  if (!has("byline") && meta.byline != null && /\p{L}/u.test(meta.byline)) {
-    unplaced.push({ role: "byline", text: collapse(meta.byline) });
-  }
-  if (!has("date") && meta.publishedTime != null) {
-    const date = new Date(meta.publishedTime);
-    if (!Number.isNaN(date.getTime())) {
-      const text = date.toLocaleDateString("en-US", {
-        year: "numeric",
-        month: "long",
-        day: "numeric",
-        timeZone: "UTC",
-      });
-      unplaced.push({ role: "date", text });
-    }
-  }
-  return { header, unplaced };
+  return header;
 }
 
 const ROLES: Role[] = ["section", "headline", "standfirst", "byline", "date", "body"];
 
-/** Placed items in page order, with the others put where a listener expects them: a byline or
- * date above the headline after it, an unplaced headline first, and an unplaced byline or date
- * after the last header item. */
-export function readOrder(placed: Item[], unplaced: Item[]): Item[] {
+/** Items in page order, except that a byline or date above the headline is read after the last
+ * header item, byline first, where a listener expects it. */
+export function readOrder(placed: Item[]): Item[] {
   const out = [...placed].sort((a, b) => (a.at?.[0] ?? 0) - (b.at?.[0] ?? 0));
   const headline = out.findIndex((item) => item.role === "headline");
   const above = out
     .slice(0, Math.max(0, headline))
-    .filter((item) => item.role === "byline" || item.role === "date");
+    .filter((item) => item.role === "byline" || item.role === "date")
+    .sort((a, b) => ROLES.indexOf(a.role) - ROLES.indexOf(b.role));
   for (const item of above) out.splice(out.indexOf(item), 1);
-  const moved = [...above, ...unplaced].sort(
-    (a, b) => ROLES.indexOf(a.role) - ROLES.indexOf(b.role),
-  );
-  for (const item of moved) {
-    if (item.role === "section") out.unshift(item);
-    else if (item.role === "headline") {
-      const at = out.findIndex((it) => it.role !== "section");
-      out.splice(at < 0 ? out.length : at, 0, item);
-    } else {
-      let at = 0;
-      out.forEach((it, i) => {
-        if (it.role !== "body") at = i + 1;
-      });
-      out.splice(at, 0, item);
-    }
-  }
+  const at = out.findLastIndex((item) => item.role !== "body") + 1;
+  out.splice(at, 0, ...above);
   return out;
 }
```

- [x] **Step 5: Implement** in `page/extract.ts`

One whole-file write; its 2 hunks:

```diff
diff --git a/page/extract.ts b/page/extract.ts
--- a/page/extract.ts
+++ b/page/extract.ts
@@ -171,7 +171,7 @@ export function extract(): Block[] {
   const lives = body.map((piece) => stream.nodes[piece.start].parentElement ?? document.body);
   skip(body, lives, commonAncestor(lives));
   const lines = findLines(stream, visible);
-  const { header, unplaced } = findHeader(stream, lines, body, article);
+  const header = findHeader(stream, lines, body, article);
   const placed: Item[] = [];
   for (const piece of [...body, ...header]) {
     // A section label is found so it isn't taken for the headline, but it isn't read: it is
@@ -181,7 +181,7 @@ export function extract(): Block[] {
       placed.push({ role: piece.role, text: piece.text, at: [piece.start, piece.end] });
     }
   }
-  return blocksOf(readOrder(placed, unplaced), lines, shown, stream);
+  return blocksOf(readOrder(placed), lines, shown, stream);
 }
 
 /** The element holding all of these, or null when there are none. */
```

- [x] **Step 6: Say what an unplaced sentence is now** in `page/contract.d.ts`

```diff
diff --git a/page/contract.d.ts b/page/contract.d.ts
--- a/page/contract.d.ts
+++ b/page/contract.d.ts
@@ -27,8 +27,9 @@ interface InitAnswer {
 }
 
 /** A sentence's text exactly as on the page, with whitespace collapsed, and the index of the
- * paragraph it's in. An unplaced sentence isn't on the page, such as a byline that is only in the
- * page's metadata: it is read with nothing highlighted. A placed one says what only the page can
+ * paragraph it's in. An unplaced sentence isn't on the page: it is read with nothing highlighted.
+ * The page script answers none at present, since it reads nothing only the page's metadata holds,
+ * such as a byline the page doesn't show. A placed one says what only the page can
  * tell about its text, as offsets in `t` in UTF-16 units, each present only when there are some:
  * the [start, end) of each footnote marker, which isn't spoken, and where two of the page's
  * boxes meet with nothing between them in its text, which is spoken as a pause. */
```

- [x] **Step 7: Take the pages this puts right off the verdict test's list** in `tests/page/test_corpus_verdicts.py`

```diff
diff --git a/tests/page/test_corpus_verdicts.py b/tests/page/test_corpus_verdicts.py
--- a/tests/page/test_corpus_verdicts.py
+++ b/tests/page/test_corpus_verdicts.py
@@ -24,34 +24,23 @@ PENDING = "waits for the header and page-structure rules"
 KNOWN = {
     "brickle-7134": "kept as saved",
     "brickle-9594": "a store page, pinned in the roadmap",
-    "brickle-1286": PENDING,
     "brickle-4332": PENDING,
-    "brickle-4437": PENDING,
     "public-11": PENDING,
     "public-16": PENDING,
     "public-17": PENDING,
     "public-20": PENDING,
-    "public-24": PENDING,
-    "public-25": PENDING,
     "public-27": PENDING,
     "public-28": PENDING,
     "public-29": PENDING,
     "public-30": PENDING,
     "public-31": PENDING,
     "public-32": PENDING,
-    "public-40": PENDING,
-    "public-41": PENDING,
     "public-42": PENDING,
-    "public-45": PENDING,
     "public-46": PENDING,
     "public-47": PENDING,
-    "public-58": PENDING,
-    "public-59": PENDING,
     "public-64": PENDING,
-    "public-67": PENDING,
     "public-68": PENDING,
     "public-70": PENDING,
-    "public-74": PENDING,
     "public-75": PENDING,
 }
 
```

- [x] **Step 8: Run the gates**

Run: all six gates.
Expected: 599 passed and 20 expected failures, ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

- [x] **Step 9: Commit (owner)** — `Read nothing that only a page's metadata holds`

## Task 6: The author's name on the page is the byline

A line near the headline that holds a name from the metadata's byline, isn't sentence-like (no closing full stop, at most a quarter of its words in lower case besides name words such as "van" and "de") and isn't in a footer, aside, navigation, form, comment or the site's logo or title, is a byline as surely as a line that starts "By". Three changes go with it, each found on a page the rule alone left wrong: an avatar's initials (public-30, public-31) and a bare "Authors" label (public-27) are never a byline, since the first byline found wins; a second line that is a person's name in an author-named element is read as a second author (public-27); and when none of the body's first four pieces is prose, the header runs to the last of them, since public-70's author line sits between them. The replay check changes with it (decision 11), and its new fixture test is the case on its own.

- [x] **Step 1: Write the fixtures** (new)

`tests/page/fixtures/byline.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>The pear that crossed the sea</title>
    <meta name="author" content="Mina Okafor">
    <style>.affiliation { display: none; }</style>
  </head>
  <body>
    <main>
      <h1>The pear that crossed the sea</h1>
      <div class="meta-line">Mina Okafor<span class="affiliation">1</span> · Orchards desk</div>
      <article>
        <p>The pear came over in a sailor's pocket, or so the family says, and it was planted
          behind the harbour wall in the spring of 1902, where it still grows today.</p>
        <p>Its fruit is small and hard and sweet, and nobody has managed to name the variety,
          though three nurseries have tried and each gave a different answer.</p>
      </article>
    </main>
  </body>
</html>
```

`tests/page/fixtures/initials.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Counting the pears</title>
    <meta name="author" content="Mina Okafor">
  </head>
  <body>
    <main>
      <h1>Counting the pears</h1>
      <div class="author-card">
        <div class="author-initials">MO</div>
        <div class="author-line">By Mina Okafor</div>
      </div>
      <article>
        <p>Every autumn the volunteers count the pears on each tree before the first frost, and
          every autumn the count is lower than the farmers' stories say it used to be.</p>
        <p>This year the count went up for the first time in a decade, and nobody is quite sure
          whether to thank the mild spring or the new bees.</p>
      </article>
    </main>
  </body>
</html>
```

`tests/page/fixtures/authors.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Two keepers of the orchard</title>
    <meta name="author" content="Mina Okafor">
  </head>
  <body>
    <main>
      <h1>Two keepers of the orchard</h1>
      <div class="authors">
        <div class="authors-label">Authors</div>
        <h5 class="author-name">Mina Okafor</h5>
        <h5 class="author-name">Ada Park</h5>
      </div>
      <article>
        <p>The orchard has two keepers, who split the year between them: one takes the spring
          and the pruning, the other the autumn and the picking.</p>
        <p>They have never once agreed on when the picking should start, and the trees seem to
          do just as well whichever of them wins.</p>
      </article>
    </main>
  </body>
</html>
```

`tests/page/fixtures/late-byline.html`. Readability drops the author box because its class says "extra", and the article is over the 500 characters below which Readability would try again without dropping it.

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>A new kind of ladder</title>
    <meta name="author" content="Mina Okafor">
  </head>
  <body>
    <main>
      <h1>A new kind of ladder</h1>
      <article>
        <p>6 min read</p>
        <p>Picking pears, safely.</p>
        <div class="hero-extra">
          <p>Mina Okafor</p>
          <p>Orchards reporter</p>
        </div>
        <p>Share this story</p>
        <p>Updated November 13, 2026</p>
        <p>The ladder the keepers use for the tallest pear trees has three legs, not two, so that it
          stands on its own on the slope, and nobody has fallen from it in twenty years.</p>
        <p>The design is older than the orchard, and the keepers say it came from a farm in the next
          valley, where the trees were taller still and the slopes even worse.</p>
        <p>Each spring the keepers check the legs and the rungs, oil the hinge, and argue about
          whether this is the year to build a new one, and each spring they decide it is not.</p>
      </article>
    </main>
  </body>
</html>
```

- [x] **Step 2: Write the failing tests** in `tests/page/test_page_script.py`

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -398,6 +398,43 @@ def test_a_byline_and_date_only_in_the_metadata_are_not_read(page: Page) -> None
     assert not any(sentence.get("unplaced") for sentence in sentences)
 
 
+def test_a_line_naming_the_author_is_read_as_the_byline(page: Page) -> None:
+    """No class marks the line as a byline: the metadata's author says whose name to look for,
+    and the line on the page is what's read."""
+    open_fixture(page, "byline.html")
+    inject(page)
+    assert paragraphs(init(page))[:2] == [
+        "The pear that crossed the sea",
+        "Mina Okafor · Orchards desk",
+    ]
+
+
+def test_initials_are_not_read_as_the_byline(page: Page) -> None:
+    """An avatar's initials sit in the author box before the byline."""
+    open_fixture(page, "initials.html")
+    inject(page)
+    assert paragraphs(init(page))[:2] == ["Counting the pears", "By Mina Okafor"]
+
+
+def test_an_authors_label_is_not_read_and_the_names_after_it_are(page: Page) -> None:
+    open_fixture(page, "authors.html")
+    inject(page)
+    assert paragraphs(init(page))[:2] == ["Two keepers of the orchard", "Mina Okafor Ada Park"]
+
+
+def test_an_author_line_among_the_first_short_pieces_is_read(page: Page) -> None:
+    """Readability drops the author's box, and the article opens with four short pieces before
+    its first prose, so the header runs on past the first of them."""
+    open_fixture(page, "late-byline.html")
+    inject(page)
+    assert paragraphs(init(page))[:4] == [
+        "A new kind of ladder",
+        "6 min read",
+        "Picking pears, safely.",
+        "Mina Okafor",
+    ]
+
+
 def test_a_table_is_read_a_row_to_a_paragraph_and_a_cell_to_a_sentence(page: Page) -> None:
     open_fixture(page, "table.html")
     inject(page)
```

- [x] **Step 3: Change the replay check, and test it** in `tests/page/test_corpus_replay.py`

One whole-file write; its 2 hunks:

```diff
diff --git a/tests/page/test_corpus_replay.py b/tests/page/test_corpus_replay.py
--- a/tests/page/test_corpus_replay.py
+++ b/tests/page/test_corpus_replay.py
@@ -8,25 +8,46 @@ from pathlib import Path
 import pytest
 from corpus import captures, load, replay
 from playwright.sync_api import Page
-from test_page_script import init, inject
+from test_page_script import init, inject, open_fixture
 
 CAPTURED = captures()
 
-# The text each sentence's highlight shows, whitespace collapsed, leaving out what never shows
-# however a range runs: scripts, styles, noscript and templates. Wikipedia keeps a <style>
-# inside its article.
+# The text each sentence's highlight shows, whitespace collapsed: the text in its range that the
+# page shows, by the test the page script uses (`checkVisibility`, looking through
+# `display: contents`). Text the page hides is never painted however a range runs over it: a
+# <style> Wikipedia keeps inside its article, a superscript a page's script hides, a
+# screen-reader-only label inside a byline.
 SHOWN = """count => {
+    const shows = (element) => {
+        let at = element;
+        while (at !== null && getComputedStyle(at).display === "contents") at = at.parentElement;
+        return at !== null && at.checkVisibility({ visibilityProperty: true });
+    };
+    const textOf = (range) => {
+        const root = range.commonAncestorContainer;
+        const nodes = [];
+        if (root.nodeType === Node.TEXT_NODE) nodes.push(root);
+        else {
+            const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
+            for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
+                if (range.intersectsNode(node)) nodes.push(node);
+            }
+        }
+        return nodes
+            .filter((node) => shows(node.parentElement))
+            .map((node) => {
+                const start = node === range.startContainer ? range.startOffset : 0;
+                const end = node === range.endContainer ? range.endOffset : node.length;
+                return node.data.slice(start, end);
+            })
+            .join("");
+    };
     const highlight = CSS.highlights.get("lector-sentence");
     const shown = [];
     for (let cur = 0; cur < count; cur++) {
         window.__lector.tick({ cur });
-        shown.push([...highlight].map((range) => {
-            const copy = range.cloneContents();
-            for (const silent of copy.querySelectorAll("script, style, noscript, template")) {
-                silent.remove();
-            }
-            return copy.textContent.replace(/\\s+/g, " ").trim();
-        }).join(" "));
+        const texts = [...highlight].map((range) => textOf(range).replace(/\\s+/g, " ").trim());
+        shown.push(texts.join(" "));
     }
     return shown;
 }"""
@@ -46,3 +67,13 @@ def test_reading_a_capture_leaves_it_as_it_was_and_highlights_each_sentence(
     shown = page.evaluate(SHOWN, len(sentences))
     assert page.evaluate("document.documentElement.outerHTML") == before
     assert [(t, s) for t, s in zip(expected, shown, strict=True) if t != s] == []
+
+
+def test_a_highlight_shows_its_sentence_when_the_page_hides_text_inside_it(page: Page) -> None:
+    """The author line holds a superscript the page hides, which the sentence leaves out and
+    its range runs over."""
+    open_fixture(page, "byline.html")
+    inject(page)
+    sentences = init(page)["sentences"]
+    assert sentences[1]["t"] == "Mina Okafor · Orchards desk"
+    assert page.evaluate(SHOWN, len(sentences)) == [sentence["t"] for sentence in sentences]
```

- [x] **Step 4: Run them and watch them fail**

Run: `uv run pytest -q tests/page -k "naming_the_author or initials or authors_label or first_short_pieces or hides_text_inside"`
Expected: FAIL, 5 failed. `byline.html` reads its body after the headline, the metadata's name later and unplaced (`'The pear cam… grows today.' == 'Mina Okafor · Orchards desk'`, in both tests); `initials.html` reads "MO By Mina Okafor"; `authors.html` reads "Authors Mina Okafor Ada Park"; `late-byline.html` reads "Share this story" where the name should be.

- [x] **Step 5: Implement** in `page/header.ts`

One whole-file write; its 4 hunks:

```diff
diff --git a/page/header.ts b/page/header.ts
--- a/page/header.ts
+++ b/page/header.ts
@@ -144,17 +144,56 @@ function near(element: Element): Element[] {
 
 const namedAuthor = (element: Element) => BYLINE.test(names(element)) || element.matches(AUTHOR);
 
+const NAME_JOINERS = new Set(["and", "de", "la", "van", "der", "von", "den", "del", "of", "the"]);
+// Two or three capitals: an avatar's initials, which name no one aloud.
+const INITIALS = /^\p{Lu}{1,3}$/u;
+// Two to four capitalised words: a person's name.
+const NAME = /^\p{Lu}[\p{L}'’.-]*(\s+\p{Lu}[\p{L}'’.-]*){1,3}$/u;
+// A label that opens an author list, not a name.
+const AUTHOR_LABEL = /^(authors?|written by|contributors?|posted by|reporters?)$/i;
+
+// Where a name is no byline: a page's footer, a comment, a form, the site's own logo or title.
+const NOT_A_BYLINE =
+  "footer, aside, nav, form, a[href='/'], [class*=comment i], [id*=comment i], [class*=logo i], [class*=site-title i], [class*=sitename i], [class*=brand i]";
+
+/** The names in the byline Readability found, lower case: a list of authors is taken apart. */
+function authorNames(byline: string | null): string[] {
+  if (byline === null) return [];
+  return byline
+    .split(/\s*(?:,|;|&|\band\b|\|)\s*/i)
+    .map((name) => collapse(name.replace(/^by:?\s+/i, "")).toLowerCase())
+    .filter((name) => name.length >= 4 && /\p{L}/u.test(name));
+}
+
+/** A short line that holds an author's name and doesn't end like a sentence, away from the
+ * places a name is no byline. The metadata's name only says what to look for: the line is
+ * what's read. */
+function namesAuthor(unit: Line, text: string, byline: string | null): boolean {
+  if (/[.!?]["”’)]?$/.test(text) || unit.element.closest(NOT_A_BYLINE) !== null) return false;
+  // Names, initials, numbers and joining words: a sentence about the author has more lower-case
+  // words.
+  const plain = text
+    .split(/\s+/)
+    .filter((word) => /^\p{Ll}/u.test(word) && !NAME_JOINERS.has(word));
+  if (plain.length > 0.25 * text.split(/\s+/).length) return false;
+  const lower = text.toLowerCase();
+  return authorNames(byline).some((name) => lower.includes(name));
+}
+
 /** How surely a line near the headline is a byline: 2 when it starts "By", or it or its parent
- * is named as an author, or it is mostly the byline Readability found; 1 when only an element
- * further out is (a byline box holding share buttons as well); 0 when nothing says so. */
+ * is named as an author, or it is mostly the byline Readability found, or it holds the author's
+ * name (see namesAuthor); 1 when only an element further out is named as an author (a byline box
+ * holding share buttons as well); 0 when nothing says so. */
 function bylineStrength(stream: Stream, unit: Line, byline: string | null): number {
   const text = stream.text.slice(unit.start, unit.end);
   if (text.length > BYLINE_CHARACTERS || CONTROL_TEXT.test(text)) return 0;
+  if (INITIALS.test(text.trim()) || AUTHOR_LABEL.test(text.trim())) return 0;
   const own = [unit.element, unit.element.parentElement].filter((e) => e !== null);
   if (
     /^by(\s|:|$)/i.test(text) ||
     own.some(namedAuthor) ||
     unit.element.querySelector(AUTHOR) !== null ||
+    namesAuthor(unit, text, byline) ||
     (byline !== null &&
       byline.length < 80 &&
       text.includes(byline) &&
@@ -348,7 +387,11 @@ export function findHeader(stream: Stream, lines: Line[], body: Piece[], meta: M
   // among header pieces it kept (a byline between its standfirst and its date) are looked at
   // too.
   const prose = kept.slice(firstBody, firstBody + 4).find((piece) => words(piece.text) >= 20);
-  const headerEnd = prose === undefined ? bodyLine : Math.max(bodyLine, lineAt(prose.start));
+  const looked = kept.slice(firstBody, firstBody + 4);
+  const headerEnd =
+    prose !== undefined
+      ? Math.max(bodyLine, lineAt(prose.start))
+      : Math.max(bodyLine, looked.length === 0 ? 0 : lineAt(looked[looked.length - 1].start) + 1);
   const units: Line[] = [];
   const from = headline >= 0 ? headline + 1 : Math.max(0, bodyLine - 15);
   for (let i = from; i < headerEnd && i < from + 15; i++) {
@@ -382,6 +425,11 @@ export function findHeader(stream: Stream, lines: Line[], body: Piece[], meta: M
   const minStrength = units.some((unit) => bylineStrength(stream, unit, meta.byline ?? null) === 2)
     ? 2
     : 1;
+  // A later line that is itself an author's name, beside one already found: a second author.
+  const coAuthor = (unit: Line) =>
+    !header.some((p) => p.start < unit.end && p.end > unit.start) &&
+    NAME.test(stream.text.slice(unit.start, unit.end).trim()) &&
+    [unit.element, unit.element.parentElement].some((e) => e !== null && namedAuthor(e));
   const consider = (unit: Line, piece: Piece | null, afterHeadline: boolean, first: boolean) => {
     const text = stream.text.slice(unit.start, unit.end);
     // A piece the header items found already hold is read as them.
@@ -397,7 +445,7 @@ export function findHeader(stream: Stream, lines: Line[], body: Piece[], meta: M
     }
     // One byline and one date: the first found wins.
     const found = bylineAndDate(stream, unit, meta.byline ?? null, minStrength, shown).filter(
-      (p) => !has(p.role),
+      (p) => !has(p.role) || (p.role === "byline" && coAuthor(unit)),
     );
     // A body piece is taken as header only when the header items are most of it, so a
     // paragraph that mentions a date stays a paragraph.
```

- [x] **Step 6: Take the pages this puts right off the verdict test's list** in `tests/page/test_corpus_verdicts.py`

One whole-file write; its 2 hunks:

```diff
diff --git a/tests/page/test_corpus_verdicts.py b/tests/page/test_corpus_verdicts.py
--- a/tests/page/test_corpus_verdicts.py
+++ b/tests/page/test_corpus_verdicts.py
@@ -24,7 +24,6 @@ PENDING = "waits for the header and page-structure rules"
 KNOWN = {
     "brickle-7134": "kept as saved",
     "brickle-9594": "a store page, pinned in the roadmap",
-    "brickle-4332": PENDING,
     "public-11": PENDING,
     "public-16": PENDING,
     "public-17": PENDING,
@@ -41,7 +40,6 @@ KNOWN = {
     "public-64": PENDING,
     "public-68": PENDING,
     "public-70": PENDING,
-    "public-75": PENDING,
 }
 
 
```

- [x] **Step 7: Run the gates**

Run: all six gates.
Expected: 606 passed and 18 expected failures, ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

- [x] **Step 8: Commit (owner)** — `Read the author's name on the page as the byline, not initials or an Authors label`

## Task 7: A section label without a link, a header in a figure, a standfirst up to 60 words

Three header rules from the session. A short line right above the headline (five words and 40 characters at most, no closing stop, no date, not in a menu) is the section label whether or not it is in a link or a kicker's class (public-16's "Too slow", public-20's "How to Do It"); it costs brickle-4253's "Fake Friends", which joins the verdict test's list (decision 9). A figure that holds the headline is the page's header, not an image's frame, so its date is read (public-28, public-29). And the sentence on the line after the headline is a standfirst up to 60 words rather than 40 (public-11's), except a paragraph over 40 words beside the body's next piece, which is the body's opening (decision 15; `header-above.html` already pins that).

- [x] **Step 1: Write the fixtures** (new)

`tests/page/fixtures/label.html`. The label is inside the article, so Readability keeps it, as public-16's was.

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>The frost came early</title>
  </head>
  <body>
    <main>
      <article>
        <p class="story-top">Too early</p>
        <h1>The frost came early</h1>
        <p>The first frost came three weeks before anyone expected it, and the late pears were
          still on the trees, hard and green and nowhere near ready to pick.</p>
        <p>The volunteers wrapped what they could in fleece, and by the morning half of the crop
          had been saved, which the old keeper said was better than most years.</p>
      </article>
    </main>
  </body>
</html>
```

`tests/page/fixtures/figure-header.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>A wall of pears</title>
  </head>
  <body>
    <main>
      <figure class="hero">
        <img src="data:image/gif;base64,R0lGODlhAQABAAAAACw=" alt="">
        <figcaption>The pear wall in October.</figcaption>
        <h1>A wall of pears</h1>
        <p class="hero-meta">Published: November 12, 2026</p>
      </figure>
      <article>
        <p>The pears along the wall were planted by monks, or so the story goes, though nobody has
          found a record of it, and the trees themselves are younger than the wall.</p>
        <p>What is certain is that they fruit every year, wall or no wall, and that the village has
          argued about who owns them for as long as anyone can remember.</p>
      </article>
    </main>
  </body>
</html>
```

`tests/page/fixtures/long-dek.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>What the orchard keepers want next</title>
  </head>
  <body>
    <main>
      <header>
        <h1>What the orchard keepers want next</h1>
        <p>After three hard winters, a new hedge, a borrowed tractor and a summer of arguments
          about bees, the volunteers who brought the valley's old orchard back into fruit sat down
          to say what they hope the next ten years will bring, and which of the old trees they
          fear will not see them.</p>
      </header>
      <article>
        <p>The first keeper wants a cider press, and says so every time anyone asks her about the
          future, whatever the question was, and she has already found the shed to put it in.</p>
        <p>The second wants nothing new at all, only for the trees to be left alone for a year so
          that they can recover from all the attention they have had.</p>
      </article>
    </main>
  </body>
</html>
```

- [x] **Step 2: Write the failing tests** in `tests/page/test_page_script.py`

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -435,6 +435,27 @@ def test_an_author_line_among_the_first_short_pieces_is_read(page: Page) -> None
     ]
 
 
+def test_a_short_line_above_the_headline_is_a_section_label(page: Page) -> None:
+    """Neither a link nor a class says so: a short line right above the headline that isn't a
+    sentence or a date is the site's filing."""
+    open_fixture(page, "label.html")
+    inject(page)
+    assert paragraphs(init(page))[0] == "The frost came early"
+
+
+def test_a_figure_that_holds_the_headline_is_the_header(page: Page) -> None:
+    """The hero image, the headline and the date share one figure."""
+    open_fixture(page, "figure-header.html")
+    inject(page)
+    assert paragraphs(init(page))[:2] == ["A wall of pears", "Published: November 12, 2026"]
+
+
+def test_a_standfirst_of_up_to_60_words_after_the_headline_is_read(page: Page) -> None:
+    open_fixture(page, "long-dek.html")
+    inject(page)
+    assert paragraphs(init(page))[1].startswith("After three hard winters, a new hedge")
+
+
 def test_a_table_is_read_a_row_to_a_paragraph_and_a_cell_to_a_sentence(page: Page) -> None:
     open_fixture(page, "table.html")
     inject(page)
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest -q tests/page -k "section_label or figure_that_holds or standfirst_of_up_to"`
Expected: FAIL, 3 failed: `'Too early' == 'The frost came early'`; `figure-header.html` reads its body where the date should be; `long-dek.html`'s standfirst isn't read (`assert False`).

- [x] **Step 4: Implement** in `page/header.ts`

One whole-file write; its 5 hunks:

```diff
diff --git a/page/header.ts b/page/header.ts
--- a/page/header.ts
+++ b/page/header.ts
@@ -26,7 +26,6 @@ type Visible = (element: Element | null) => boolean;
 // The shown text between two stream offsets, a space between lines.
 type ShownText = (start: number, end: number) => string;
 
-const KICKER = /kicker|eyebrow|section|categor|rubric|label|topic|overline|flag|(^|[-_ ])tag/i;
 // "dek" not followed by a letter: "article-dek", and "ContentHeaderDek" as well.
 const STANDFIRST =
   /dek(?![a-z])|standfirst|subtitle|subhead|summary|description|excerpt|lede|intro|strap/i;
@@ -365,7 +364,7 @@ export function findHeader(stream: Stream, lines: Line[], body: Piece[], meta: M
     headline = bodyLine;
   }
   if (headline >= 0 && !headlineIsPiece) header.push(lineAsPiece(lines[headline], "headline"));
-  // The section label: a short line just above the headline, in a link or a kicker's class.
+  // The section label: a short line just above the headline that isn't a sentence or a date.
   if (headline > 0) {
     const line = lines[headline - 1];
     const text = textOf(line);
@@ -374,8 +373,7 @@ export function findHeader(stream: Stream, lines: Line[], body: Piece[], meta: M
       text.length <= 40 &&
       !/[.!?]$/.test(text) &&
       !DATE.test(text) &&
-      !inMenu(line.element) &&
-      (line.element.closest("a") !== null || near(line.element).some((e) => KICKER.test(names(e))))
+      !inMenu(line.element)
     ) {
       header.push(lineAsPiece(line, "section"));
     }
@@ -396,7 +394,10 @@ export function findHeader(stream: Stream, lines: Line[], body: Piece[], meta: M
   const from = headline >= 0 ? headline + 1 : Math.max(0, bodyLine - 15);
   for (let i = from; i < headerEnd && i < from + 15; i++) {
     const line = lines[i];
-    if (line.element.closest("figure, figcaption, nav") !== null) continue;
+    if (line.element.closest("figcaption, nav") !== null) continue;
+    // A figure that holds the headline is the page's header, not an image's frame.
+    const figure = line.element.closest("figure");
+    if (figure !== null && !(headline >= 0 && figure.contains(lines[headline].element))) continue;
     // A line a kept piece holds whole is looked at as that piece.
     if (i >= bodyLine && kept.some((p) => p.start <= line.start && p.end >= line.end)) continue;
     units.push(line);
@@ -463,7 +464,14 @@ export function findHeader(stream: Stream, lines: Line[], body: Piece[], meta: M
       return;
     }
     // A short sentence on the line right after the headline is a standfirst too.
-    const dek = first && words(text) >= 3 && words(text) <= 40 && /[.!?]["”’)]?$/.test(text);
+    // Not a long paragraph beside the body's next one: that is the body's opening.
+    const next = kept.find((p) => p.start >= unit.end && p !== piece);
+    const opensBody =
+      next !== undefined &&
+      unit.element.parentElement?.contains(stream.nodes[next.start]) === true &&
+      words(text) > 40;
+    const dek =
+      first && !opensBody && words(text) >= 3 && words(text) <= 60 && /[.!?]["”’)]?$/.test(text);
     if (
       !standfirst &&
       text.length <= 400 &&
```

- [x] **Step 5: Add the cost to the verdict test's list** in `tests/page/test_corpus_verdicts.py`

```diff
diff --git a/tests/page/test_corpus_verdicts.py b/tests/page/test_corpus_verdicts.py
--- a/tests/page/test_corpus_verdicts.py
+++ b/tests/page/test_corpus_verdicts.py
@@ -24,6 +24,7 @@ PENDING = "waits for the header and page-structure rules"
 KNOWN = {
     "brickle-7134": "kept as saved",
     "brickle-9594": "a store page, pinned in the roadmap",
+    "brickle-4253": "the section label 'Fake Friends' isn't read (an accepted cost)",
     "public-11": PENDING,
     "public-16": PENDING,
     "public-17": PENDING,
```

- [x] **Step 6: Run the gates**

Run: all six gates.
Expected: 608 passed and 19 expected failures, ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

- [x] **Step 7: Commit (owner)** — `Find a section label without a link, a header in a figure, and a longer standfirst`

## Task 8: A box fixed to the window or stuck to an edge isn't read

A new skip rule, **pop-up**: text in a box whose position is fixed or sticky is skipped. It looks only at the elements below the one holding the body, as every skip rule does, so an article inside such a box (a reader view's layer, public-36 and public-37's) is still read. It puts right public-20 (Slate's sign-up box) and public-32 (a push-notification prompt and a video player's "4"), and costs public-68's sticky downloads list (decision 9). `overlaid.html`, from Task 1, has the fixed appeal it needs.

- [x] **Step 1: Write the fixture** `tests/page/fixtures/fixed-page.html` (new)

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>The night ferry</title>
    <style>
      .reader { position: fixed; inset: 0; overflow: auto; }
    </style>
  </head>
  <body>
    <div class="reader">
      <article>
        <h1>The night ferry</h1>
        <p>The night ferry leaves at eleven and reaches the island a little after one, and on a
          clear night the whole crossing is lit by the lighthouse at the harbour mouth.</p>
        <p>Most of the passengers sleep. The few who stay on deck are the ones who have made the
          crossing a hundred times and still come up to watch the light swing round.</p>
      </article>
    </div>
  </body>
</html>
```

- [x] **Step 2: Write the tests** in `tests/page/test_page_script.py`

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -327,6 +327,27 @@ def test_a_page_the_skip_rules_empty_answers_no_sentences(page: Page) -> None:
     assert init(page)["sentences"] == []
 
 
+def test_a_box_fixed_to_the_window_is_not_read(page: Page) -> None:
+    open_fixture(page, "overlaid.html")
+    inject(page)
+    read = paragraphs(init(page))
+    assert read[-1] == (
+        "The log is now in the town museum, open at the page for the night of the great storm."
+    )
+    assert not any("give what you can" in text for text in read)
+
+
+def test_an_article_inside_a_fixed_layer_is_read(page: Page) -> None:
+    """The layer holds the whole article, as a reader view's does."""
+    open_fixture(page, "fixed-page.html")
+    inject(page)
+    assert [text[:24] for text in paragraphs(init(page))] == [
+        "The night ferry",
+        "The night ferry leaves a",
+        "Most of the passengers s",
+    ]
+
+
 def test_sections_after_the_article_are_skipped(page: Page) -> None:
     """References, a journal's back matter, links to see, names and addresses of the authors,
     comments and a reference list aren't read. Acknowledgements, prose after the links, and an
```

- [x] **Step 3: Run them and watch the first fail**

Run: `uv run pytest -q tests/page -k "fixed_to_the_window or inside_a_fixed_layer"`
Expected: FAIL, 1 failed and 1 passed: the appeal is read last (`'Keep the har… this winter.' == 'The log is n… great storm.'`). The second passes before and after: it pins that the rule stops at the element holding the body.

- [x] **Step 4: Implement** in `page/skip.ts`

```diff
diff --git a/page/skip.ts b/page/skip.ts
--- a/page/skip.ts
+++ b/page/skip.ts
@@ -98,6 +98,16 @@ function rules(): Rule[] {
             CALL_TO_ACTION_TEXT.test(collapse(a.textContent ?? "")),
           )),
     },
+    // A pop-up, a sticky banner or a player: a box fixed to the window or stuck to an edge. The
+    // chain stops below the element holding the body, so a body in such a box is still read.
+    {
+      name: "pop-up",
+      skips: (c) =>
+        c.chain.some((e) => {
+          const position = getComputedStyle(e).position;
+          return position === "fixed" || position === "sticky";
+        }),
+    },
     { name: "share", skips: (c) => named(c, SHARE) },
     { name: "contents", skips: (c) => c.chain.some(inContents) },
     {
```

- [x] **Step 5: Take the pages this puts right off the verdict test's list** in `tests/page/test_corpus_verdicts.py`

```diff
diff --git a/tests/page/test_corpus_verdicts.py b/tests/page/test_corpus_verdicts.py
--- a/tests/page/test_corpus_verdicts.py
+++ b/tests/page/test_corpus_verdicts.py
@@ -28,13 +28,11 @@ KNOWN = {
     "public-11": PENDING,
     "public-16": PENDING,
     "public-17": PENDING,
-    "public-20": PENDING,
     "public-27": PENDING,
     "public-28": PENDING,
     "public-29": PENDING,
     "public-30": PENDING,
     "public-31": PENDING,
-    "public-32": PENDING,
     "public-42": PENDING,
     "public-46": PENDING,
     "public-47": PENDING,
```

- [x] **Step 6: Run the gates**

Run: all six gates.
Expected: 612 passed and 17 expected failures, ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

- [x] **Step 7: Commit (owner)** — `Skip text in a box fixed to the window or stuck to an edge`

## Task 9: Readability asked again when a class name deleted the article, and a hidden separator

public-11 (the New Yorker) read almost nothing: Readability deletes an element whose class says "header", "footer", "menu" and the like, and a utility class on the wrapper of the whole article said "header", so it read the footer. When reading without that step keeps at least twice the words and 200 more, the article is read again with all three of Readability's clean-up steps off, since the same class-name scoring also cut its short lines (an interviewee's name). Readability keeps its steps as private flags, so the page script switches them off on the reader before `parse()`. On the same page, a role line whose leading comma is in a hidden span (", Former Secretary of Transportation") wasn't found in the text the page shows; it is now placed without the separator. With this the verdict test's list is down to the pages that stay, which get their reasons (decision 13).

- [x] **Step 1: Write the fixtures** (new)

`tests/page/fixtures/wrapper.html`. Its teaser is over 500 characters, so Readability's own retry doesn't rescue the article, and it is a `<footer>`, as public-11's was, which the boilerplate rule skips once the article is found.

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Ten years of the orchard</title>
  </head>
  <body>
    <div class="page-header-padding">
      <h1>Ten years of the orchard</h1>
      <p>Ten years ago the orchard on the hill was a tangle of brambles and broken branches, and
        the trust that bought it was told by more than one farmer that it would never bear a
        decent crop again, however much money and time anyone was willing to spend on it.</p>
      <p>The volunteers started with the brambles, which took a whole winter to clear, and then
        with the dead wood, which took most of the next one, and only in the third year did they
        dare to prune the living trees, a few branches at a time, watching each one for a season.</p>
      <p>The first harvest filled a single crate. The second filled nine, and by the fifth the
        trust was selling apples at the village market and giving away what it could not sell to
        the school, the shop and anyone who knocked on the gate with a bag.</p>
      <p>Not every tree came back. Eleven of the old trees died in the dry summer of the sixth
        year, and the volunteers argued for months about whether to replant with the old varieties
        or with something hardier, before settling on half of each.</p>
      <p>The new trees will not fruit properly for another decade, which the youngest volunteers
        say is fine, since they intend to be there to pick them, and which the oldest say is also
        fine, since they will have earned the rest by then.</p>
      <p>Asked what the next ten years should bring, the keepers gave three answers: a cider
        press, a proper shed for the ladders, and fewer meetings about bees, which nobody expects
        to get, least of all the keeper who calls the meetings.</p>
    </div>
    <footer class="more-stories">
      <p>More from the valley: the mill that grinds again after forty years, the school that grew
        its own lunch for a whole term, the footpath that the parish council wanted closed and the
        walkers who would not let it go, the choir that sings in the old quarry every midsummer,
        and the bakery that still uses the wood-fired oven its founder built by hand in 1931, with
        bricks from the chapel that burned down the winter before.</p>
      <p>Also this week: the parish's oldest bell-ringer retires after sixty years in the tower,
        the river trust counts more otters than it has in a generation, and a reader writes in
        about the hedge her grandfather laid by the lane in 1948, still standing.</p>
    </footer>
  </body>
</html>
```

`tests/page/fixtures/separator.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Who keeps the orchard</title>
    <style>.separator { display: none; }</style>
  </head>
  <body>
    <main>
      <article>
        <h1>Who keeps the orchard</h1>
        <p>We asked the people who look after the valley's old orchard what the work is really like,
          and what they would change about it if they could change one thing.</p>
        <div class="identity">
          <p class="name">Ada Park</p>
          <p class="role"><span class="separator">, </span>Keeper of the orchard</p>
        </div>
        <p>The pruning, mostly. People imagine the picking is the hard part, but the picking is a
          party; the pruning is three cold months on a ladder making decisions you only find out
          about a year later, and nobody brings cake to the pruning.</p>
        <p>If I could change one thing, it would be the ladder, which is older than I am and
          weighs about as much.</p>
      </article>
    </main>
  </body>
</html>
```

- [x] **Step 2: Write the failing tests** in `tests/page/test_page_script.py`

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -257,6 +257,22 @@ def test_a_cut_piece_is_not_read_across_a_piece_the_page_hides(page: Page) -> No
     assert not any(text.startswith("Park, A.") for text in paragraphs(init(page)))
 
 
+def test_an_article_in_a_wrapper_readability_deletes_is_read(page: Page) -> None:
+    """The wrapper's class says "header", so Readability deletes it and reads the teasers."""
+    open_fixture(page, "wrapper.html")
+    inject(page)
+    read = paragraphs(init(page))
+    assert read[1].startswith("Ten years ago the orchard on the hill")
+    assert not any(text.startswith("More from the valley") for text in read)
+
+
+def test_a_line_opening_with_a_separator_the_page_hides_is_read(page: Page) -> None:
+    """The comma between the name and the role is in a span the page hides."""
+    open_fixture(page, "separator.html")
+    inject(page)
+    assert paragraphs(init(page))[2:4] == ["Ada Park", "Keeper of the orchard"]
+
+
 def test_the_description_is_read_when_readability_chose_no_prose(page: Page) -> None:
     """arXiv's abstract is in a blockquote, which Readability doesn't score, so it chose the
     table of subjects and citations instead."""
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest -q tests/page -k "wrapper_readability or separator_the_page_hides"`
Expected: FAIL, 2 failed: the teasers are read (`assert not True`); the role line isn't read (`['Ada Park', …the pruning.'] == ['Ada Park', … the orchard']`).

- [x] **Step 4: Implement** in `page/extract.ts` (check the `\u2013\u2014` escapes with `cmp`)

One whole-file write; its 3 hunks:

```diff
diff --git a/page/extract.ts b/page/extract.ts
--- a/page/extract.ts
+++ b/page/extract.ts
@@ -136,12 +136,33 @@ function shownSpan(shown: Shown, start: number, end: number): [number, number] {
 }
 
 /** Readability's article, read from a copy of the page whose elements are numbered with their
- * place among the page's, or null when it finds none. */
+ * place among the page's, or null when it finds none. Readability deletes any element whose class
+ * or id says "header", "footer", "menu" and so on, which a utility-class name can say of a wrapper
+ * holding the whole article. When skipping that step keeps at least twice the words and 200 more,
+ * the article is read again with all of Readability's clean-up steps off, since the same
+ * class-name scoring that deleted the wrapper also cuts short lines (an interviewee's name)
+ * inside it. */
 function readArticle() {
+  const first = parseArticle(0);
+  const words = (article: ReturnType<typeof parseArticle>) =>
+    article?.textContent?.split(/\s+/).filter(Boolean).length ?? 0;
+  const [kept, retried] = [words(first), words(parseArticle(STRIP_UNLIKELYS))];
+  return retried >= 2 * kept && retried - kept >= 200 ? parseArticle(CLEAN_UP) : first;
+}
+
+// Readability's flags, which it keeps privately: strip unlikely candidates, weigh class names,
+// clean conditionally.
+const STRIP_UNLIKELYS = 0x1;
+const CLEAN_UP = 0x7;
+
+/** Readability's article with the given flags switched off. */
+function parseArticle(off: number) {
   const copy = document.cloneNode(true) as Document;
   let n = 0;
   for (const element of copy.getElementsByTagName("*")) element.setAttribute(ORIGIN, String(n++));
-  return new Readability<Element>(copy, { serializer: (node) => node as Element }).parse();
+  const reader = new Readability<Element>(copy, { serializer: (node) => node as Element });
+  (reader as unknown as { _flags: number })._flags &= ~off;
+  return reader.parse();
 }
 
 /** What is read on the page, as blocks in reading order. */
@@ -152,7 +173,7 @@ export function extract(): Block[] {
   const stream = buildStream(document.body);
   const visible = visibility();
   const shown = visibleText(stream, visible);
-  const found = runs(article.content);
+  const found = runs(article.content).map((run) => withoutHiddenSeparator(run, shown.text));
   const pieces: (Piece | null)[] = align(
     found.map((run) => run.text),
     shown.text,
@@ -264,6 +285,15 @@ function between(pieces: (Piece | null)[], i: number, length: number): [number,
   return [after, before];
 }
 
+/** A piece whose text starts with a separator the page hides (", Former Secretary" after a name,
+ * where the comma is a hidden span) isn't found in what the page shows, but is found without it.
+ * A piece found as it stands is left as it is. */
+function withoutHiddenSeparator(run: Run, shown: string): Run {
+  if (shown.includes(run.text)) return run;
+  const text = run.text.replace(/^[\s,;:|\u2013\u2014-]+/, "");
+  return text !== run.text && text !== "" && shown.includes(text) ? { ...run, text } : run;
+}
+
 /** A piece not found in what the page shows is looked for in its hidden text, between its
  * placed neighbours, since Readability judges visibility only by inline style and attributes.
  * Found there, it holds its place, so the pieces either side of it can't be recovered across
```

- [x] **Step 5: Give the pages that stay their reasons** in `tests/page/test_corpus_verdicts.py`

One whole-file write; its 2 hunks:

```diff
diff --git a/tests/page/test_corpus_verdicts.py b/tests/page/test_corpus_verdicts.py
--- a/tests/page/test_corpus_verdicts.py
+++ b/tests/page/test_corpus_verdicts.py
@@ -13,10 +13,6 @@ from corpus import captures, load, replay
 from playwright.sync_api import Page
 from test_page_script import init, inject, texts
 
-# Read differently from their verdicts until the header and page-structure rules land: each rule
-# takes the pages it puts right off the list below.
-PENDING = "waits for the header and page-structure rules"
-
 # Pages read differently from their verdicts, on purpose. The owner kept brickle-7134's verdict
 # as saved, unsure what is right for a book on the Internet Archive, and brickle-9594, an
 # Amazon book page, reads its ratings and product details as well, which the roadmap's
@@ -24,21 +20,22 @@ PENDING = "waits for the header and page-structure rules"
 KNOWN = {
     "brickle-7134": "kept as saved",
     "brickle-9594": "a store page, pinned in the roadmap",
+    # Gaps the roadmap's "Known gaps in page extraction" numbers, and costs it records as
+    # accepted.
     "brickle-4253": "the section label 'Fake Friends' isn't read (an accepted cost)",
-    "public-11": PENDING,
-    "public-16": PENDING,
-    "public-17": PENDING,
-    "public-27": PENDING,
-    "public-28": PENDING,
-    "public-29": PENDING,
-    "public-30": PENDING,
-    "public-31": PENDING,
-    "public-42": PENDING,
-    "public-46": PENDING,
-    "public-47": PENDING,
-    "public-64": PENDING,
-    "public-68": PENDING,
-    "public-70": PENDING,
+    "public-16": "the author box after the article isn't read (gap 3)",
+    "public-17": "the author box after the article isn't read (gap 3)",
+    "public-27": "the 'Authors' label above the names isn't read (an accepted cost)",
+    "public-28": "the authors after the article and the hero's caption aren't read (gap 3)",
+    "public-29": "the authors after the article aren't read (gap 3)",
+    "public-30": "a short standfirst isn't read, a promo and a credit are (gaps 9 and 4)",
+    "public-31": "a promo and an image credit after the article are read (gap 4)",
+    "public-42": "the site's name is read as the headline, the closing date isn't (gaps 6, 4)",
+    "public-46": "Readability takes the sidebar for the post (gap 1)",
+    "public-47": "Readability takes the sidebar for the post (gap 1)",
+    "public-64": "the links to other sessions after the article are read (gap 2)",
+    "public-68": "a sticky box's details aren't read (an accepted cost), nor the headline (gap 8)",
+    "public-70": "a player's 'Listen to article' is read (gap 10)",
 }
 
 
```

- [x] **Step 6: Run the gates**

Run: all six gates.
Expected: 615 passed and 16 expected failures (brickle-7134, brickle-9594, brickle-4253 and 13 public pages), ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

- [x] **Step 7: Commit (owner)** — `Ask Readability again when a class name deleted the article, and place a line without a hidden separator`

## Task 10: The owner's walk of the nine pages in Safari (owner, the agent listing each step in the chat)

The slice's last check is by ear, in the owner's Safari, on the live pages of the walk that started the slice: public-16 (Ars Technica, T-Mobile), public-28 and public-29 (The Conversation), public-40 (Julia Evans), public-42 (Simon Willison), public-47 (kottke.org), public-70 (Google's Gemini 4 post), public-11 (The New Yorker) and public-00 (the Guardian); their addresses are in the roadmap's *Header and page-structure failures on live public pages*. Before the walk the agent checks that each live page still holds what its step listens for, names any that changed, and puts every step in the chat turn, numbered, with what the owner should hear and what they are judging: the opening (section label, headline, standfirst, byline, date, in that order, and nothing from metadata), and a skip through the body for anything that isn't the article. What is expected on each is what the verdict test checks on its capture, less the gaps the verdict test names (public-28 and public-29's authors after the article, public-42's site name and closing date, public-47's sidebar, public-70's "Listen to article"), and the Guardian's interstitial, which is the misbehaving-pages slice's. The `smoke_safari.py` check, which no gate runs, is the owner's to run in the same sitting (decision 10).

- [x] **Step 1:** the agent checks the live pages and lists the walk in the chat.
- [x] **Step 2:** the owner walks the nine pages and reports; a failure is fixed through the approval flow as an added task, or named and homed.
- [x] **Step 3:** the owner runs `uv run python scripts/smoke_safari.py`, with their own Safari windows closed first: the script opens and closes a window of its own, and closing one has closed the owner's other windows before (AGENTS.md).

## Close out the slice

- [x] Review the slice's diffs end to end; walk the index's 6b entry line by line against what landed, and re-home every remainder (agent).
- [x] Amend the spec where the slice deviated from its letter, and §7's two capture-script items as done (agent).
- [x] Amend the spec's §4.1 (*Unplaced sentences*, and step 4's "read without a highlight") and §5.1's headline, byline and date bullets to say nothing is read from metadata and the `unplaced` field has no producer (decision 10) (agent).
- [x] AGENTS.md: a stack note that captures keep JSON-LD and fixed and sticky positions (and the owner's 48 captures don't hold them); one that Readability tries again without its unlikely-candidate step when its article is under 500 characters, so a fixture for a rule about that step needs an article and a teaser over it; one that a sentence's range can run over text the page hides, which the replay check leaves out (decision 11); one that the review view's text for a line held hidden text, so a verdict saved before this slice may quote it; narrow the note that the public set has never been judged to the pages without a verdict (agent).
- [x] Write the slice index's Result note and tick this plan's boxes (agent).
- [ ] Merge (owner): `git checkout main && git merge phase2-slice6b-header-structure`

## Done when

The owner has judged the nine walk pages, `safari-guardian` and the flagged public pages, and the page script reads each as judged or its failure is named in the verdict test with its home in the roadmap; the owner's 48 verdicts still pass, except brickle-4253's "Fake Friends" (decision 9) and the two kept from before (brickle-7134, brickle-9594); the nine walk pages are heard right in the owner's Safari; all six gates are green.

## Self-review

- **Index coverage:** the pages judged (decisions 1 and 3; Steps 5 and 6); the rules for a byline and date on the page, the header's order, a site title, and a sidebar (Step 5, then Part 3), with pop-ups present at `init` pinned in the roadmap instead (decision 4); captures that record a page's metadata, with `sentences.json` taken out (Tasks 1 and 2); fixtures per structure, verdict tests for the public pages judged, the replay invariants on all (Part 3); the walk in the owner's Safari (Part 3's last task).
- **Spec §7's homes:** "stop recording `sentences.json`" and "refuse a capture still at `about:blank`" are Task 2. Nothing else in §7 names this slice.
- **Not this slice's:** screen-reader-only text (the roadmap's B, measured on live pages) unless the session finds it in a header; text that appears after `init` (spec §5.3, slice 7); the flex-box highlight in Safari (the on-page controls phase).
- **Risks:** the session's size (B2 limits it to flagged pages, and it closes on named exceptions); a public page that changed since its retake, which Step 1 reports; the Guardian box not showing in Safari again, which Step 2 handles by trying the other walk pages.
