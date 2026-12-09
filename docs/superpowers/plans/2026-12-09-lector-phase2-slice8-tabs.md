# Lector Phase 2 · Slice 8 — Tabs: Plan

A reading addresses its tab by its place, "tab N of window id W", because Safari's tabs have no id. So a tab that moves ends its reading: in the owner's Safari (2026-12-09), closing the tab to the left of the one being read stopped the reading at once with "The page went away." This slice makes the bridge find its tab again when a call misses it: among the tabs showing the reading's address, by the token the reading's page script holds. Nothing else changes: the reader, the page script and the contract are untouched, and a page that has really gone still ends the reading. Private windows and tab groups need nothing (the owner's checks, below). The Safari window problem of the development scripts is out of the slice (owner), and the misbehaving pages wait in the roadmap.

Source of truth for the design is [the spec](../specs/2026-11-12-lector-phase-2-reading-any-article-design.md) §4.1 (*Tab identity*) and §5.4; the slice's scope is the Slice 8 entry in [the index](2026-11-12-lector-phase2-slices.md).

Branch: `phase2-slice8-tabs`, off `main` at `4ca2cf6`, plus the slice's doc commits before this plan (`45042b3` to `df14da8`).

## Global constraints

- **Files touched, and only these:** `src/lector/safari/bridge.py`, `tests/safari/test_bridge.py`, `scripts/smoke_safari.py`. Then the agent's docs: this plan, the spec, the slice index, the roadmap.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in the order each task lists them (tests first). Each change is shown below as a diff against the file as the task before left it, which `git apply` takes. A file changed in several places is one whole-file Write, checked with `cmp` against the scratch-verified copy first (AGENTS.md's stack note on escapes: the test file holds `\t` and `\n` escapes).
- **The owner's Safari is the owner's.** The agent never drives it. The smoke script (Task 3) and the walk (Task 4) are owner-run, each step listed in the chat turn.

## Decisions made before planning

1. **A moved tab is found by its address, then its token (T2)** (owner, 2026-12-09). When a call misses the tab (no tab at its place, or a page there without this reading's page script), the bridge asks Safari once for every tab's address, and calls the page script only in the tabs showing the reading's address, its fragment aside: those in the same window first, then the rest. The first that holds this reading's token is the reading's tab, and is addressed from then on. The alternative, T1, called the page script in every open tab: one call per tab, and JavaScript run in pages the owner isn't reading.
2. **"A tab before it closes" is a case of its own** (owner's check, 2026-12-09), added to the index's goal and done-when beside dragging.
3. **Private windows and tab groups need nothing** (owner's checks, 2026-12-09): a reading starts in both. Switching a window to another tab group mid-reading ends the reading, rightly: the page is no longer loaded in any tab. The index's one-line message isn't needed, and the spec records both.
4. **The Safari window problem is out of the slice** (owner, 2026-12-09): it belongs to the development scripts, not the product. AGENTS.md keeps the standing rule.
5. **The reading's address is recorded once, at `start`, from Safari's own list of tabs** (agent, proposed with this plan), so it is compared in the same terms as the search's. It isn't updated as the reading goes on: a page that changes its address other than by its fragment (a single-page app's `pushState`) and then moves isn't found, and the reading ends as it does today. That case belongs with the misbehaving pages in the roadmap, picked up when one is reported.
6. **Two economies are left out** (agent): the search asks the tab it has just missed again when it still shows the address (a reloaded page, at a reading's end), and searches even when no address was recorded. Each costs one call of about 3 ms when a reading ends; a test for either would pin a call count, not behaviour, and mutation testing showed no test could tell them apart.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `a765bfb` and run there, task by task, each task's tests run red before its code, with the corpus under `data/` linked in so the corpus tests ran. Each **Expected:** line was observed in that copy, except Task 3's run of the smoke script and Task 4's walk, which need the owner's Safari. The copy lacks this plan file, which `ruff format --check` counts, so the real tree's "files already formatted" is the scratch figure plus one.

Specifically checked, rather than assumed:

- **The gates at `a765bfb`:** 616 passed and 16 expected failures, ruff clean, 72 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.
- **Safari 27.2's scripting dictionary** (`/Applications/Safari.app/Contents/Resources/Safari.sdef`): a tab has `source`, `URL`, `index`, `text`, `visible`, `name` and `pid`, and no id. A window has `current tab` and its tabs.
- **The list of tabs, in real AppleScript:** the text-building half of `LIST_TABS` (`TAB_LINES`), given Safari's two answers as literal lists, answers a line per tab, an empty address for a tab with `missing value`, and nothing for a window with no tabs; with no windows it answers the empty string. The half that asks Safari (`id of every window`, `URL of every tab of every window`) first runs against real Safari in the smoke script (Task 3).
- **No compile test for the list:** compiling the script through `NSAppleScript` doesn't launch an app that isn't running (checked with Chess), but it also accepts a misspelled property (`URLx of every tab`), so a compile test would catch nothing.
- **Playwright's `page.url` follows a fragment change**, so the fake's list of tabs shows `#notes` after `location.hash = 'notes'`, as Safari's `URL` does; the fragment test fails without the bridge's fragment handling (below).
- **Mutations of Task 2's bridge, each run against Task 2's tests** (with `PYTHONDONTWRITEBYTECODE=1 -p no:cacheprovider`): searching without putting the tab's own window first fails `test_a_moved_tab_is_looked_for_in_its_own_window_first`; comparing addresses with their fragments fails `test_a_moved_tab_is_found_after_the_page_went_to_a_fragment`; not keeping the found place fails `test_a_tab_found_again_is_asked_where_it_was_found`; taking the first tab showing the address without its token fails `test_of_two_tabs_showing_the_page_the_one_with_this_reading_is_found`; asking every tab rather than those showing the address (T1) fails `test_a_moved_tab_is_looked_for_only_in_tabs_showing_its_page`; not recording the address at `start` fails all eight tests of a moved tab. The two economies of decision 6 survived their mutations, which is why they were left out.
- **Every existing bridge test keeps its meaning** under Task 2. Two fakes change: `WebKitSafari` gains tabs, and `Refusing` answers the list of tabs with none, as Safari would when the reading's tab has closed. One test changes: destroying a closed tab now asks Safari twice the first time (the call, then the list of tabs), so it asserts that the second `destroy` asks nothing, which was its point.
- **The smoke script's new step is not verified:** `make new tab at end of tabs of window id N with properties {URL:…}` and `close tab 1 of window id N` are Safari's documented forms, but only the owner's run shows them working. Ruff checks the script; `basedpyright` doesn't cover `scripts/`.

---

## Task 1: The list of every tab

The search needs every tab's place and address, in as few Apple events as possible: Safari answers `id of every window` and `URL of every tab of every window` in one each, however many tabs are open, and AppleScript joins them into a line per tab. This task adds the script and tests its text-building half; nothing calls it yet.

- [ ] **Step 1: Write the failing test** in `tests/safari/test_bridge.py`

```diff
diff --git a/tests/safari/test_bridge.py b/tests/safari/test_bridge.py
index 5817e5b..e17adfe 100644
--- a/tests/safari/test_bridge.py
+++ b/tests/safari/test_bridge.py
@@ -7,7 +7,14 @@ import pytest
 from playwright.sync_api import Page
 
 from lector.safari import page_script
-from lector.safari.bridge import NO_SUCH_OBJECT, SafariError, SafariTab, literal, run_applescript
+from lector.safari.bridge import (
+    NO_SUCH_OBJECT,
+    TAB_LINES,
+    SafariError,
+    SafariTab,
+    literal,
+    run_applescript,
+)
 from lector.safari.contract import GONE, TickState, parse_init
 
 FIXTURES = Path(__file__).parents[1] / "page" / "fixtures"
@@ -63,6 +70,18 @@ def test_the_page_script_survives_being_put_in_a_literal() -> None:
     assert run_applescript(f"return {literal(script)}") == script
 
 
+def test_the_list_of_tabs_has_a_line_for_each_tab() -> None:
+    # Safari's two answers, given as literal lists: a tab with no page has no address, and a
+    # window can have no tabs while it closes.
+    answers = (
+        "set ids to {77, 88, 99}\n"
+        'set addresses to {{"https://a.example/x", missing value}, {}, {"https://b.example/y#z"}}\n'
+    )
+    assert run_applescript(answers + TAB_LINES) == (
+        "77\t1\thttps://a.example/x\n77\t2\t\n99\t1\thttps://b.example/y#z"
+    )
+
+
 def test_an_applescript_error_carries_its_number() -> None:
     with pytest.raises(SafariError) as raised:
         run_applescript('error "no such tab" number -1728')
```

- [ ] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/safari/test_bridge.py`
Expected: FAIL at collection, `ImportError: cannot import name 'TAB_LINES' from 'lector.safari.bridge'`

- [ ] **Step 3: Implement** in `src/lector/safari/bridge.py`

```diff
diff --git a/src/lector/safari/bridge.py b/src/lector/safari/bridge.py
index a89218b..a8c56c6 100644
--- a/src/lector/safari/bridge.py
+++ b/src/lector/safari/bridge.py
@@ -24,6 +24,28 @@ _FAILED = "error: "
 
 type Run = Callable[[str], str | None]
 
+# Lists every tab of every window, a line each: its window's id, its place in that window
+# and its address, separated by tab characters. Safari answers the windows' ids and their
+# tabs' addresses in one Apple event each, however many tabs are open.
+TAB_LINES = """set found to {}
+repeat with w from 1 to count of ids
+    set i to 0
+    repeat with address in item w of addresses
+        set i to i + 1
+        set address to contents of address
+        if address is missing value then set address to ""
+        set end of found to ((item w of ids) as text) & tab & (i as text) & tab & address
+    end repeat
+end repeat
+set AppleScript's text item delimiters to linefeed
+return found as text"""
+LIST_TABS = (
+    'tell application "Safari"\n'
+    "    set ids to id of every window\n"
+    "    set addresses to URL of every tab of every window\n"
+    "end tell\n" + TAB_LINES
+)
+
 
 class SafariError(Exception):
     """AppleScript or Safari reported an error, or the page script failed in the page."""
```

- [ ] **Step 4: Run the gates**

Run: `uv run pytest tests/safari/test_bridge.py`
Expected: 25 passed

Run: the six gates
Expected: 617 passed and 16 expected failures; ruff clean; 72 files formatted (73 in the real tree, with this plan); basedpyright 0 errors; tsc clean; Biome 17 files

- [ ] **Step 5: Commit (owner)** — `Add the AppleScript that lists every Safari tab's place and address`

## Task 2: Find a moved tab by its address and token

When a call misses the reading's tab, the bridge lists every tab, calls the page script in those showing the reading's address (the same window first), and keeps the place of the one holding this reading's token. A tick, and the `destroy` that ends a reading, both go through it, so a dragged tab keeps its reading and is left clean when the reading ends. The fake Safari gains several tabs, each a WebKit page at a window and a place, so a test can drag one.

- [ ] **Step 1: Write the failing tests** in `tests/safari/test_bridge.py` (one whole-file Write: the fake, the new tests and `Refusing` are separate regions)

```diff
diff --git a/tests/safari/test_bridge.py b/tests/safari/test_bridge.py
index e17adfe..875ec96 100644
--- a/tests/safari/test_bridge.py
+++ b/tests/safari/test_bridge.py
@@ -8,6 +8,7 @@ from playwright.sync_api import Page
 
 from lector.safari import page_script
 from lector.safari.bridge import (
+    LIST_TABS,
     NO_SUCH_OBJECT,
     TAB_LINES,
     SafariError,
@@ -18,6 +19,7 @@ from lector.safari.bridge import (
 from lector.safari.contract import GONE, TickState, parse_init
 
 FIXTURES = Path(__file__).parents[1] / "page" / "fixtures"
+OTHER_PAGE = (FIXTURES / "headings.html").as_uri()
 INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
 DO_JAVASCRIPT = re.compile(
     r'tell application "Safari" to do JavaScript (".*") in tab (\d+) of window id (\d+)', re.S
@@ -25,19 +27,47 @@ DO_JAVASCRIPT = re.compile(
 
 
 class WebKitSafari:
-    """Stands in for Safari behind AppleScript: runs each `do JavaScript` in a WebKit page,
-    after real AppleScript has read the JavaScript back out of its string literal."""
+    """Stands in for Safari behind AppleScript, with WebKit pages for its tabs, each at a
+    window's id and a place in that window. It runs each `do JavaScript` in the page at its
+    tab, after real AppleScript has read the JavaScript back out of its string literal, and
+    answers the list of every tab as Safari would. The reading's page starts in tab 2 of
+    window 77."""
 
     def __init__(self, page: Page) -> None:
         self.page = page
+        self.tabs: dict[tuple[int, int], Page] = {(77, 2): page}
         self.places: list[tuple[int, int]] = []
+        self.listings = 0
+
+    def move(self, window_id: int, tab_index: int) -> None:
+        """Moves the reading's page to another tab, as dragging its tab does, or closing a
+        tab before it."""
+        (place,) = [place for place, page in self.tabs.items() if page is self.page]
+        del self.tabs[place]
+        self.tabs[window_id, tab_index] = self.page
+
+    def open(self, window_id: int, tab_index: int, url: str) -> Page:
+        """Opens another page in a tab of its own."""
+        page = self.page.context.new_page()
+        page.goto(url)
+        self.tabs[window_id, tab_index] = page
+        return page
 
     def __call__(self, source: str) -> str | None:
+        if source == LIST_TABS:
+            self.listings += 1
+            return "\n".join(f"{w}\t{i}\t{page.url}" for (w, i), page in sorted(self.tabs.items()))
         match = DO_JAVASCRIPT.fullmatch(source)
         assert match is not None, source
-        self.places.append((int(match[2]), int(match[3])))
+        tab_index, window_id = int(match[2]), int(match[3])
+        self.places.append((tab_index, window_id))
+        page = self.tabs.get((window_id, tab_index))
+        if page is None:
+            raise SafariError(
+                f"Can’t get tab {tab_index} of window id {window_id}.", NO_SUCH_OBJECT
+            )
         script = run_applescript(f"return {match[1]}")
-        answer = self.page.evaluate("script => (0, eval)(script)", script)
+        answer = page.evaluate("script => (0, eval)(script)", script)
         return None if answer is None else str(answer)
 
 
@@ -115,6 +145,86 @@ def test_another_readings_page_script_is_gone_to_this_one(safari: WebKitSafari)
     assert tab.tick(TickState(0)) == GONE
 
 
+def test_a_tab_moved_along_its_window_keeps_its_reading(safari: WebKitSafari) -> None:
+    # Closing the tab before the reading's moves it one place to the left.
+    tab = started(safari)
+    safari.move(77, 1)
+    safari.page.keyboard.press("Alt+ArrowRight")
+    assert tab.tick(TickState(3)) == '[{"cmd":"next"}]'
+    assert safari.places[-1] == (1, 77)
+    assert lector_globals(safari.page) == ["object", 1]
+
+
+def test_a_tab_found_again_is_asked_where_it_was_found(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.move(77, 1)
+    tab.tick(TickState(3))
+    listings, calls = safari.listings, len(safari.places)
+    assert tab.tick(TickState(4)) == "[]"
+    assert (safari.listings, safari.places[calls:]) == (listings, [(1, 77)])
+
+
+def test_a_tab_whose_place_another_page_took_keeps_its_reading(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.move(77, 3)
+    safari.open(77, 2, OTHER_PAGE)
+    assert tab.tick(TickState(3)) == "[]"
+    assert safari.places[-1] == (3, 77)
+
+
+def test_a_tab_dragged_to_another_window_keeps_its_reading(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.move(88, 1)
+    assert tab.tick(TickState(3)) == "[]"
+    assert safari.places[-1] == (1, 88)
+
+
+def test_of_two_tabs_showing_the_page_the_one_with_this_reading_is_found(
+    safari: WebKitSafari,
+) -> None:
+    tab = started(safari)
+    safari.move(77, 3)
+    safari.open(77, 1, safari.page.url)
+    assert tab.tick(TickState(3)) == "[]"
+    assert safari.places[-2:] == [(1, 77), (3, 77)]
+
+
+def test_a_moved_tab_is_looked_for_in_its_own_window_first(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.move(77, 3)
+    safari.open(66, 1, safari.page.url)
+    assert tab.tick(TickState(3)) == "[]"
+    assert (1, 66) not in safari.places
+
+
+def test_a_moved_tab_is_looked_for_only_in_tabs_showing_its_page(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.move(77, 3)
+    safari.open(77, 1, OTHER_PAGE)
+    assert tab.tick(TickState(3)) == "[]"
+    assert (1, 77) not in safari.places
+
+
+def test_a_moved_tab_is_found_after_the_page_went_to_a_fragment(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.page.evaluate("() => { location.hash = 'notes'; }")
+    safari.move(77, 1)
+    assert tab.tick(TickState(3)) == "[]"
+
+
+def test_a_page_no_tab_shows_has_gone(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.tabs.clear()
+    assert tab.tick(TickState(0)) == GONE
+
+
+def test_destroy_reaches_a_moved_tab(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.move(88, 1)
+    tab.destroy()
+    assert lector_globals(safari.page) == ["undefined", 0]
+
+
 def test_destroy_removes_the_page_script_once(safari: WebKitSafari) -> None:
     tab = started(safari)
     tab.destroy()
@@ -145,7 +255,8 @@ def test_a_page_script_that_does_not_load_is_an_error() -> None:
 
 
 class Refusing:
-    """Stands in for Safari when the tab is closed, or for any other error."""
+    """Stands in for Safari when the tab is closed, or for any other error: every
+    `do JavaScript` fails, and no tab is open."""
 
     def __init__(self, number: int) -> None:
         self.number = number
@@ -153,6 +264,8 @@ class Refusing:
 
     def __call__(self, source: str) -> str | None:
         self.calls += 1
+        if source == LIST_TABS:
+            return ""
         raise SafariError("Can’t get tab 2 of window id 77.", self.number)
 
 
@@ -170,12 +283,13 @@ def test_any_other_safari_error_is_raised() -> None:
         SafariTab(77, 2, run=Refusing(-1743)).tick(TickState(0))
 
 
-def test_destroying_a_closed_tab_does_nothing_and_asks_once() -> None:
+def test_destroying_a_closed_tab_does_nothing_and_asks_only_the_first_time() -> None:
     safari = Refusing(NO_SUCH_OBJECT)
     tab = SafariTab(77, 2, run=safari)
     tab.destroy()
+    calls = safari.calls
     tab.destroy()
-    assert safari.calls == 1
+    assert safari.calls == calls
 
 
 class Scripted:
```

- [ ] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/safari/test_bridge.py`
Expected: 9 failed, 26 passed. Seven answer `'gone'` where the tab has only moved (`assert 'gone' == '[]'`, and `'[{"cmd":"next"}]'` for the moved tab's key press), `test_a_tab_found_again_is_asked_where_it_was_found` likewise, and `test_destroy_reaches_a_moved_tab` finds the page script still in the moved tab (`['object', 1] == ['undefined', 0]`).

- [ ] **Step 3: Implement** in `src/lector/safari/bridge.py` (one whole-file Write)

```diff
diff --git a/src/lector/safari/bridge.py b/src/lector/safari/bridge.py
index a8c56c6..5b0bb3e 100644
--- a/src/lector/safari/bridge.py
+++ b/src/lector/safari/bridge.py
@@ -23,6 +23,8 @@ NO_SUCH_OBJECT = -1728
 _FAILED = "error: "
 
 type Run = Callable[[str], str | None]
+# Where a tab is: its window's id and its place in that window, counting from 1.
+type Place = tuple[int, int]
 
 # Lists every tab of every window, a line each: its window's id, its place in that window
 # and its address, separated by tab characters. Safari answers the windows' ids and their
@@ -73,13 +75,15 @@ def literal(text: str) -> str:
 
 
 class SafariTab:
-    """One Safari tab, found by its window's id and its place in that window, and the page
-    script Lector puts in it for one reading."""
+    """One Safari tab, and the page script Lector puts in it for one reading. Safari's tabs
+    have no id, so the tab is addressed by its place; when the tab moves, the reading finds
+    it again among the tabs showing its page's address, by its page script's token."""
 
     def __init__(self, window_id: int, tab_index: int, run: Run = run_applescript) -> None:
-        self._where = f"tab {tab_index} of window id {window_id}"
+        self._place: Place = (window_id, tab_index)
         self._run = run
         self._token = secrets.token_hex(8)
+        self._address = ""
         self._destroyed = False
 
     @classmethod
@@ -101,53 +105,90 @@ class SafariTab:
 
     def start(self) -> tuple[Sentence, ...]:
         """Put the page script in the tab, and find the article's sentences."""
-        loaded = self._javascript(page_script())
+        loaded = self._javascript(self._place, page_script())
         if loaded != "ok":
             raise SafariError(f"the page script didn't load: it answered {loaded!r}")
-        return parse_init(self._call(f"init({InitRequest(self._token).to_json()})", mine=False))
+        request = InitRequest(self._token).to_json()
+        sentences = parse_init(self._ask(self._place, f"init({request})", mine=False))
+        self._address = dict(self._tabs()).get(self._place, "")
+        return sentences
 
     def tick(self, state: TickState) -> str:
         """Highlight the current sentence and take the commands given since the last tick,
-        as JSON text, or `GONE` once the page has gone."""
-        try:
-            return self._call(f"tick({state.to_json()})")
-        except SafariError as error:
-            if error.number == NO_SUCH_OBJECT:
-                return GONE
-            raise
+        as JSON text, or `GONE` once no tab holds this reading's page."""
+        return self._call(f"tick({state.to_json()})")
 
     def destroy(self) -> None:
-        """Remove the page script, if the page still has this reading's. Only the first call
-        does anything, and a tab that has closed is left alone."""
+        """Remove the page script, from whichever tab holds this reading's page now. Only the
+        first call does anything, and a page that has gone is left alone."""
         if self._destroyed:
             return
         self._destroyed = True
-        try:
-            self._call("destroy()")
-        except SafariError as error:
-            if error.number != NO_SUCH_OBJECT:
-                raise
-
-    def _call(self, call: str, *, mine: bool = True) -> str:
-        """Call a method of the page script and answer its result as JSON text, or `GONE`
-        when the page has no page script, or (when `mine`) another reading's, or when the
-        page didn't run the call at all, as happens while its tab is closing."""
+        self._call("destroy()")
+
+    def _call(self, call: str) -> str:
+        """Call this reading's page script and answer its result as JSON text, or `GONE` when
+        no tab holds it. When the tab isn't where it was (it was dragged, or a tab before it
+        closed), it is looked for among the tabs showing the same address, and addressed
+        where it is found from then on."""
+        answer = self._ask(self._place, call)
+        if answer != GONE:
+            return answer
+        for place in self._tabs_showing_the_address():
+            answer = self._ask(place, call)
+            if answer != GONE:
+                self._place = place
+                return answer
+        return GONE
+
+    def _ask(self, place: Place, call: str, *, mine: bool = True) -> str:
+        """Call a method of the page script in the tab at `place` and answer its result as
+        JSON text, or `GONE` when the page has no page script, or when the page didn't run
+        the call at all, as happens while its tab is closing. When `mine`, it is also `GONE`
+        when the page script is another reading's, or when no tab is at `place`."""
         missing = "lector === undefined"
         if mine:
             missing += f" || lector.token !== {json.dumps(self._token)}"
-        answer = self._javascript(
-            "(() => { const lector = window.__lector;"
-            f" if ({missing}) return {json.dumps(GONE)};"
-            f' try {{ return JSON.stringify(lector.{call}) ?? "null"; }}'
-            f" catch (error) {{ return {json.dumps(_FAILED)} + error; }} }})()"
-        )
+        try:
+            answer = self._javascript(
+                place,
+                "(() => { const lector = window.__lector;"
+                f" if ({missing}) return {json.dumps(GONE)};"
+                f' try {{ return JSON.stringify(lector.{call}) ?? "null"; }}'
+                f" catch (error) {{ return {json.dumps(_FAILED)} + error; }} }})()",
+            )
+        except SafariError as error:
+            if mine and error.number == NO_SUCH_OBJECT:
+                return GONE
+            raise
         if answer is None:
             return GONE
         if answer.startswith(_FAILED):
             raise SafariError(f"the page script failed: {answer.removeprefix(_FAILED)}")
         return answer
 
-    def _javascript(self, script: str) -> str | None:
+    def _tabs_showing_the_address(self) -> list[Place]:
+        """The tabs showing this reading's address, its fragment aside: those in this tab's
+        window first, then the rest, each in Safari's order."""
+        page = _without_fragment(self._address)
+        places = [place for place, address in self._tabs() if _without_fragment(address) == page]
+        return sorted(places, key=lambda place: place[0] != self._place[0])
+
+    def _tabs(self) -> list[tuple[Place, str]]:
+        """Every tab of every window, by its place, with its address."""
+        tabs: list[tuple[Place, str]] = []
+        for line in (self._run(LIST_TABS) or "").splitlines():
+            window_id, tab_index, address = line.split("\t", 2)
+            tabs.append(((int(window_id), int(tab_index)), address))
+        return tabs
+
+    def _javascript(self, place: Place, script: str) -> str | None:
+        window_id, tab_index = place
         return self._run(
-            f'tell application "Safari" to do JavaScript {literal(script)} in {self._where}'
+            f'tell application "Safari" to do JavaScript {literal(script)}'
+            f" in tab {tab_index} of window id {window_id}"
         )
+
+
+def _without_fragment(address: str) -> str:
+    return address.split("#", 1)[0]
```

- [ ] **Step 4: Run the gates**

Run: `uv run pytest tests/safari/test_bridge.py`
Expected: 35 passed

Run: the six gates
Expected: 627 passed and 16 expected failures; ruff clean; 72 files formatted (73 in the real tree); basedpyright 0 errors; tsc clean; Biome 17 files

- [ ] **Step 5: Commit (owner)** — `Find a reading's tab again by its address and token when the tab moves`

## Task 3: The smoke script follows a tab when the tab before it closes

Playwright's WebKit isn't Safari, so the smoke script checks the search in real Safari, in its own window: it adds a second tab on the article fixture, starts a reading there, closes the first tab, and checks that the next tick finds the tab at its new place, highlights there and is left clean. It times the tick that searched. Dragging a tab, and moving it to another window, are the owner's walk (Task 4): AppleScript's `move` for tabs isn't something the agent can try here.

- [ ] **Step 1: Change** `scripts/smoke_safari.py` (one whole-file Write: the docstring, a shared `HIGHLIGHTED`, the `javascript` helper's tab, and the new step)

```diff
diff --git a/scripts/smoke_safari.py b/scripts/smoke_safari.py
index 24544b8..4907600 100644
--- a/scripts/smoke_safari.py
+++ b/scripts/smoke_safari.py
@@ -4,8 +4,9 @@
 
 Playwright's WebKit isn't Safari, so this checks in Safari itself what the tests check
 there: the sentences `init` finds, the highlight and its style, a silent reading from the
-first sentence to the last, a reload and a closed window each ending a reading, and the
-page left as it was. It opens a window on the article fixture and closes it at the end.
+first sentence to the last, a reading following its tab when a tab before it closes, a
+reload and a closed window each ending a reading, and the page left as it was. It opens a
+window on the article fixture, adds a second tab, and closes the window at the end.
 It makes no sound: the reading's speech is the fake synth's silence.
 
 Needs Safari running, with Develop ▸ Allow JavaScript from Apple Events on. The ⌥-keys
@@ -30,6 +31,10 @@ from lector.safari.contract import GONE, TickState, parse_init
 TESTS = Path(__file__).parents[1] / "tests"
 FIXTURE = (TESTS / "page" / "fixtures" / "article.html").as_uri()
 INIT_ANSWER = TESTS / "contract" / "init-answer.json"
+# The text of the highlighted sentence.
+HIGHLIGHTED = (
+    "[...CSS.highlights.get('lector-sentence')].map((range) => range.toString()).join('|')"
+)
 # What a page script could leave behind.
 LEFTOVERS = (
     "JSON.stringify([typeof window.__lector, CSS.highlights.size,"
@@ -64,8 +69,8 @@ def main() -> None:
 
 
 def check(window_id: int) -> None:
-    def javascript(script: str) -> str | None:
-        return safari(f"do JavaScript {literal(script)} in tab 1 of window id {window_id}")
+    def javascript(script: str, tab: int = 1) -> str | None:
+        return safari(f"do JavaScript {literal(script)} in tab {tab} of window id {window_id}")
 
     wait_for_load(javascript)
     page_before = javascript("document.documentElement.outerHTML")
@@ -76,9 +81,7 @@ def check(window_id: int) -> None:
     print(f"ok: init found the {len(sentences)} sentences WebKit finds")
 
     assert tab.tick(TickState(3)) == "[]"
-    highlighted = javascript(
-        "[...CSS.highlights.get('lector-sentence')].map((range) => range.toString()).join('|')"
-    )
+    highlighted = javascript(HIGHLIGHTED)
     assert highlighted == sentences[3].text, highlighted
     rules = javascript(
         "document.adoptedStyleSheets.flatMap((sheet) => [...sheet.cssRules])"
@@ -90,9 +93,7 @@ def check(window_id: int) -> None:
     print("ok: the highlight covers sentence 4, styled from the adopted style sheet")
 
     assert tab.tick(TickState(1)) == "[]"
-    moved = javascript(
-        "[...CSS.highlights.get('lector-sentence')].map((range) => range.toString()).join('|')"
-    )
+    moved = javascript(HIGHLIGHTED)
     assert moved == sentences[1].text, moved
     print("ok: a tick moves the highlight to the next sentence it is given")
 
@@ -116,6 +117,27 @@ def check(window_id: int) -> None:
     assert until_gone(reloaded), "a reloaded page never answered gone"
     print("ok: a reloaded page has gone")
 
+    wait_for_load(javascript)
+    safari(
+        f"make new tab at end of tabs of window id {window_id}"
+        f" with properties {{URL:{literal(FIXTURE)}}}"
+    )
+    wait_for_load(lambda script: javascript(script, tab=2))
+    following = SafariTab(window_id, 2)
+    following.start()
+    safari(f"close tab 1 of window id {window_id}")
+    started = time.perf_counter()
+    assert following.tick(TickState(2)) == "[]"
+    found_ms = (time.perf_counter() - started) * 1000
+    highlighted = javascript(HIGHLIGHTED)
+    assert highlighted == sentences[2].text, highlighted
+    following.destroy()
+    assert javascript(LEFTOVERS) == '["undefined",0,0]'
+    print(
+        f"ok: a reading follows its tab when the tab before it closes, found again in"
+        f" {found_ms:.1f} ms, and its page is left as it was"
+    )
+
     wait_for_load(javascript)
     closed = SafariTab(window_id, 1)
     closed.start()
```

- [ ] **Step 2: Run the gates**

Run: the six gates
Expected: 627 passed and 16 expected failures; ruff clean; 72 files formatted (73 in the real tree); basedpyright 0 errors; tsc clean; Biome 17 files

- [ ] **Step 3: The owner runs the smoke script**, when they choose to (it opens a Safari window, adds a tab, closes that tab, and closes the window at the end; AGENTS.md's stack note on the development scripts' windows applies)

Run: `uv run scripts/smoke_safari.py`
Expected (not observed: only the owner's run shows it): every earlier `ok:` line as before; then `ok: a reloaded page has gone`; then `ok: a reading follows its tab when the tab before it closes, found again in N ms, and its page is left as it was`; then the closed window's line and `Smoke test passed.`

- [ ] **Step 4: Commit (owner)** — `Check in the smoke script that a reading follows its tab when the tab before it closes`

## Task 4: The owner's walk

The cases the index names, in the owner's own Safari, each with `uv run lector read`, each step listed in the chat turn when it comes. For each: the reading carries on without a break, the highlight is on the page in its new place, and when the reading is stopped with Control-C the highlight is gone.

- [ ] (owner) An article in the second tab, another tab to its left; close the left-hand tab mid-reading.
- [ ] (owner) Drag the article's tab to another position in its window mid-reading.
- [ ] (owner) Drag the article's tab out into another window mid-reading.
- [ ] (owner) Close the article's own tab mid-reading: the reading ends with "The page went away."

## Task 5: Close out the slice

- [ ] Review the slice's diffs end to end (agent)
- [ ] Amend the spec where the plan deviated from its letter: §4.1's *Tab identity* says the bridge looks in "the other tabs of the window, then in every window"; it now looks only in tabs showing the reading's address (agent)
- [ ] Write the slice index's Result note and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase2-slice8-tabs`

## Done when

A tab whose left-hand neighbour closes, a tab dragged to a new position, and a tab dragged into another window each keep reading in the owner's Safari, and the first holds in the smoke script; the bridge's tests are 35, all passing; all six gates green.

## Self-review

- **Index and spec coverage:** the index's *Introduces* (the search; private windows and tab groups checked, no message), *Tests* (the fake Safari whose tab moves between places and windows, and whose tab has truly gone; the smoke script moving its own tab) and *Done when* each have a task. The search's order differs from the spec's letter (decision 1), amended in Task 5.
- **Not built, and where it lives:** a page whose address changed other than by its fragment and that then moves (decision 5), with the misbehaving pages in the roadmap; dragging and moving a tab to another window are checked by hand, not in the smoke script.
- **Names across tasks:** `TAB_LINES` and `LIST_TABS` (Task 1) are what the fake answers in Task 2; `Place` and `_tabs` appear first in Task 2.
