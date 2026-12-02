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

- [ ] The owner starts the server and opens the review view in Safari; the agent lists each step of the first look in the chat turn.
- [ ] Fix whatever the harness gets wrong before judging anything.

## Step 5: Rules, walk pages first (owner and agent, iterating)

- [ ] The nine walk pages and `safari-guardian` first, then the three verdicts decision 5 changes, then the flagged public pages. The owner says what's wrong in their own words; the agent turns it into a rule, reruns, and reports every page whose reading changed (with links, marked against verdicts), so a rule's reach is seen before it is kept. A ruling on one page that would change a rule everywhere is brought as the rule, with its reach and options (AGENTS.md).
- [ ] Settle: finding a byline and date on the page; the header's order; what a site title is (so it isn't read as the headline); what a sidebar is. Pop-ups and overlays are pinned, not settled here (decision 4).
- [ ] The owner's 48 verdicts guard every change: any of them a rule moves is shown before the rule is kept.
- [ ] The owner batches notes as they like; the agent holds its reply until they say they're done.

## Step 6: Verdicts (owner)

- [ ] The nine walk pages and `safari-guardian`, then each flagged public page, get a `verdict.json`. The three owner verdicts decision 5 changes are saved again, with a note saying why.
- [ ] Close on named exceptions (prototypes/README): when the remaining pages stop changing rules, the agent offers to wrap up, and each page left disagreeing is named with a reason and a home.

## Step 7: Close the session (agent, then owner)

- [ ] The prototype's README: the slice it served, what it answered, how to run it, what Part 3 ports and what is throwaway.
- [ ] Write the rules into the spec (§5.1) and the slice index; record anything decided not to handle, each with its home.
- [ ] Run the gates (nothing they cover has changed).
- [ ] Commit (owner): the prototype, `Add the header design session's prototype: the page script's copy, the review view and the flags`.

---

# Part 3 — The rules in the page script

Written into this plan after Step 7 by the planning model, then verified in scratch like Part 1 (each task's tests red before its code, the corpus linked in, every **Expected:** observed) and presented for sign-off before Task 4 starts. The implementation model builds it. Its shape, from the session's outcome: a fixture for each structure found, each rule test-first; the verdict test over every page judged (the owner's and the public ones); the replay invariants on all captures; and, as its last task, the owner's walk of the nine pages in their Safari, every step in the chat turn.

## Close out the slice

- [ ] Review the slice's diffs end to end; walk the index's 6b entry line by line against what landed, and re-home every remainder (agent).
- [ ] Amend the spec where the slice deviated from its letter, and §7's two capture-script items as done (agent).
- [ ] AGENTS.md: a stack note that captures keep JSON-LD and fixed and sticky positions (and the owner's 48 captures don't hold them); narrow the note that the public set has never been judged to the pages without a verdict (agent).
- [ ] Write the slice index's Result note and tick this plan's boxes (agent).
- [ ] Merge (owner): `git checkout main && git merge phase2-slice6b-header-structure`

## Done when

The owner has judged the nine walk pages, `safari-guardian` and the flagged public pages, and the page script reads each as judged or its failure is named and homed; the owner's 48 verdicts still pass, except the three decision 5 changes, which are saved again; the nine walk pages are heard right in the owner's Safari; all six gates are green.

## Self-review

- **Index coverage:** the pages judged (decisions 1 and 3; Steps 5 and 6); the rules for a byline and date on the page, the header's order, a site title, and a sidebar (Step 5, then Part 3), with pop-ups present at `init` pinned in the roadmap instead (decision 4); captures that record a page's metadata, with `sentences.json` taken out (Tasks 1 and 2); fixtures per structure, verdict tests for the public pages judged, the replay invariants on all (Part 3); the walk in the owner's Safari (Part 3's last task).
- **Spec §7's homes:** "stop recording `sentences.json`" and "refuse a capture still at `about:blank`" are Task 2. Nothing else in §7 names this slice.
- **Not this slice's:** screen-reader-only text (the roadmap's B, measured on live pages) unless the session finds it in a header; text that appears after `init` (spec §5.3, slice 7); the flex-box highlight in Safari (the on-page controls phase).
- **Risks:** the session's size (B2 limits it to flagged pages, and it closes on named exceptions); a public page that changed since its retake, which Step 1 reports; the Guardian box not showing in Safari again, which Step 2 handles by trying the other walk pages.
