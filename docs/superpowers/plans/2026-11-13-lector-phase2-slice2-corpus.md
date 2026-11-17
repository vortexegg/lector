# Lector Phase 2 · Slice 2 — Corpus capture: Implementation Plan

This slice builds the corpus the rest of the phase is judged on: a capture of a page that replays offline in WebKit with the same text showing, a script that captures 80 public articles in Playwright's WebKit, and a script the owner runs to capture 50 of their brickle bookmarks from their own Safari. Each capture keeps the sentences the current page script read on the live page, and the page tests replay every capture against them. Nothing here changes what Lector reads: the extraction design session is slice 3, and Readability arrives in slice 4.

Source of truth for the design is [the spec](../specs/2026-11-12-lector-phase-2-reading-any-article-design.md) §3 (S1) and §4.1 (*The corpus*); the slice's scope is the Slice 2 entry in [the index](2026-11-12-lector-phase2-slices.md).

Branch: `phase2-slice2-corpus`, off `main` at `b485616`.

## Global constraints

- **Files touched, and only these:** `pyproject.toml`, `package.json`, `.gitignore`, `page/capture.ts`, `scripts/corpus.py`, `scripts/capture_public.py`, `scripts/public_corpus.json`, `scripts/capture_corpus.py`, `tests/page/test_capture.py`, `tests/page/test_corpus_replay.py`, `tests/page/fixtures/styled.html`, `tests/page/fixtures/styled.css`, `tests/page/fixtures/footnoted.html`, `tests/test_corpus.py`, `tests/test_capture_public.py`, `tests/test_capture_corpus.py`; then the agent's docs: `README.md`, `AGENTS.md`, this plan, the spec and the slice index.
- **Every task ends green on every gate** (`uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`) and is its own commit, the owner's to make (Task 7's docs are the agent's).
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in plan order. A file written in two tasks (`tests/page/test_capture.py`, `scripts/corpus.py`) is written whole each time.
- **Commands that aren't gates ask for approval each time.** Task 4's run of `scripts/capture_public.py` loads 80 public pages over the network in the agent's own headless WebKit; it touches no Safari.
- **`scripts/capture_corpus.py` is the owner's alone to run, `--dry-run` included**: it reads the brickle library, and without `--dry-run` it drives the owner's Safari. The agent never runs it, never opens the library, and shows nothing from the owner's captures in chat but ids, counts and the script's own one-line messages.
- **No capture is committed.** `data/` is gitignored; the public URL list is committed, its captures aren't (other people's text).

## Decisions made before planning

1. **One capture window, reused, never closed by the script** (owner, 2026-11-13). The script opens one Safari window, loads each bookmark into its one tab in turn, and leaves the window for the owner to close. On 2026-11-12, scripts that closed their own Safari window also closed the owner's other windows, cause unknown (the tabs slice owns it); this keeps `close window` out of the run entirely. The spec's "opens each in a Safari window of its own … and closes the window" is amended in Task 7.
2. **The sample** (owner, 2026-11-13): 50 bookmarks, taken from each year saved in turn, at most two from any one site (`www.` ignored), drawn with the fixed seed `20261113`, so every run picks the same ones and `--count 2` gives the first two of the 50. Left out (agent): banished bookmarks; links to PDFs; anything not `http(s)`. (The plan first also left out bookmarks typed video, audio, software or search, from a schema assumed and not checked against the owner's library; its `type` is empty for every live bookmark, so nothing is left out for it, and a video or audio link is captured like any other page.) Each bookmark's year is its earliest `item_saved_date`. `--dry-run` lists the sample without touching Safari. The library is opened read-only through a `file:…?mode=ro` URI.
3. **Pages whose HTML can't be read back as the page was** (owner, 2026-11-13). A script can arrange elements in ways HTML can't express, such as a box inside a paragraph; reading the HTML back ends the paragraph at the box. The capture reads its own HTML back with a `DOMParser`, compares where each element holding text sits, and reports the first one out of place as `differs_at` (kept in `meta.json`). The replay test compares every capture, and skips a marked one only when its sentences do differ, naming where. Set aside: capturing the element tree as JSON and rebuilding it by script (faithful, but `page.html` stops being a file one can open, and rebuilding has its own failures, such as attribute names HTML accepts and `setAttribute` refuses), and leaving such pages out (it loses exactly the footnote-heavy blogs). If the owner's corpus marks many pages, the design session can reopen the JSON route.
4. **The capture declares UTF-8 itself** (agent, forced by the scratch run). Playwright's WebKit ignores the charset of a response a route fulfils, so a page whose encoding came from its HTTP header (Nature's) replayed as Windows-1252. The capture is always kept as UTF-8, so it removes the page's own charset declarations and puts `<meta charset="utf-8">` first in the head.
5. **Each capture keeps the sentences read live** (agent): `sentences.json` is the page script's `init` answer on the live page, and the replay test compares against it. Slice 4 replaces the extractor, which makes these stale; slice 4 decides whether to recapture or compare against `verdict.json` alone (recorded in its index entry in Task 7).
6. **The capture code is its own esbuild entry, `page/capture.ts`, built to `scripts/capture.js`** (agent), gitignored like the page script, and not in the Python package, since the app never uses it. (In chat on 2026-11-13 I said it would sit next to the page script; it sits next to the scripts that use it instead.) The build wraps the bundle in a function, so `--global-name` makes no global, and its completion value is `{html, differsAt}` as JSON.
7. **One corpus module, `scripts/corpus.py`** (agent): the layout on disk, the replay, the wait for a page to settle and the capture loop, shared by both capture scripts, the tests and slice 3's prototype. Tests import it through pytest's `pythonpath`, and basedpyright resolves it through `extraPaths`. (In chat I said the replay helper would live in `tests/page/`; one module keeps the writer and the readers of the layout together.)
8. **When a page has settled** (agent): a document other than the one before (a new `performance.timeOrigin`), `readyState` complete, not `about:blank`, and its `innerText` length unchanged for 2 s, looked at every 0.25 s; after 20 s it is captured anyway, with `settled: false`.
9. **A failure is reported and skipped; only a closed capture window stops a run; a rerun fills the gaps** (agent). `meta.json` is written last, so a capture cut short isn't counted as done.
10. **Playwright loads each public page in a browser context of its own** (agent, forced by the scratch run). With one tab, 11 of 80 loads failed; with a new tab per page in one context, 34 failed, in streaks, each `Page.goto: unknown error`; with a context per page, as the spike did, none did.
11. **The public set is the spike's 80 URLs** (agent, settles spec §9), copied to `scripts/public_corpus.json`, paywalled pages included: they are the "no article" rule's examples.
12. **The capture leaves out scripts and every `on…` attribute** (agent), since an `onerror` would run the page's code in a replay, and keeps the page's doctype, so a quirks-mode page replays in quirks mode.

## What was verified before this plan was written

Every line below was applied, task by task, to a disposable worktree of `b485616` with this plan file added (`UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`, `wheels/` linked in, `npm ci` run) and run there. Each task's **Expected:** line was observed in that copy. The scratch copy holds no `data/corpus/` until Task 4's run, as the real tree doesn't.

Specifically checked, rather than assumed:

- **The baseline:** 229 passed, in scratch as in the real tree.
- **The replay aborts what it should, and the test can tell:** a first version of the request test pointed at `.invalid` hosts, and a mutant replay that let requests through (`route.continue_()`) still passed, since those hosts fail at DNS anyway. Against the local `Server`, the same mutant fails (`server.paths` not empty). The frame's request fails only after `load`, hence the wait on it.
- **Each capture rule is pinned by a test that fails without it:** with no `display` marks, no `shown` marks, or marks taken from layout boxes instead of the computed style, the styled fixture's replay differs; with `on…` attributes kept, the scripts-and-handlers test fails; marking the live page instead of the copy fails the replay and the page-left-as-it-was tests; a build without the wrapping function leaks `lectorCapture` and fails the classic-script test.
- **The encoding:** in Playwright's WebKit, a fulfilled page with no `<meta charset>` decodes as `windows-1252` however the charset is passed (`content_type` or `headers`, `str` or `bytes` body), so "houses—circa" became "housesâ€”circa" on Nature's article. Both encoding tests (a header-only UTF-8 page, a Latin-1 page with its own meta) failed before the fix and pass after.
- **The self-check, against the public set:** the first rule (every element, by depth and name) marked pages for a script's iframe or style in the head, which reading back moves to the body without changing a word. Counting only elements that hold text cleared those, but marked two New Yorker pages, whose consent dialog, hidden, holds a box inside a paragraph. Leaving out what the live page didn't display cleared those. Each step has a fixture case that fails the rule before it (the styled fixture's head iframe and hidden-dialog box) and `<noscript>` contents are left out for the same reason (a `DOMParser` parses them as elements). A box moved out of a paragraph that is itself hidden still counts, since it shows once moved; that test documents the boundary rather than catching a likely mutant.
- **The footnote case is the real one:** on pron.github.io's "Why Writing Correct Software Is Hard", bigfoot.js puts a `<div>` inside each footnoted paragraph; replayed, those paragraphs end at the footnote and 20 sentences are lost. The final capture marks it, and the replay test skips it naming where.
- **The capture loop:** seven mutants each fail exactly their test: the old page or `about:blank` counted as the new one; no quiet spell; earlier captures redone; a closed tab treated as a failure; a probe error ending the wait; the page script left on the page.
- **The sampler:** eight mutants each fail: the latest date instead of the earliest; banished kept; PDFs kept; no per-site cap; `www.` counted as a different site; the sample depending on the library's row order; Safari's -1728 not mapped to a closed window. A `file:…?mode=ro` URI on a path with a space opens the library and refuses a write ("attempt to write a readonly database").
- **The brickle schema, checked against the owner's own file (2026-11-14):** the first version of the sampler read tables (`field`, `item_value`) that the owner's library doesn't have, and the owner's first `--dry-run` failed with `no such table: item_value`. The agent didn't open the library; the owner ran `.schema` and a count of `item.type` (every live bookmark's is NULL). The query now reads `item` and `item_saved_date`, and ran in scratch against the owner's DDL pasted verbatim into a throwaway database: the earliest date came back and the PDF was left out.
- **The AppleScript compiles against Safari's dictionary** (`osacompile`, which sends Safari nothing): the window-opening script, `set URL of tab 1 of window id N`, and `do JavaScript … in tab 1 of window id N`. Safari's `Safari.sdef` gives a tab's `URL` no `access="r"`, so it can be set.
- **Loading the public set:** in one tab, 69 of 80 loaded and the 11 failures (eight in a row) loaded on a rerun; with a new tab per page in one context, 46 loaded, the 34 failures in streaks, each `Page.goto: unknown error`; with a context per page, all 80 loaded, in two separate runs (6 to 7 minutes, about 30 MB). Four pages that failed loaded at once in a fresh browser, so the fault builds up within a context.
- **The public set replays:** of 80 captures, 5 are marked by the self-check; 4 of those still replay with the same sentences and pass, and 1 (the footnote essay) is skipped; the other 75 pass. Replaying all 80 takes about 24 s.
- **A scratch hazard:** `uv run` rebuilds `scripts/capture.js` whenever `page/*.ts` changed, so running tests while a capture ran from the same tree switched its capture code mid-run. The plan's own runs don't overlap; the stack note in Task 7 records it.

---

## Task 1: Replay a page offline

The replay helper serves a page's HTML at its own URL in WebKit and aborts every other request, so a capture reads the same offline as it did live. It comes first because every later test leans on it. Its tests use the hand-written fixtures' own files, since there is no capture code yet.

- [x] **Step 1: Write the tests** in `tests/page/test_capture.py` (new). The local `Server` answers whatever it's asked and records each path, so "nothing reached the network" is a list that must stay empty; its `pages` serve Task 2's encoding tests.

```python
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from corpus import replay
from playwright.sync_api import Page
from test_page_script import FIXTURES, init, inject, open_fixture

# Where a replayed fixture claims to be. `.invalid` never resolves.
SITE = "https://lector.invalid"


class Server:
    """A local web server that answers each path in `pages` with its content type and body,
    any other with nothing, and remembers each path asked for."""

    def __init__(self) -> None:
        self.paths: list[str] = []
        self.pages: dict[str, tuple[str, bytes]] = {}
        paths, pages = self.paths, self.pages

        class Answer(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                paths.append(self.path)
                content_type, body = pages.get(self.path, ("text/plain", b""))
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Answer)
        self.url = f"http://127.0.0.1:{self.http.server_port}"


@pytest.fixture
def server() -> Iterator[Server]:
    running = Server()
    threading.Thread(target=running.http.serve_forever, daemon=True).start()
    yield running
    running.http.shutdown()
    running.http.server_close()


def read_opened(page: Page, name: str) -> Any:
    open_fixture(page, name)
    inject(page)
    return init(page)["sentences"]


def read_replayed(page: Page, name: str, html: str) -> Any:
    replay(page, f"{SITE}/{name}", html)
    inject(page)
    return init(page)["sentences"]


def test_a_replay_sends_no_request_to_the_network(page: Page, server: Server) -> None:
    html = (
        f'<!doctype html><iframe src="{server.url}/frame.html"></iframe>'
        f'<link rel="stylesheet" href="{server.url}/site.css"><p>Words.</p>'
        f'<img src="{server.url}/photo.png"><script src="{server.url}/app.js"></script>'
    )
    # The frame's request can be made after the page has loaded, so wait for it to fail.
    with page.expect_event(
        "requestfailed", lambda request: request.url.endswith("/frame.html"), timeout=5000
    ):
        replay(page, f"{server.url}/story.html", html)
    assert server.paths == []


@pytest.mark.parametrize("name", ["article.html", "no-article.html"])
def test_a_fixture_replayed_from_its_file_reads_as_when_opened(page: Page, name: str) -> None:
    opened = read_opened(page, name)
    html = (FIXTURES / name).read_text(encoding="utf-8")
    assert read_replayed(page.context.new_page(), name, html) == opened
```

- [x] **Step 2: Let the tests import from `scripts/`** in `pyproject.toml`: under `[tool.basedpyright]`, after `typeCheckingMode`

```toml
# The tests import the corpus helpers from scripts/, which isn't itself checked.
extraPaths = ["scripts"]
```

and under `[tool.pytest.ini_options]`, after `testpaths`

```toml
# The corpus helpers the tests share with the capture scripts.
pythonpath = ["scripts"]
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest tests/page/test_capture.py -q`
Expected: FAIL at collection, `ModuleNotFoundError: No module named 'corpus'`

- [x] **Step 4: Implement** in `scripts/corpus.py` (new)

```python
"""The extraction corpus: pages captured from Safari or WebKit and replayed offline in WebKit.

The capture scripts, the page tests and the extraction prototypes all use this module.
"""

from collections.abc import Callable

from playwright.sync_api import Page, Route


def replay(page: Page, url: str, html: str) -> None:
    """Opens a captured page at its own URL, aborting every other request it makes: its
    styles, scripts, images and frames."""
    page.route("**/*", _serving(url.split("#")[0], html))
    page.goto(url, wait_until="load")


def _serving(url: str, html: str) -> Callable[[Route], None]:
    # A factory rather than a lambda with a default argument: Playwright passes a handler
    # the request as well when it declares a second parameter.
    def handle(route: Route) -> None:
        request = route.request
        if request.url == url:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        else:
            route.abort()

    return handle
```

- [x] **Step 5: Run the gates**

Run: `uv run pytest -q` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: `232 passed, 3 warnings` · `All checks passed!` · `58 files already formatted` · `0 errors, 0 warnings, 0 notes` · tsc clean · Biome `Checked 10 files`

- [x] **Step 6: Commit (owner)** — `Add an offline replay of a page in WebKit that aborts every other request`

## Task 2: The capture code

`page/capture.ts` copies the live page as HTML that replays with the same text showing: each element's computed visibility recorded and re-applied by one rule, scripts and `on…` attributes left out, UTF-8 declared, and a self-check of whether the HTML reads back as the page was (decision 3). It is bundled to `scripts/capture.js` beside the page script. The fixtures are the cases the scratch run and the spike found: `styled.html` hides text only through an external style sheet (which a replay never loads), holds a `display: contents` box, and has a script that puts an iframe in the head and a box inside a paragraph of a hidden dialog, which reading back moves without changing what's read; `footnoted.html` does what the footnote script on pron.github.io does.

- [x] **Step 1: The fixtures** in `tests/page/fixtures/` (new): `styled.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Harbour Weather</title>
    <link rel="stylesheet" href="styled.css">
  </head>
  <body>
    <article>
      <h1>Harbour Weather</h1>
      <p>The wind turned north on Tuesday. By evening the harbour was full of boats.</p>
      <div class="tucked"><p>This paragraph is hidden by the style sheet.</p></div>
      <div class="veiled">
        <p>This paragraph is invisible but keeps its space.</p>
        <p class="unveiled">This paragraph shows inside an invisible box.</p>
      </div>
      <div class="unboxed"><p>This paragraph sits in a box that draws nothing of its own.</p></div>
      <p>Fishermen stayed ashore until Friday. The ferry ran late all week.</p>
      <button type="button" onclick="document.title = 'Clicked'">Tell a friend</button>
      <!-- As some pages' scripts do: an iframe in the head, which reading HTML back puts in the
        body, and a box inside a paragraph in a hidden dialog, which it moves out of the
        paragraph but not out of the dialog. -->
      <script>
        document.head.append(document.createElement("iframe"));
        const note = document.createElement("div");
        note.textContent = "A note in a hidden dialog.";
        document.querySelector(".tucked p").append(note);
      </script>
      <noscript><p>Turn on JavaScript to see the forecast.</p></noscript>
    </article>
  </body>
</html>
```

`styled.css`

```css
.tucked { display: none; }
.veiled { visibility: hidden; }
.unveiled { visibility: visible; }
.unboxed { display: contents; }
```

and `footnoted.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Footnoted</title>
  </head>
  <body>
    <article>
      <p id="noted">Gödel announced his result in 1930. Hilbert spoke the next day.</p>
      <p>Nobody noticed at first.</p>
    </article>
    <script>
      // As footnote scripts do: the marker in a box of its own, inside the paragraph.
      const marker = document.createElement("div");
      marker.textContent = "1";
      document.getElementById("noted").append(marker);
    </script>
  </body>
</html>
```

- [x] **Step 2: Write the tests** in `tests/page/test_capture.py` (whole file; Task 1's tests unchanged, the imports and `capture` helper added, and the new tests after them)

```python
import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from corpus import capture_script, replay
from playwright.sync_api import Page
from test_page_script import FIXTURES, SNAPSHOT, init, inject, open_fixture, texts

# Where a replayed fixture claims to be. `.invalid` never resolves.
SITE = "https://lector.invalid"


class Server:
    """A local web server that answers each path in `pages` with its content type and body,
    any other with nothing, and remembers each path asked for."""

    def __init__(self) -> None:
        self.paths: list[str] = []
        self.pages: dict[str, tuple[str, bytes]] = {}
        paths, pages = self.paths, self.pages

        class Answer(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                paths.append(self.path)
                content_type, body = pages.get(self.path, ("text/plain", b""))
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Answer)
        self.url = f"http://127.0.0.1:{self.http.server_port}"


@pytest.fixture
def server() -> Iterator[Server]:
    running = Server()
    threading.Thread(target=running.http.serve_forever, daemon=True).start()
    yield running
    running.http.shutdown()
    running.http.server_close()


def capture(page: Page) -> Any:
    """Runs the capture code as the capture scripts do, and answers its completion value."""
    return json.loads(page.evaluate("script => (0, eval)(script)", capture_script()))


def read_opened(page: Page, name: str) -> Any:
    open_fixture(page, name)
    inject(page)
    return init(page)["sentences"]


def read_replayed(page: Page, name: str, html: str) -> Any:
    replay(page, f"{SITE}/{name}", html)
    inject(page)
    return init(page)["sentences"]


def test_a_replay_sends_no_request_to_the_network(page: Page, server: Server) -> None:
    html = (
        f'<!doctype html><iframe src="{server.url}/frame.html"></iframe>'
        f'<link rel="stylesheet" href="{server.url}/site.css"><p>Words.</p>'
        f'<img src="{server.url}/photo.png"><script src="{server.url}/app.js"></script>'
    )
    # The frame's request can be made after the page has loaded, so wait for it to fail.
    with page.expect_event(
        "requestfailed", lambda request: request.url.endswith("/frame.html"), timeout=5000
    ):
        replay(page, f"{server.url}/story.html", html)
    assert server.paths == []


@pytest.mark.parametrize("name", ["article.html", "no-article.html"])
def test_a_fixture_replayed_from_its_file_reads_as_when_opened(page: Page, name: str) -> None:
    opened = read_opened(page, name)
    html = (FIXTURES / name).read_text(encoding="utf-8")
    assert read_replayed(page.context.new_page(), name, html) == opened


def test_the_styled_fixture_hides_text_only_through_its_style_sheet(page: Page) -> None:
    open_fixture(page, "styled.html")
    inject(page)
    read = texts(init(page))
    assert "This paragraph is hidden by the style sheet." not in read
    assert "This paragraph is invisible but keeps its space." not in read
    assert "This paragraph shows inside an invisible box." in read
    assert "This paragraph sits in a box that draws nothing of its own." in read


@pytest.mark.parametrize("name", ["article.html", "no-article.html", "styled.html"])
def test_a_captured_fixture_replays_as_it_read_live(page: Page, name: str) -> None:
    opened = read_opened(page, name)
    captured = capture(page)
    assert captured["differsAt"] is None
    assert read_replayed(page.context.new_page(), name, captured["html"]) == opened


def test_a_capture_says_where_its_html_reads_back_differently(page: Page) -> None:
    """A script can put a box inside a paragraph, which HTML can't express: reading the HTML
    back ends the paragraph at the box."""
    open_fixture(page, "footnoted.html")
    assert capture(page)["differsAt"] == "html > body > article > p > div"


def test_a_box_that_reading_back_moves_out_of_a_hidden_paragraph_counts(page: Page) -> None:
    """The box isn't hidden itself, only its paragraph is, so once moved out it shows."""
    open_fixture(page, "styled.html")
    page.evaluate(
        """() => {
            const paragraph = document.createElement("p");
            paragraph.style.display = "none";
            const box = document.createElement("div");
            box.textContent = "Shown once moved.";
            paragraph.append(box);
            document.querySelector("article").append(paragraph);
        }"""
    )
    assert capture(page)["differsAt"] is not None


def test_a_capture_leaves_out_scripts_and_event_handler_attributes(page: Page) -> None:
    open_fixture(page, "styled.html")
    html = capture(page)["html"]
    assert "<script" not in html
    assert "onclick" not in html
    assert "Tell a friend" in html


def test_capturing_leaves_the_page_as_it_was(page: Page) -> None:
    open_fixture(page, "styled.html")
    before = page.evaluate(SNAPSHOT)
    capture(page)
    assert page.evaluate(SNAPSHOT) == before


def test_run_as_a_classic_script_the_capture_adds_no_global(page: Page) -> None:
    open_fixture(page, "styled.html")
    before = set(page.evaluate("Object.getOwnPropertyNames(window)"))
    page.add_script_tag(content=capture_script())
    assert set(page.evaluate("Object.getOwnPropertyNames(window)")) == before


# A page whose encoding only its HTTP header gives, and one that names its own, each with the
# first sentence read from it.
ENCODED = [
    (
        "text/html; charset=utf-8",
        "<!doctype html><title>Houses</title>"
        "<p>Houses\u2014circa 140\u2014were built. Most still stand.</p>".encode(),
        "Houses\u2014circa 140\u2014were built.",
    ),
    (
        "text/html",
        '<!doctype html><meta charset="iso-8859-1"><title>Caf\u00e9</title>'
        "<p>The caf\u00e9 opened in May. It closed in June.</p>".encode("latin-1"),
        "The caf\u00e9 opened in May.",
    ),
]


@pytest.mark.parametrize(
    ("content_type", "body", "first"), ENCODED, ids=["utf-8-header", "latin-1-meta"]
)
def test_a_capture_replays_its_text_whatever_the_page_was_encoded_in(
    page: Page, server: Server, content_type: str, body: bytes, first: str
) -> None:
    server.pages["/page.html"] = (content_type, body)
    page.goto(f"{server.url}/page.html")
    inject(page)
    opened = init(page)["sentences"]
    assert opened[0]["t"] == first
    html = capture(page)["html"]
    assert read_replayed(page.context.new_page(), "page.html", html) == opened
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest tests/page/test_capture.py -q`
Expected: FAIL at collection, `ImportError: cannot import name 'capture_script' from 'corpus'`

- [x] **Step 4: The capture** in `page/capture.ts` (new)

```typescript
// Captures the page as HTML that replays offline with the same text showing. The page's own
// style sheets and scripts won't load in a replay, so the copy records each element's computed
// visibility as an attribute, re-applied by one style rule, and leaves out scripts and
// event-handler attributes. It reads the live page and changes nothing in it. The build calls
// `capture()` and makes its answer, as JSON, the script's completion value.

const HIDDEN = "data-lector-hidden";
const SHOWN = "data-lector-shown";
const RULES =
  `[${HIDDEN}=display] { display: none !important; }` +
  ` [${HIDDEN}=visibility] { visibility: hidden !important; }` +
  ` [${SHOWN}] { visibility: visible !important; }`;

/** The page as HTML, and where that HTML, read back, first differs from the page (null when
 * it doesn't). A script can arrange elements in ways HTML can't express, such as a box
 * inside a paragraph, which reading the HTML undoes by ending the paragraph at the box. */
export function capture(): { html: string; differsAt: string | null } {
  const copy = document.documentElement.cloneNode(true) as Element;
  const live = document.documentElement.querySelectorAll("*");
  const copies = copy.querySelectorAll("*");
  if (live.length !== copies.length) throw new Error("the copy of the page differs from it");
  live.forEach((element, index) => {
    // What the cascade computed, not whether the element has boxes: a `display: contents`
    // wrapper has none, yet its children show. Nothing in the head renders.
    if (element.closest("head") !== null) return;
    const style = getComputedStyle(element);
    if (style.display === "none") copies[index].setAttribute(HIDDEN, "display");
    else if (style.visibility === "hidden") copies[index].setAttribute(HIDDEN, "visibility");
    else if (style.visibility === "visible") copies[index].setAttribute(SHOWN, "");
  });
  for (const script of copy.querySelectorAll("script")) script.remove();
  // Event handlers such as `onerror` would run the page's code in a replay.
  for (const element of copy.querySelectorAll("*")) {
    for (const name of element.getAttributeNames()) {
      if (name.startsWith("on")) element.removeAttribute(name);
    }
  }
  const head = copy.querySelector("head") ?? copy;
  const rules = document.createElement("style");
  rules.textContent = RULES;
  head.append(rules);
  // The capture is kept as UTF-8, whatever the page was sent as, and must say so itself:
  // a replay's response header doesn't reach WebKit's decoder.
  for (const meta of copy.querySelectorAll("meta[charset], meta[http-equiv='content-type' i]")) {
    meta.remove();
  }
  const charset = document.createElement("meta");
  charset.setAttribute("charset", "utf-8");
  head.prepend(charset);
  const doctype =
    document.doctype === null ? "" : new XMLSerializer().serializeToString(document.doctype);
  const html = doctype + copy.outerHTML;
  return { html, differsAt: firstDifference(copy, html) };
}

// Elements whose text is never read.
const SILENT = new Set(["script", "style", "noscript", "template"]);

/** Each element that holds text, in document order, with its depth and name. An element
 * holding none can be moved by reading the HTML back (a script's iframe in the head goes to
 * the body) without changing what's read. Nor can anything the live page didn't display. A
 * noscript's contents count as none too: the live page holds them as text, but HTML read
 * back without scripting, as a DOMParser reads it, holds them as elements. */
function outline(root: Element): { element: Element; key: string }[] {
  const entries: { element: Element; key: string }[] = [];
  // Adds the element and what it holds, and answers whether it holds any text.
  const visit = (element: Element, depth: number): boolean => {
    if (SILENT.has(element.localName) || element.getAttribute(HIDDEN) === "display") return false;
    const at = entries.length;
    entries.push({ element, key: `${depth} ${element.localName}` });
    let holdsText = false;
    for (const child of element.childNodes) {
      if (child.nodeType === Node.ELEMENT_NODE) {
        if (visit(child as Element, depth + 1)) holdsText = true;
      } else if (child.nodeType === Node.TEXT_NODE && (child.textContent ?? "").trim() !== "") {
        holdsText = true;
      }
    }
    // With no text, neither the element nor anything in it is listed.
    if (!holdsText) entries.length = at;
    return holdsText;
  };
  visit(root, 0);
  return entries;
}

/** The path to the first element of the copy holding text that the HTML, read back, doesn't
 * have in the same place, or null when every such element is where it was. */
function firstDifference(copy: Element, html: string): string | null {
  const before = outline(copy);
  const after = outline(new DOMParser().parseFromString(html, "text/html").documentElement);
  const at = before.findIndex((entry, index) => entry.key !== after[index]?.key);
  if (at === -1) return before.length === after.length ? null : "the end of the page";
  const names: string[] = [];
  for (let element: Element | null = before[at].element; element !== null; ) {
    names.unshift(element.localName);
    element = element.parentElement;
  }
  return names.join(" > ");
}
```

- [x] **Step 5: Build it** in `package.json`'s `build` script, after the page script's build

```json
    "build": "esbuild page/main.ts --bundle --format=iife --target=es2024 --footer:js=\"'ok';\" --outfile=src/lector/safari/page_script.js && esbuild page/capture.ts --bundle --format=iife --global-name=lectorCapture --target=es2024 --banner:js=\"(() => {\" --footer:js=\"return JSON.stringify(lectorCapture.capture()); })();\" --outfile=scripts/capture.js",
```

- [x] **Step 6: Keep the bundle out of git** at the end of `.gitignore`

```gitignore

# The compiled capture code for the corpus scripts, built alongside the page script
scripts/capture.js
```

- [x] **Step 7: Load it** in `scripts/corpus.py` (whole file: Task 1's, plus `Path`, `CAPTURE_SCRIPT` and `capture_script`)

```python
"""The extraction corpus: pages captured from Safari or WebKit and replayed offline in WebKit.

The capture scripts, the page tests and the extraction prototypes all use this module.
"""

from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import Page, Route

# The capture code, bundled from page/capture.ts by `npm run build`.
CAPTURE_SCRIPT = Path(__file__).with_name("capture.js")


def capture_script() -> str:
    """The capture code, whose completion value is a JSON object: `html`, the page it runs
    in as HTML, and `differsAt`, where that HTML read back first differs from the page."""
    return CAPTURE_SCRIPT.read_text(encoding="utf-8")


def replay(page: Page, url: str, html: str) -> None:
    """Opens a captured page at its own URL, aborting every other request it makes: its
    styles, scripts, images and frames."""
    page.route("**/*", _serving(url.split("#")[0], html))
    page.goto(url, wait_until="load")


def _serving(url: str, html: str) -> Callable[[Route], None]:
    # A factory rather than a lambda with a default argument: Playwright passes a handler
    # the request as well when it declares a second parameter.
    def handle(route: Route) -> None:
        request = route.request
        if request.url == url:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        else:
            route.abort()

    return handle
```

- [x] **Step 8: Run the gates**

Run: as Task 1
Expected: `243 passed, 3 warnings` · `All checks passed!` · `58 files already formatted` · `0 errors, 0 warnings, 0 notes` · tsc clean · Biome `Checked 11 files`. `scripts/capture.js` exists and is ignored by git.

- [x] **Step 9: Commit (owner)** — `Add the capture code: a page as HTML with its visibility recorded, UTF-8 declared, and a check that it reads back as the page was`

## Task 3: Captures on disk, and the capture loop

`scripts/corpus.py` gains what both capture scripts share: the `Capture` record and its directory (`page.html`, `sentences.json`, `meta.json`, the last written last), the wait for a page to settle, `capture_one` and `capture_all`, and `PlaywrightTab`, which gives each page a browser context of its own (decision 10). `test_corpus_replay.py` replays whatever is under `data/corpus/`; with nothing there yet it skips.

- [x] **Step 1: Write the tests** in `tests/test_corpus.py` (new)

```python
"""scripts/corpus.py: keeping captures on disk, waiting for a page to settle, and capturing a
list of pages."""

import json
from pathlib import Path

import corpus
import pytest
from corpus import (
    Capture,
    PlaywrightTab,
    TabGone,
    Target,
    capture_all,
    captures,
    load,
    save,
    settle,
)
from playwright.sync_api import Browser

FIXTURES = Path(__file__).parent / "page" / "fixtures"
CAPTURE = Capture(
    id="public-07",
    source="public",
    requested="https://example.com/story",
    url="https://example.com/story/",
    title="A Story",
    captured_at="2026-11-13T09:30:00+00:00",
    settled=True,
    differs_at=None,
    html="<!DOCTYPE html><html><body><p>Words.</p></body></html>",
    sentences=[{"t": "Words.", "p": 0}],
)


def test_a_saved_capture_loads_as_it_was(tmp_path: Path) -> None:
    directory = save(CAPTURE, tmp_path)
    assert directory == tmp_path / "public-07"
    assert sorted(path.name for path in directory.iterdir()) == [
        "meta.json",
        "page.html",
        "sentences.json",
    ]
    assert load(directory) == CAPTURE


def test_only_finished_captures_are_listed(tmp_path: Path) -> None:
    save(CAPTURE, tmp_path)
    # A run stopped part way through a save leaves a directory with no meta.json.
    (tmp_path / "public-08").mkdir()
    (tmp_path / "public-08" / "page.html").write_text("<p>Half.</p>")
    assert captures(tmp_path) == [tmp_path / "public-07"]
    assert captures(tmp_path / "absent") == []


class Clock:
    """Time that passes only when the code under test sleeps."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class Probed:
    """A tab that answers the settle probe from a list, one answer per probe, repeating the
    last, and any other script with "ok"."""

    def __init__(self, *answers: tuple[float, str, str, int]) -> None:
        self.answers = list(answers)

    def load(self, url: str) -> None:
        pass

    def javascript(self, script: str) -> str | None:
        if script != corpus.PROBE:
            return "ok"
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return json.dumps(answer)


def test_a_new_page_has_settled_once_its_text_stops_changing() -> None:
    clock = Clock()
    tab = Probed(
        (1.0, "complete", "https://old.example/", 900),
        (2.0, "loading", "https://new.example/", 0),
        (2.0, "complete", "https://new.example/", 400),
        (2.0, "complete", "https://new.example/", 650),
    )
    assert settle(tab, previous=1.0, clock=clock, sleep=clock.sleep)
    # The text stopped changing at the fourth probe, and stayed the same for QUIET_S.
    assert clock.now == pytest.approx(3 * corpus.POLL_S + corpus.QUIET_S)


def test_a_page_whose_text_keeps_changing_has_not_settled_by_the_limit() -> None:
    clock = Clock()
    lengths = range(1, 1000)
    tab = Probed(*[(2.0, "complete", "https://new.example/", n) for n in lengths])
    assert not settle(tab, previous=1.0, clock=clock, sleep=clock.sleep)
    assert clock.now == pytest.approx(corpus.LIMIT_S)


def test_the_old_page_and_a_blank_page_are_not_the_new_page() -> None:
    for answer in [
        (1.0, "complete", "https://old.example/", 900),
        (2.0, "complete", "about:blank", 0),
    ]:
        clock = Clock()
        assert not settle(Probed(answer), previous=1.0, clock=clock, sleep=clock.sleep)


def test_a_probe_that_fails_while_the_page_changes_is_asked_again() -> None:
    class Navigating(Probed):
        def __init__(self) -> None:
            super().__init__((2.0, "complete", "https://new.example/", 400))
            self.failures = 2

        def javascript(self, script: str) -> str | None:
            if script == corpus.PROBE and self.failures > 0:
                self.failures -= 1
                raise RuntimeError("Execution context was destroyed")
            return super().javascript(script)

    clock = Clock()
    assert settle(Navigating(), previous=1.0, clock=clock, sleep=clock.sleep)


@pytest.fixture
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    """A page counts as settled after a short quiet spell, so the tests run quickly."""
    monkeypatch.setattr(corpus, "QUIET_S", 0.3)


def test_capturing_saves_each_page_with_what_it_read_live(
    browser: Browser, tmp_path: Path, quick: None
) -> None:
    targets = [
        Target("fixture-article", (FIXTURES / "article.html").as_uri()),
        Target("fixture-styled", (FIXTURES / "styled.html").as_uri()),
    ]
    tab = PlaywrightTab(browser)
    outcome = capture_all(targets, tab, "public", tmp_path)
    assert outcome.captured == ["fixture-article", "fixture-styled"]
    article = load(tmp_path / "fixture-article")
    assert article.title == "The Quiet Orchard"
    assert article.url == article.requested == targets[0].url
    assert article.settled
    assert article.differs_at is None
    assert article.sentences[0] == {"t": "The Quiet Orchard", "p": 0}
    assert "data-lector-shown" in article.html
    # The page script was taken off the page before the capture.
    assert tab.page is not None
    assert tab.page.evaluate("typeof window.__lector") == "undefined"


def test_a_page_captured_before_is_kept(browser: Browser, tmp_path: Path, quick: None) -> None:
    save(CAPTURE, tmp_path)
    targets = [Target("public-07", (FIXTURES / "article.html").as_uri())]
    outcome = capture_all(targets, PlaywrightTab(browser), "public", tmp_path)
    assert outcome.kept == ["public-07"]
    assert load(tmp_path / "public-07") == CAPTURE


def test_a_page_that_fails_is_reported_and_the_rest_are_captured(
    browser: Browser, tmp_path: Path, quick: None, capsys: pytest.CaptureFixture[str]
) -> None:
    targets = [
        Target("fixture-missing", (FIXTURES / "missing.html").as_uri()),
        Target("fixture-article", (FIXTURES / "article.html").as_uri()),
    ]
    outcome = capture_all(targets, PlaywrightTab(browser), "public", tmp_path)
    assert [name for name, _ in outcome.failed] == ["fixture-missing"]
    assert outcome.captured == ["fixture-article"]
    assert captures(tmp_path) == [tmp_path / "fixture-article"]
    assert "fixture-missing: failed" in capsys.readouterr().out
    assert outcome.summary() == (
        "1 captured, 0 kept from an earlier run, 1 failed; run it again to retry the failures"
    )


def test_a_tab_that_has_gone_stops_the_run(tmp_path: Path) -> None:
    class Gone(Probed):
        def javascript(self, script: str) -> str | None:
            raise TabGone

    with pytest.raises(TabGone):
        capture_all([Target("a", "https://a.example/")], Gone(), "public", tmp_path)
```

and `tests/page/test_corpus_replay.py` (new)

```python
"""Every capture under data/corpus/ replays offline with the sentences read on the live page,
except one whose HTML the capture found reads back differently from the page. Skipped when
there are no captures: data/ is gitignored, so a fresh checkout has none."""

from pathlib import Path

import pytest
from corpus import captures, load, replay
from playwright.sync_api import Page
from test_page_script import init, inject

CAPTURED = captures()


@pytest.mark.skipif(not CAPTURED, reason="no captures in data/corpus")
@pytest.mark.parametrize("directory", CAPTURED, ids=[path.name for path in CAPTURED])
def test_a_capture_replays_with_the_sentences_read_live(page: Page, directory: Path) -> None:
    capture = load(directory)
    replay(page, capture.url, capture.html)
    inject(page)
    replayed = init(page)["sentences"]
    if capture.differs_at is not None and replayed != capture.sentences:
        pytest.skip(f"its HTML reads back differently from {capture.differs_at}")
    assert replayed == capture.sentences
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/test_corpus.py tests/page/test_corpus_replay.py -q`
Expected: FAIL at collection, `ImportError: cannot import name 'captures' from 'corpus'` (2 errors)

- [x] **Step 3: Implement** in `scripts/corpus.py` (whole file)

```python
"""The extraction corpus: pages captured from Safari or WebKit and replayed offline in WebKit.

Each capture is a directory `data/corpus/<id>/` holding `page.html` (the page as the capture
code copied it), `sentences.json` (what the page script's `init` read on the live page) and
`meta.json` (where the page came from, and when). `data/` is gitignored: captures hold other
people's text, and the owner's hold their own browsing.

The capture scripts, the page tests and the extraction prototypes all use this module.
"""

import json
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from playwright.sync_api import Browser, BrowserContext, Page, Route

from lector.safari import page_script

CORPUS = Path(__file__).parents[1] / "data" / "corpus"
# The capture code, bundled from page/capture.ts by `npm run build`.
CAPTURE_SCRIPT = Path(__file__).with_name("capture.js")

# How often a loading page is looked at, how long its text must stay the same for it to
# count as settled, and how long to wait for that before capturing it anyway.
POLL_S = 0.25
QUIET_S = 2.0
LIMIT_S = 20.0
# The document's time origin (new for each page loaded), whether it has finished loading,
# where it is, and how much text it shows.
PROBE = (
    "JSON.stringify([performance.timeOrigin, document.readyState, location.href,"
    " document.body === null ? 0 : document.body.innerText.length])"
)


@dataclass(frozen=True)
class Target:
    """A page to capture, and the name its capture is kept under."""

    id: str
    url: str


@dataclass(frozen=True)
class Capture:
    """One captured page, as kept in `data/corpus/<id>/`."""

    id: str
    # "brickle" for the owner's bookmarks, "public" for the public set.
    source: str
    # The URL asked for, and where the page ended up after any redirect, which is where a
    # replay serves it.
    requested: str
    url: str
    title: str
    # ISO 8601, in UTC.
    captured_at: str
    # False when the page's text was still changing when the wait for it ran out.
    settled: bool
    # Where the captured HTML, read back, first differs from the live page, or None. A
    # script can arrange elements in ways HTML can't express, such as a box inside a
    # paragraph, and a replay of such a page isn't the page that was read.
    differs_at: str | None
    html: str
    # The sentences the page script's `init` answered on the live page.
    sentences: list[Any]


class TabGone(Exception):
    """The tab the capture runs in has been closed."""


class Tab(Protocol):
    """A browser tab the capture drives."""

    def load(self, url: str) -> None:
        """Starts loading the URL; the capture waits for it to settle."""
        ...

    def javascript(self, script: str) -> str | None:
        """Runs the script in the page and answers its completion value as text, or None
        when it has none. Raises TabGone when the tab has been closed."""
        ...


@dataclass
class Outcome:
    """What a run did with each target."""

    captured: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)

    def summary(self) -> str:
        counts = (
            f"{len(self.captured)} captured, {len(self.kept)} kept from an earlier run,"
            f" {len(self.failed)} failed"
        )
        return f"{counts}; run it again to retry the failures" if self.failed else counts


def capture_script() -> str:
    """The capture code, whose completion value is a JSON object: `html`, the page it runs
    in as HTML, and `differsAt`, where that HTML read back first differs from the page."""
    return CAPTURE_SCRIPT.read_text(encoding="utf-8")


def save(capture: Capture, root: Path = CORPUS) -> Path:
    """Writes the capture under root and answers its directory. meta.json is written last,
    so a capture cut short isn't listed."""
    directory = root / capture.id
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "page.html").write_text(capture.html, encoding="utf-8")
    sentences = json.dumps(capture.sentences, indent=1, ensure_ascii=False)
    (directory / "sentences.json").write_text(sentences + "\n", encoding="utf-8")
    meta = {
        key: value for key, value in asdict(capture).items() if key not in ("html", "sentences")
    }
    meta_text = json.dumps(meta, indent=1, ensure_ascii=False)
    (directory / "meta.json").write_text(meta_text + "\n", encoding="utf-8")
    return directory


def load(directory: Path) -> Capture:
    meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
    return Capture(
        **meta,
        html=(directory / "page.html").read_text(encoding="utf-8"),
        sentences=json.loads((directory / "sentences.json").read_text(encoding="utf-8")),
    )


def captures(root: Path = CORPUS) -> list[Path]:
    """The directory of every finished capture under root, in name order."""
    return sorted(meta.parent for meta in root.glob("*/meta.json"))


def replay(page: Page, url: str, html: str) -> None:
    """Opens a captured page at its own URL, aborting every other request it makes: its
    styles, scripts, images and frames."""
    page.route("**/*", _serving(url.split("#")[0], html))
    page.goto(url, wait_until="load")


def _serving(url: str, html: str) -> Callable[[Route], None]:
    # A factory rather than a lambda with a default argument: Playwright passes a handler
    # the request as well when it declares a second parameter.
    def handle(route: Route) -> None:
        request = route.request
        if request.url == url:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        else:
            route.abort()

    return handle


class PlaywrightTab:
    """Playwright's WebKit, loading each page in a context of its own and closing the last.
    In one context, the loads of page after page fail in long runs."""

    def __init__(self, browser: Browser) -> None:
        self.browser = browser
        self.context: BrowserContext | None = None
        self.page: Page | None = None

    def load(self, url: str) -> None:
        if self.context is not None:
            self.context.close()
        self.context = self.browser.new_context()
        self.page = self.context.new_page()
        self.page.goto(url, wait_until="commit", timeout=LIMIT_S * 1000)

    def javascript(self, script: str) -> str | None:
        if self.page is None:
            return None
        return self.page.evaluate(
            """script => {
                const value = (0, eval)(script);
                return value === undefined || value === null ? null : String(value);
            }""",
            script,
        )


def settle(
    tab: Tab,
    previous: float | None,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Waits for a page other than the one whose time origin is `previous` to load in the
    tab, and for its text to stop changing. Answers False if that hasn't happened within
    LIMIT_S."""
    started = clock()
    steady: tuple[float, int] | None = None
    steady_since = started
    while clock() - started < LIMIT_S:
        try:
            answer = tab.javascript(PROBE)
        except TabGone:
            raise
        except Exception:
            # The page can be replaced while it's asked, so ask again.
            answer = None
        if answer is not None:
            origin, state, href, length = json.loads(answer)
            if origin != previous and state == "complete" and href != "about:blank":
                if steady != (origin, length):
                    steady, steady_since = (origin, length), clock()
                elif clock() - steady_since >= QUIET_S:
                    return True
        sleep(POLL_S)
    return False


def capture_all(targets: Iterable[Target], tab: Tab, source: str, root: Path = CORPUS) -> Outcome:
    """Loads each target in the tab and keeps its capture under root, printing a line for
    each. A target captured in an earlier run is kept as it is. One that fails is reported
    and skipped; a closed tab stops the run."""
    outcome = Outcome()
    for target in targets:
        if (root / target.id / "meta.json").exists():
            outcome.kept.append(target.id)
            print(f"{target.id}: kept from an earlier run", flush=True)
            continue
        try:
            capture = capture_one(target, tab, source)
        except TabGone:
            raise
        except Exception as error:
            outcome.failed.append((target.id, str(error)))
            print(f"{target.id}: failed: {error}", flush=True)
            continue
        save(capture, root)
        outcome.captured.append(target.id)
        notes = [] if capture.settled else ["still changing when captured"]
        if capture.differs_at is not None:
            notes.append(f"its HTML reads back differently from {capture.differs_at}")
        noted = "".join(f" ({note})" for note in notes)
        print(f"{target.id}: {len(capture.sentences)} sentences{noted}", flush=True)
    return outcome


def capture_one(target: Target, tab: Tab, source: str) -> Capture:
    """Loads the target in the tab, waits for it to settle, and captures it, with the
    sentences the page script reads on it."""
    previous = _origin(tab)
    tab.load(target.url)
    settled = settle(tab, previous)
    if _ask(tab, page_script()) != "ok":
        raise RuntimeError("the page script didn't load")
    sentences = json.loads(
        _ask(tab, "JSON.stringify(window.__lector.init({token: 'corpus'}).sentences)")
    )
    _ask(tab, "window.__lector.destroy(), 'ok'")
    captured = json.loads(_ask(tab, capture_script()))
    url, title = json.loads(_ask(tab, "JSON.stringify([location.href, document.title])"))
    return Capture(
        id=target.id,
        source=source,
        requested=target.url,
        url=url,
        title=title,
        captured_at=datetime.now(UTC).isoformat(timespec="seconds"),
        settled=settled,
        differs_at=captured["differsAt"],
        html=captured["html"],
        sentences=sentences,
    )


def _origin(tab: Tab) -> float | None:
    """The time origin of the page in the tab now, if it can be read."""
    try:
        answer = tab.javascript(PROBE)
    except TabGone:
        raise
    except Exception:
        return None
    return None if answer is None else json.loads(answer)[0]


def _ask(tab: Tab, script: str) -> str:
    answer = tab.javascript(script)
    if answer is None:
        raise RuntimeError("the page gave no answer")
    return answer
```

- [x] **Step 4: Run the gates**

Run: as Task 1
Expected: `253 passed, 1 skipped, 3 warnings` · `All checks passed!` · `60 files already formatted` · `0 errors, 0 warnings, 0 notes` · tsc clean · Biome `Checked 11 files`; the skip is `no captures in data/corpus`.

- [x] **Step 5: Commit (owner)** — `Keep captures under data/corpus, wait for a page to settle, and capture a list of pages`

## Task 4: The public set

The 80 public articles the spike sampled on 2026-11-12, captured in Playwright's WebKit as `data/corpus/public-NN/`. The agent runs it, since it uses only public pages and its own headless browser.

- [x] **Step 1: Write the test** in `tests/test_capture_public.py` (new)

```python
"""scripts/capture_public.py: which pages make up the public set."""

import capture_public


def test_the_public_set_is_eighty_pages_each_under_its_own_name() -> None:
    targets = capture_public.targets()
    assert len(targets) == 80
    assert [targets[0].id, targets[-1].id] == ["public-00", "public-79"]
    assert len({target.url for target in targets}) == 80
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/test_capture_public.py -q`
Expected: FAIL at collection, `ModuleNotFoundError: No module named 'capture_public'`

- [x] **Step 3: The URL list** (command, approval): `cp prototypes/extraction-spike/sample.json scripts/public_corpus.json`. It is 80 entries of `{"source", "url"}`; 30 sites with two each, and 20 from Hacker News.

- [x] **Step 4: Implement** in `scripts/capture_public.py` (new)

```python
"""Capture the public part of the extraction corpus in Playwright's WebKit.

    uv run scripts/capture_public.py

Loads each page listed in public_corpus.json (two articles from each of 30 sites' feeds and
20 from Hacker News's front page, drawn on 2026-11-12), waits for it to settle, and keeps
its capture as data/corpus/public-NN/. A page captured in an earlier run is kept, so a rerun
only fills the gaps; delete a capture's directory to take it again. Pages change and
disappear, so a capture is the page as it was that day.
"""

import json
import sys
from pathlib import Path

from corpus import PlaywrightTab, Target, capture_all
from playwright.sync_api import sync_playwright

PAGES = Path(__file__).with_name("public_corpus.json")


def targets() -> list[Target]:
    pages = json.loads(PAGES.read_text(encoding="utf-8"))
    return [Target(f"public-{number:02d}", page["url"]) for number, page in enumerate(pages)]


def main() -> int:
    with sync_playwright() as playwright:
        browser = playwright.webkit.launch()
        try:
            outcome = capture_all(targets(), PlaywrightTab(browser), "public")
        finally:
            browser.close()
    print(outcome.summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [x] **Step 5: Run the gates** (no captures yet)

Run: as Task 1
Expected: `254 passed, 1 skipped, 3 warnings` · `All checks passed!` · `62 files already formatted` · `0 errors, 0 warnings, 0 notes` · tsc clean · Biome `Checked 11 files`

- [x] **Step 6: Capture the public set** (command, approval; about 7 minutes)

Run: `uv run scripts/capture_public.py`
Expected: a line per page, then `80 captured, 0 kept from an earlier run, 0 failed` (6 min 43 s in scratch). Five lines say a page's HTML reads back differently (public-20, 21, 50, 51 and 76) and two say a page was still changing when captured. Pages change and disappear, so the real run can differ: a page that fails is retried by running it again, and a page now gone is named in the Result note.

- [x] **Step 7: Run the gates** with the captures in place

Run: as Task 1
Expected: `333 passed, 1 skipped, 3 warnings` · `All checks passed!` · `62 files already formatted` · `0 errors, 0 warnings, 0 notes` · tsc clean · Biome `Checked 11 files`; the skip is public-76, `its HTML reads back differently from html > body > div > div > main > article > div > p > a`.

- [x] **Step 8: Commit (owner)** — `Add the public corpus: 80 articles captured in WebKit from a committed URL list`

## Task 5: The owner's corpus script

`scripts/capture_corpus.py` draws the sample from the brickle library (decision 2) and captures it through one Safari window that it never closes (decision 1). Its tests use a small library of their own, at a path with a space in it as brickle's has, and a stand-in for Safari that runs each `do JavaScript` in WebKit after real AppleScript has read it back out of its string literal, as the bridge's tests do.

- [x] **Step 1: Write the tests** in `tests/test_capture_corpus.py` (new)

```python
"""scripts/capture_corpus.py: the sample drawn from a brickle library, and the Safari window
the capture runs in, against a small library of the test's own and a stand-in for Safari."""

import re
import sqlite3
from collections import Counter
from pathlib import Path

import corpus
import pytest
from capture_corpus import Bookmark, CaptureWindow, bookmarks, main, sample, site
from corpus import TabGone, Target, capture_all, load
from playwright.sync_api import Page

from lector.safari.bridge import NO_SUCH_OBJECT, SafariError, run_applescript

FIXTURES = Path(__file__).parent / "page" / "fixtures"

# The parts of brickle's schema the sample reads.
SCHEMA = """
CREATE TABLE item (id INTEGER PRIMARY KEY, url TEXT NOT NULL, title TEXT, type TEXT,
    banished_at DATETIME);
CREATE TABLE item_saved_date (id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL,
    saved_date DATE NOT NULL);
"""


def library(directory: Path, items: list[tuple], saved: list[tuple]) -> Path:
    """A brickle library holding the items (id, url, title, banished_at) and the dates they
    were saved (item_id, saved_date)."""
    # brickle's library sits in "Application Support", so the path has a space in it.
    path = directory / "Application Support" / "brickle.db"
    path.parent.mkdir()
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    connection.executemany(
        "INSERT INTO item (id, url, title, banished_at) VALUES (?, ?, ?, ?)", items
    )
    connection.executemany("INSERT INTO item_saved_date (item_id, saved_date) VALUES (?, ?)", saved)
    connection.commit()
    connection.close()
    return path


def test_bookmarks_are_the_readable_ones_with_their_earliest_saved_date(tmp_path: Path) -> None:
    path = library(
        tmp_path,
        items=[
            (1, "https://one.example/essay", "One", None),
            (2, "https://two.example/gone", "Two", "2025-01-01 00:00:00"),
            (4, "https://four.example/paper.PDF", "Four", None),
            (5, "https://five.example/story", None, None),
            (6, "https://six.example/undated", "Six", None),
            (7, "ftp://seven.example/file", "Seven", None),
        ],
        saved=[
            (1, "2019-05-01"),
            (1, "2018-03-02"),
            (2, "2020-01-01"),
            (4, "2020-01-01"),
            (5, "2021-02-03"),
            (7, "2020-01-01"),
        ],
    )
    assert bookmarks(path) == [
        Bookmark(1, "https://one.example/essay", "One", "2018-03-02"),
        Bookmark(5, "https://five.example/story", None, "2021-02-03"),
    ]


def marks(years: dict[int, int]) -> list[Bookmark]:
    """Bookmarks saved in each year, as many as given, each on a site of its own."""
    made = []
    for year, number in years.items():
        for n in range(number):
            item = len(made) + 1
            made.append(Bookmark(item, f"https://site{item}.example/{n}", None, f"{year}-06-01"))
    return made


def test_the_sample_takes_each_year_in_turn() -> None:
    chosen = sample(marks({2019: 10, 2020: 2, 2021: 10}), count=9)
    assert Counter(bookmark.year for bookmark in chosen) == {2019: 4, 2020: 2, 2021: 3}


def test_the_sample_takes_at_most_two_from_a_site() -> None:
    same = [
        Bookmark(100 + n, f"https://{'www.' if n % 2 else ''}same.example/{n}", None, "2020-01-01")
        for n in range(10)
    ]
    chosen = sample(same + marks({2020: 5}), count=50)
    assert len(chosen) == 7
    assert Counter(site(bookmark.url) for bookmark in chosen)["same.example"] == 2


def test_the_same_seed_gives_the_same_sample_and_a_smaller_one_is_its_start() -> None:
    every = marks({2018: 30, 2019: 30, 2020: 30})
    assert sample(every, count=20) == sample(list(reversed(every)), count=20)
    assert sample(every, count=5) == sample(every, count=20)[:5]
    assert sample(every, count=20, seed=1) != sample(every, count=20)


def test_a_dry_run_lists_the_sample(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = library(
        tmp_path,
        items=[(7, "https://www.seven.example/essay", "Seven Essays", None)],
        saved=[(7, "2022-04-05")],
    )
    assert main(["--dry-run", "--library", str(path)]) == 0
    assert capsys.readouterr().out == (
        "2022  brickle-7  seven.example  Seven Essays\n1 in the sample; Safari wasn't touched.\n"
    )


SET_URL = re.compile(
    r'tell application "Safari" to set URL of tab 1 of window id 7 to (".*")', re.S
)
DO_JAVASCRIPT = re.compile(
    r'tell application "Safari" to do JavaScript (".*") in tab 1 of window id 7', re.S
)


class WebKitSafari:
    """Stands in for Safari behind AppleScript, with one window, id 7, whose tab is a WebKit
    page. Real AppleScript reads each string back out of its literal."""

    def __init__(self, page: Page) -> None:
        self.page = page

    def __call__(self, source: str) -> str | None:
        if match := SET_URL.fullmatch(source):
            self.page.goto(str(run_applescript(f"return {match[1]}")), wait_until="commit")
            return None
        match = DO_JAVASCRIPT.fullmatch(source)
        assert match is not None, source
        script = run_applescript(f"return {match[1]}")
        answer = self.page.evaluate("script => (0, eval)(script)", script)
        return None if answer is None else str(answer)


def test_the_capture_window_captures_a_page(
    page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(corpus, "QUIET_S", 0.3)
    page.goto("about:blank")
    window = CaptureWindow(7, WebKitSafari(page))
    url = (FIXTURES / "article.html").as_uri()
    outcome = capture_all([Target("brickle-1", url)], window, "brickle", tmp_path)
    assert outcome.captured == ["brickle-1"]
    assert load(tmp_path / "brickle-1").title == "The Quiet Orchard"


def test_opening_answers_the_new_windows_id() -> None:
    sources: list[str] = []

    def safari(source: str) -> str | None:
        sources.append(source)
        return "4242"

    assert CaptureWindow.open(safari).id == 4242
    assert 'make new document with properties {URL:"about:blank"}' in sources[0]


def test_a_closed_window_has_gone_and_other_errors_are_raised() -> None:
    def refusing(number: int):
        def safari(source: str) -> str | None:
            raise SafariError("refused", number)

        return safari

    with pytest.raises(TabGone):
        CaptureWindow(7, refusing(NO_SUCH_OBJECT)).javascript("1")
    with pytest.raises(SafariError):
        CaptureWindow(7, refusing(-1743)).load("https://example.com/")
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/test_capture_corpus.py -q`
Expected: FAIL at collection, `ModuleNotFoundError: No module named 'capture_corpus'`

- [x] **Step 3: Implement** in `scripts/capture_corpus.py` (new)

```python
"""Capture a sample of the owner's brickle bookmarks from their own Safari, for the extraction
corpus. Only the owner runs this: it reads the brickle library and drives their Safari.

    uv run scripts/capture_corpus.py --dry-run    # list the sample; Safari isn't touched
    uv run scripts/capture_corpus.py              # capture it

The sample is 50 bookmarks, taken in turn from each year they were saved, at most two from
any one site, drawn with a fixed seed so every run picks the same ones. Banished bookmarks
and links to PDFs are left out. The library is opened read-only.

It opens one Safari window and loads each bookmark in it in turn, waits for the page to
settle, and keeps its capture as data/corpus/brickle-<item id>/. It never closes a window:
close the capture window yourself when it's done. Leave that window alone while it runs;
other windows and other apps are fine. If a dialog appears in it, dismiss it. A bookmark
captured in an earlier run is kept, so a rerun after a stop fills only the gaps.

Needs Safari running, with Develop ▸ Allow JavaScript from Apple Events on.
"""

import argparse
import random
import sqlite3
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Self
from urllib.parse import urlsplit

from corpus import TabGone, Target, capture_all, captures

from lector.safari.bridge import NO_SUCH_OBJECT, Run, SafariError, literal, run_applescript

BRICKLE = Path.home() / "Library" / "Application Support" / "brickle" / "brickle.db"
COUNT = 50
PER_SITE = 2
SEED = 20261113

# Each bookmark with the earliest date it was saved, leaving out banished ones. The library
# records no type for any of them, so there is nothing else to filter on.
QUERY = """
SELECT item.id, item.url, item.title, MIN(item_saved_date.saved_date)
FROM item
JOIN item_saved_date ON item_saved_date.item_id = item.id
WHERE item.banished_at IS NULL
    AND (item.url LIKE 'http://%' OR item.url LIKE 'https://%')
GROUP BY item.id
ORDER BY item.id
"""

# Opens an empty window and answers its id, found as the one id that wasn't there before:
# Safari keeps a closed window in its scripting model for a while.
OPEN = """tell application "Safari"
set earlier to id of every window
make new document with properties {URL:"about:blank"}
repeat with opened in windows
if earlier does not contain {id of opened} then return id of opened as text
end repeat
end tell"""


@dataclass(frozen=True)
class Bookmark:
    item: int
    url: str
    title: str | None
    # The earliest date it was saved, as YYYY-MM-DD.
    saved: str

    @property
    def year(self) -> int:
        return int(self.saved[:4])


def bookmarks(library: Path) -> list[Bookmark]:
    """Every bookmark in the brickle library the sample can draw on, in item order."""
    connection = sqlite3.connect(f"{library.as_uri()}?mode=ro", uri=True)
    try:
        rows = connection.execute(QUERY).fetchall()
    finally:
        connection.close()
    return [Bookmark(*row) for row in rows if not urlsplit(row[1]).path.lower().endswith(".pdf")]


def site(url: str) -> str:
    return (urlsplit(url).hostname or "").removeprefix("www.")


def sample(
    candidates: list[Bookmark], count: int = COUNT, per_site: int = PER_SITE, seed: int = SEED
) -> list[Bookmark]:
    """Up to `count` bookmarks, taken from each year saved in turn, with at most `per_site`
    from any one site. The same seed always gives the same sample, and a smaller count gives
    the start of a larger one's."""
    shuffled = sorted(candidates, key=lambda bookmark: bookmark.item)
    random.Random(seed).shuffle(shuffled)
    by_year: dict[int, list[Bookmark]] = {}
    for bookmark in shuffled:
        by_year.setdefault(bookmark.year, []).append(bookmark)
    queues = [by_year[year] for year in sorted(by_year)]
    taken: list[Bookmark] = []
    from_site: Counter[str] = Counter()
    while len(taken) < count and any(queues):
        for queue in queues:
            while queue and len(taken) < count:
                bookmark = queue.pop(0)
                if from_site[site(bookmark.url)] < per_site:
                    from_site[site(bookmark.url)] += 1
                    taken.append(bookmark)
                    break
    return taken


class CaptureWindow:
    """The one Safari window the capture runs in, addressed by its id. Nothing here closes
    it: scripts that closed a Safari window of their own have closed the owner's other
    windows too, for reasons not yet known."""

    def __init__(self, window_id: int, run: Run = run_applescript) -> None:
        self.id = window_id
        self._run = run

    @classmethod
    def open(cls, run: Run = run_applescript) -> Self:
        answer = run(OPEN)
        if answer is None:
            raise SafariError("Safari didn't open a new window")
        return cls(int(answer), run)

    def load(self, url: str) -> None:
        self._tell(f"set URL of tab 1 of window id {self.id} to {literal(url)}")

    def javascript(self, script: str) -> str | None:
        return self._tell(f"do JavaScript {literal(script)} in tab 1 of window id {self.id}")

    def _tell(self, command: str) -> str | None:
        try:
            return self._run(f'tell application "Safari" to {command}')
        except SafariError as error:
            if error.number == NO_SUCH_OBJECT:
                raise TabGone from error
            raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture a sample of brickle bookmarks.")
    parser.add_argument("--dry-run", action="store_true", help="list the sample only")
    parser.add_argument("--count", type=int, default=COUNT)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--library", type=Path, default=BRICKLE)
    args = parser.parse_args(argv)
    chosen = sample(bookmarks(args.library), args.count, seed=args.seed)
    if args.dry_run:
        for bookmark in chosen:
            title = bookmark.title or bookmark.url
            print(f"{bookmark.year}  brickle-{bookmark.item}  {site(bookmark.url)}  {title}")
        print(f"{len(chosen)} in the sample; Safari wasn't touched.")
        return 0
    targets = [Target(f"brickle-{bookmark.item}", bookmark.url) for bookmark in chosen]
    if {target.id for target in targets} <= {directory.name for directory in captures()}:
        print("Every bookmark in the sample has been captured.")
        return 0
    if run_applescript('return (application "Safari" is running) as text') != "true":
        print("Safari isn't running: open it, then run this again.", file=sys.stderr)
        return 1
    window = CaptureWindow.open()
    try:
        outcome = capture_all(targets, window, "brickle")
    except TabGone:
        print("The capture window was closed, so the run stopped. Run it again to carry on.")
        return 1
    print(outcome.summary())
    print("Close the capture window when you're ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [x] **Step 4: Run the gates**

Run: as Task 1
Expected: `341 passed, 1 skipped, 3 warnings` · `All checks passed!` · `64 files already formatted` · `0 errors, 0 warnings, 0 notes` · tsc clean · Biome `Checked 11 files` (with the public captures in place; 262 passed, 1 skipped without them).

- [x] **Step 5: Commit (owner)** — `Add the script that captures a sample of brickle bookmarks from the owner's Safari`

## Task 6: The owner captures their corpus (owner-run)

The agent lists every step in the chat when this task starts. The steps, for review now:

1. **Save your Safari windows first** (your "bookmark all tabs" ritual), in case `make new document` turns out to share the fault. Leave Safari running.
2. **Look at the sample:** `uv run scripts/capture_corpus.py --dry-run`. Expected: 50 lines of `year  brickle-<id>  site  title`, then `50 in the sample; Safari wasn't touched.` Nothing opens.
3. **Rehearse on two:** `uv run scripts/capture_corpus.py --count 2`. Expected: one new Safari window; two lines such as `brickle-123: 85 sentences`; then `2 captured, 0 kept from an earlier run, 0 failed` and `Close the capture window when you're ready.` Check that your other windows are all still there, then close the capture window.
4. **Check the two replay:** `uv run pytest tests/page/test_corpus_replay.py -q`. Expected: the public set's figures from Task 4 plus 2, the two passing (or skipped with a reason naming where their HTML reads back differently).
5. **Capture the rest:** `uv run scripts/capture_corpus.py`. Expected: the two from step 3 `kept from an earlier run`, a line per new bookmark, and a summary. Any failure: run it again, which retries only the failures.
6. **Count:** `ls -d data/corpus/brickle-* | wc -l`. Expected: 50, less any bookmark that fails on every run.
7. **Report** in the chat: the summary lines, the ids that failed with their one-line reasons, and any line saying a page's HTML reads back differently. The agent then runs the gates, which now replay your captures too.

- [x] Steps 1–7 (owner)
- [x] Gates with the owner's captures in place (agent). Expected: every capture replays as it read live, or is skipped naming where its HTML reads back differently.

**What the run found (2026-11-14).** The first `--dry-run` failed with `no such table: item_value`: the sampler read a schema assumed, not checked, against the owner's library (corrected in `2f6f293`; see *What was verified*). With the 50 captured, the gates found two that didn't replay as read live. brickle-2376 was Safari's own error page (`safari-resource:/ErrorPage.html`) saved as the article: `capture_one` now fails such a page. brickle-8188 lost 8 of 21 sentences in a reviews widget that the page's own `<style>` hides and something on the live page shows: each shown element now records its computed `display`, pinned by `overridden.html` and checked by recapturing the 80 public pages in scratch (80 captured, 79 replaying, public-76 skipped as before, 9% more HTML). Both fixes are `8fab2dd`. The owner recaptured: brickle-8188 replays as read live; brickle-2376 failed again with the new message, so the sample is 49 of 50 and the failure is named in the Result note. The owner never saw the capture window open on any of the three runs, and may have windows to close.

## Task 7: Docs (agent)

- [x] **Step 1: README's *Development* section:** the corpus: `uv run scripts/capture_public.py` for the public set; `scripts/capture_corpus.py` for the owner's, with `--dry-run`; captures under the gitignored `data/corpus/`, and the replay test skipping without them; `npm run build` also builds `scripts/capture.js`.
- [x] **Step 2: AGENTS.md's stack notes:** Playwright's WebKit ignores the charset of a fulfilled response, so a replayed page must declare its own; a script can build a DOM that HTML can't hold (a box inside a paragraph), so a capture checks itself and only pages that pass are compared; one Playwright context reused for many page loads fails in streaks with `Page.goto: unknown error`, so give each page a context of its own; tests import `scripts/` through pytest's `pythonpath` and basedpyright's `extraPaths`; don't `uv run` (which rebuilds `scripts/capture.js`) while a capture runs from the same tree.
- [ ] **Step 3: The spec:** §4.1's corpus bullets (one window, never closed; `sentences.json` and `meta.json`'s fields, `differs_at` among them); §3's S1 with what the 80-page run found (the encoding, the HTML round trip); §9's questions for this slice settled (the sample, the settle wait, the window, the public set, the replay helper's home).
- [ ] **Step 4: The slice index:** slice 4's entry gains "decide whether `sentences.json` is recaptured or the corpus is checked against `verdict.json` alone, now that the extractor it records changes".
- [ ] **Step 5: Run the gates** (Markdown counts in `ruff format --check`). Expected: as Task 6.
- [ ] **Step 6: Commit (agent)** — `Describe the corpus scripts, the capture's limits and the settled questions in the README, stack notes and spec`

## Task 8: Close out the slice

- [ ] Review the slice's diffs end to end (agent)
- [ ] Write the slice index's Result note and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase2-slice2-corpus`

## Done when

The owner has run the capture and `data/corpus/` holds their sample (49 of 50 bookmarks; brickle-2376 is Safari's error page on every run); the public set is captured (80 pages, 79 replaying as they read live and the footnote essay skipped, in scratch); every capture replays offline with the sentences read live, or is skipped naming where its HTML reads back differently; `uv run pytest` gives 265 passed, 1 skipped before the captures exist, and every other gate is green.

## Self-review

- **Spec coverage:** spec §4.1's corpus (the owner's capture script, the public script, `data/corpus/<id>/` with `page.html` and `meta.json`, offline replay that skips when `data/corpus/` is absent) is Tasks 1–6; the index's tests are Task 2 ("capture then replay gives the same sentences as live"; "the capture leaves the live page unchanged"), Task 1 ("the replay helper aborts every request") and Task 5 ("the brickle sampler against a small fake database"); invariant 6 (only the owner's script reads brickle or captures from their Safari) is the global constraints and Task 6.
- **Deviations from the spec's letter:** one window, never closed (decision 1); `sentences.json` and `differs_at` added to the capture (decisions 3 and 5). Task 7 amends the spec.
- **Names:** `Target`, `Capture`, `Tab`, `TabGone`, `Outcome`, `PlaywrightTab`, `settle`, `capture_one`, `capture_all`, `save`, `load`, `captures`, `replay`, `capture_script` (corpus); `Bookmark`, `bookmarks`, `sample`, `site`, `CaptureWindow`, `main` (capture_corpus); `targets`, `main` (capture_public). `differsAt` is the capture code's JSON key and `differs_at` the Python field.
- **Not tested, and why:** `save` writing `meta.json` last (it's ordering within one function, read from the code); `CaptureWindow.open`'s AppleScript and `set URL` against real Safari (they compile with `osacompile` against Safari's dictionary, and Task 6's rehearsal is their first real run); the library opened read-only (checked in scratch: a write through the same URI is refused).
- **Deferred, with homes:** the window-closing fault itself, to the tabs slice; whether pages marked by the self-check are many enough to capture as an element tree instead, to the design session (slice 3); what happens to `sentences.json` when the extractor changes, to slice 4.
