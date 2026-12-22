# Lector Phase 3 · Slice 4b — Read page, Pause / Resume and a chord for every command: Implementation Plan

Listen and Read front tab instead become one command, **Read page** (⌃⌥L), and pause gets a command of its own, **Pause / Resume** (⌃⌥P); Stop reading, Next sentence and Previous sentence get ⌃⌥S, ⌃⌥] and ⌃⌥[. Read page reads the front Safari tab with nothing reading, pauses or resumes when the front tab is the page being read, and in front of another page reads that page in its place, once it is known to have something to read. Each command shows its chord beside its menu item, through slice 4's mechanism. A recorder for changing the chords stays with the roadmap's *Shortcut behaviour* thread; messages as notifications are slice 5's.

Source of truth for the design is [the spec](../specs/2026-12-12-lector-phase-3-menu-bar-app-design.md) §5.3 (the commands, as decided with the owner on 2026-12-20, commit `ec586c6`), with §2's "Never lose your place" and §4.2's invariant 5 as amended; the slice's scope is the Slice 4b entry in [the index](2026-12-12-lector-phase3-slices.md).

Branch: `phase3-slice4b-commands`, off `main` at `44bf517`; the design commit `ec586c6` is on it.

## Global constraints

- **Files touched, and only these:** `src/lector/safari/bridge.py`, `src/lector/app/control.py`, `src/lector/app/menu.py`, `src/lector/app/shortcuts.py`, and their tests: `tests/safari/test_bridge.py`, `tests/app/fakes.py`, `tests/app/test_control.py`, `tests/app/test_menu.py`, `tests/app/test_shortcuts.py`, `tests/app/test_status_menu.py`. Then the agent's docs: this plan, the README, the spec, the slice index.
- **Every task ends green on every gate** (`uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in the order each task lists them (tests first). Each change is shown below as a diff against the file as the task before left it. A file changed in more than one region is one whole-file Write of the scratch-verified copy, checked with `cmp` against it before and after; a single-region change is one Edit.
- **Escapes in whole-file Writes** (AGENTS.md's stack note): `tests/safari/test_bridge.py` holds the escapes `\u2028` and `\u2029` in a parametrize list, which must stay escapes; the app's files hold `⌃⌥⇧⌘`, `…`, `¬` and `‘` as literal characters, as the scratch copies do. `cmp` against the scratch copy catches either.
- **No test registers a chord the owner uses, touches Safari, plays sound or writes outside a temporary folder.** The bridge's tests drive WebKit pages behind a stand-in for AppleScript; the binding's tests register only ⌃⌥⇧⌘L.
- **The owner's Safari is the owner's.** The walk in Task 4 is the owner's, each step listed in the chat turn.

## Decisions made before planning

The commands are the owner's (2026-12-20, spec §5.3). These are the agent's, for the owner to confirm or change at sign-off:

1. **"The same page" is asked of the reading's own tab:** `SafariTab.in_front()` finds the current tab of Safari's front window (the lookup `SafariTab.front` already makes, moved into a shared `_front_place`) and asks its page script for its token, with the check every call of the reading already makes (`_ask` with `mine`). One `do JavaScript` call after the lookup. It refuses rather than launching Safari, as `front` does, and a front window that has gone is "not in front".
2. **A replacement is synchronous, and the reading lock passes across.** Read page in front of another page starts that page first (page script in, sentences found); only if it has something to read is the old reading ended and closed at once, the way Quit closes one (interrupt, then the tick that ends it closes what it opened), and the new one opened in the same call. The old reading's lock moves to the new reading (`ExitStack.pop_all`), so `lector read` can never take it between the two. This replaces slice 3's `_instead` (a tab kept until the next tick closed the old reading), so no state waits between ticks, and Stop or Quit can't meet a half-made replacement. How the replaced reading ended isn't said (it was "Stopped." before, cleared at once by the new reading).
3. **The close is shared with Quit** as `_close_now(current, abandon=...)`: Quit passes `abandon=True`, so it still doesn't wait for the sentence being made; a replacement waits for it, as every ending but Quit does (AGENTS.md's stack note). An error leaving the old page is now written out to the log, from Quit too, where Quit dropped it.
4. **A fix found while planning: a shortcut after the voice failed to load.** The menu disables Listen once Kokoro fails, but a chord reaches `choose` regardless (slice 4), and `_start` then put the page script in, took the reading lock and made a reading that waits for a voice that never comes: ticking every 40 ms for good, the lock held, the message about the voice cleared (observed in scratch at `ec586c6`). `_start` now says the voice's error again and touches nothing. **The owner may strike this** and home it elsewhere; it is two lines and one test in Task 2.
5. **Two tasks for the command change, so each is reviewable:** Task 2 adds `"read"` and `"pause"` to `Choice` beside the old two and teaches `Control` them; Task 3 switches the menu, the chords and the key codes over and deletes `"listen"`, `"instead"` and `_instead`. Between the two, the app still shows the old menu and chords.
6. **The key codes are Carbon's `kVK_ANSI_*` values** from `Events.h` (L `0x25`, P `0x23`, S `0x01`, `]` `0x1E`, `[` `0x21`), places on the keyboard; the menu's key equivalents are the characters. They agree on the US layout this Mac uses (`com.apple.keylayout.US`). `_KEY_CODES` becomes public `KEY_CODES` so a test can pin the table against `SHORTCUTS`.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `ec586c6` (a `git worktree` in the scratch directory, with `data/`, `wheels/` and `node_modules/` linked in, `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv` and `VIRTUAL_ENV` unset), task by task, each task's tests run red before its code. Each **Expected:** line was observed in that copy at that task's own commit there (`d5ab865`, `d0ea4ca`, `589c345`). The copy lacks this plan file, which `ruff format --check` counts, so the real tree's "files already formatted" is the scratch figure plus one, as the Expected lines below already give it.

Specifically checked, rather than assumed:

- **The gates at `ec586c6`** (the branch, and scratch): 749 passed and 16 expected failures, ruff clean, 92 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.
- **The bug in decision 4**, at `ec586c6`: a `Control` whose voice failed, given `choose("listen")`, ended with `title` "The Quiet Orchard", no message and `busy` true after 50 ticks.
- **`in_front` against WebKit pages:** true for the reading's tab, after it moved to another window too; false for another page that holds another reading's page script, and for the same article open in a second tab with no page script. A mutation that dropped the token check (`mine=False`) failed the other-page test.
- **Mutations of `Control`**, run with `PYTHONDONTWRITEBYTECODE=1 -p no:cacheprovider`, each caught: no in-front check (6 failed); the lock not passed across (2); the replaced reading's error not written out (1); no failed-voice guard (1); the replaced reading's ending said (2); Quit not abandoning (1).
- **The five keys as Carbon hot keys:** L, P, S, `]` and `[` with all four modifiers (a chord no one uses) registered with no refusal, held for a moment.
- **Key equivalents:** an `NSMenu` given ⌃⌥] through `performKeyEquivalent:` chooses the item showing ⌃⌥], as it does for ⌃⌥L (`tests/app/test_status_menu.py`).
- **Not checked by the agent, and why:** `lector app` itself, which holds the chords, shows the status item and reads the owner's Safari, and `in_front`'s AppleScript against real Safari; both are the owner's walk in Task 4. The smoke script doesn't change (the reading path it drives is untouched).

---

## Task 1: Ask whether a reading's page is Safari's front tab

The bridge learns to answer "is this reading's page the one in front?", which Read page needs to tell pausing from replacing. Nothing calls it yet, so the app behaves as before.

- [x] **Step 1: Write the failing tests** in `tests/safari/test_bridge.py` (five regions: one whole-file Write; mind its `\u2028 \u2029` escapes). The stand-in Safari answers the front-tab lookup from a `front` place, and five tests pin `in_front`.

```diff
@@ -21,6 +21,8 @@ from lector.safari.contract import GONE, TickState, parse_init
 FIXTURES = Path(__file__).parents[1] / "page" / "fixtures"
 OTHER_PAGE = (FIXTURES / "headings.html").as_uri()
 INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
+IS_RUNNING = 'return (application "Safari" is running) as text'
+FRONT_TAB = "(index of current tab of front window as text)"
 DO_JAVASCRIPT = re.compile(
     r'tell application "Safari" to do JavaScript (".*") in tab (\d+) of window id (\d+)', re.S
 )
@@ -31,11 +33,12 @@ class WebKitSafari:
     window's id and a place in that window. It runs each `do JavaScript` in the page at its
     tab, after real AppleScript has read the JavaScript back out of its string literal, and
     answers the list of every tab as Safari would. The reading's page starts in tab 2 of
-    window 77."""
+    window 77, which is the current tab of the front window until `front` is moved."""
 
     def __init__(self, page: Page) -> None:
         self.page = page
         self.tabs: dict[tuple[int, int], Page] = {(77, 2): page}
+        self.front = (77, 2)
         self.places: list[tuple[int, int]] = []
         self.listings = 0
 
@@ -57,6 +60,11 @@ class WebKitSafari:
         if source == LIST_TABS:
             self.listings += 1
             return "\n".join(f"{w}\t{i}\t{page.url}" for (w, i), page in sorted(self.tabs.items()))
+        if source == IS_RUNNING:
+            return "true"
+        if source.endswith(FRONT_TAB):
+            window_id, tab_index = self.front
+            return f"{window_id} {tab_index}"
         match = DO_JAVASCRIPT.fullmatch(source)
         assert match is not None, source
         tab_index, window_id = int(match[2]), int(match[3])
@@ -133,6 +141,33 @@ def test_a_tick_highlights_and_hands_over_the_keys(safari: WebKitSafari) -> None
     assert lector_globals(safari.page) == ["object", 1]
 
 
+def test_a_reading_whose_page_is_in_the_front_tab_is_in_front(safari: WebKitSafari) -> None:
+    assert started(safari).in_front()
+
+
+def test_a_reading_is_not_in_front_while_another_page_is(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.open(77, 3, OTHER_PAGE)
+    # The other page has a page script too, another reading's.
+    SafariTab(77, 3, run=safari).start()
+    safari.front = (77, 3)
+    assert not tab.in_front()
+
+
+def test_the_same_page_open_in_the_front_tab_is_not_the_reading_s(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.open(77, 3, safari.page.url)
+    safari.front = (77, 3)
+    assert not tab.in_front()
+
+
+def test_a_reading_whose_tab_moved_to_the_front_is_in_front(safari: WebKitSafari) -> None:
+    tab = started(safari)
+    safari.move(88, 1)
+    safari.front = (88, 1)
+    assert tab.in_front()
+
+
 def test_a_page_reloaded_since_start_has_gone(safari: WebKitSafari) -> None:
     tab = started(safari)
     safari.page.reload()
@@ -322,6 +357,14 @@ def test_front_refuses_rather_than_launching_safari() -> None:
     assert "tell" not in safari.sources[0]
 
 
+def test_in_front_refuses_rather_than_launching_safari() -> None:
+    safari = Scripted("false")
+    with pytest.raises(SafariError, match="Safari isn't running"):
+        SafariTab(77, 2, run=safari).in_front()
+    assert len(safari.sources) == 1
+    assert "tell" not in safari.sources[0]
+
+
 def test_front_says_when_safari_has_no_window() -> None:
     safari = Scripted("true", SafariError("Can’t get window 1.", NO_SUCH_OBJECT))
     with pytest.raises(SafariError, match="Safari has no window open"):
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/safari/test_bridge.py`
Expected: 5 failed, 35 passed; each `AttributeError: 'SafariTab' object has no attribute 'in_front'`.

- [x] **Step 3: Implement** in `src/lector/safari/bridge.py` (three regions: one whole-file Write). `front`'s lookup moves into `_front_place`, which `in_front` shares.

```diff
@@ -88,19 +88,7 @@ class SafariTab:
     @classmethod
     def front(cls, run: Run = run_applescript) -> Self:
         """The current tab of Safari's front window. Refuses rather than launching Safari."""
-        if run('return (application "Safari" is running) as text') != "true":
-            raise SafariError("Safari isn't running.")
-        try:
-            answer = run(
-                'tell application "Safari" to return (id of front window as text) & " " & '
-                "(index of current tab of front window as text)"
-            )
-        except SafariError as error:
-            if error.number == NO_SUCH_OBJECT:
-                raise SafariError("Safari has no window open.", error.number) from error
-            raise
-        window_id, tab_index = str(answer).split()
-        return cls(int(window_id), int(tab_index), run)
+        return cls(*_front_place(run), run)
 
     def start(self) -> InitAnswer:
         """Put the page script in the tab, and find the page's title and its article's
@@ -113,6 +101,11 @@ class SafariTab:
         self._address = dict(self._tabs()).get(self._place, "")
         return answer
 
+    def in_front(self) -> bool:
+        """Whether this reading's page is in the current tab of Safari's front window: that
+        tab's page script is this reading's. Refuses rather than launching Safari."""
+        return self._ask(_front_place(self._run), "token") != GONE
+
     def tick(self, state: TickState) -> str:
         """Highlight the current sentence and take the commands given since the last tick,
         as JSON text, or `GONE` once no tab holds this reading's page."""
@@ -190,5 +183,22 @@ class SafariTab:
         )
 
 
+def _front_place(run: Run) -> Place:
+    """Where the current tab of Safari's front window is."""
+    if run('return (application "Safari" is running) as text') != "true":
+        raise SafariError("Safari isn't running.")
+    try:
+        answer = run(
+            'tell application "Safari" to return (id of front window as text) & " " & '
+            "(index of current tab of front window as text)"
+        )
+    except SafariError as error:
+        if error.number == NO_SUCH_OBJECT:
+            raise SafariError("Safari has no window open.", error.number) from error
+        raise
+    window_id, tab_index = str(answer).split()
+    return int(window_id), int(tab_index)
+
+
 def _without_fragment(address: str) -> str:
     return address.split("#", 1)[0]
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 754 passed and 16 expected failures; ruff clean; 93 files already formatted; basedpyright 0 errors; tsc clean; Biome checked 17 files.

- [x] **Step 5: Commit (owner)** — `Ask whether a reading's page is in Safari's front tab, by its page script's token`

## Task 2: Read page and Pause / Resume in the app's logic

`Control` learns the two new choices: Read page starts, toggles or replaces as spec §5.3's table says, checking a new page before ending the old reading, and Pause / Resume only toggles. The menu and the chords still offer the old commands until Task 3, so nothing changes in the app yet; the tests drive `choose` directly.

- [x] **Step 1: Give the stand-in tab `in_front`** in `tests/app/fakes.py` (one region: an Edit).

```diff
@@ -46,12 +46,20 @@ class FakePage:
 
 
 class FakeTab(FakePage):
-    """Stands in for a Safari tab: `start` answers as the page script would on its page."""
+    """Stands in for a Safari tab: `start` answers as the page script would on its page, and
+    `in_front` says whether its page is Safari's front tab, as `front` says."""
 
     def __init__(self, answer: InitAnswer = ANSWER, log: list[str] | None = None) -> None:
         super().__init__(log)
         self.answer = answer
         self.start_failure: Exception | None = None
+        self.front = False
+        self.front_failure: Exception | None = None
+
+    def in_front(self) -> bool:
+        if self.front_failure is not None:
+            raise self.front_failure
+        return self.front
 
     def start(self) -> InitAnswer:
         self._log.append("start")
```

- [x] **Step 2: Write the failing tests** in `tests/app/test_control.py` (many regions: one whole-file Write). The tests that started a reading with `"listen"` start it with `"read"`; the pause test becomes Read page on its own page; twelve tests are new. The two Read front tab instead tests stay until Task 3.

```diff
@@ -139,10 +139,10 @@ def test_the_voice_loaded_is_the_saved_one(lector: Lector) -> None:
     assert lector.voice.loaded == ["bf_emma"]
 
 
-def test_listen_reads_the_front_tab_to_its_end_and_lets_go_of_it(lector: Lector) -> None:
+def test_read_page_reads_the_front_tab_to_its_end_and_lets_go_of_it(lector: Lector) -> None:
     control = lector.start()
     tab = lector.tab()
-    control.choose("listen")
+    control.choose("read")
     assert control.state.title == "The Quiet Orchard"
     assert control.busy
     tick_until(control, lambda: reading_ended(control))
@@ -157,18 +157,18 @@ def test_one_voice_reads_one_reading_after_another(lector: Lector) -> None:
     control = lector.start()
     for _ in range(2):
         lector.tab()
-        control.choose("listen")
+        control.choose("read")
         tick_until(control, lambda: reading_ended(control))
     assert lector.voice.loaded == ["af_heart"]
     assert lector.log == ["start", "destroy", "output closed"] * 2
 
 
-def test_listen_while_the_voice_loads_starts_the_page_now_and_reads_it_once_loaded(
+def test_read_page_while_the_voice_loads_starts_the_page_now_and_reads_it_once_loaded(
     lector: Lector,
 ) -> None:
     control = lector.start(loaded=False)
     lector.tab()
-    control.choose("listen")
+    control.choose("read")
     control.tick()
     assert lector.log == ["start"]
     assert control.state == State("loading", title="The Quiet Orchard")
@@ -176,24 +176,166 @@ def test_listen_while_the_voice_loads_starts_the_page_now_and_reads_it_once_load
     tick_until(control, lambda: control.state.reading is not None)
 
 
-def test_listen_during_a_reading_pauses_it_and_again_resumes_it(lector: Lector) -> None:
+def status(control: Control) -> str:
+    reading = control.state.reading
+    assert reading is not None
+    return reading.status
+
+
+def test_read_page_on_the_page_being_read_pauses_it_and_again_resumes_it(lector: Lector) -> None:
+    control = lector.start()
+    lector.tab().front = True
+    control.choose("read")
+    control.tick()
+    control.choose("read")
+    assert status(control) == "playing"
+    control.tick()
+    assert status(control) == "paused"
+    control.choose("read")
+    control.tick()
+    assert status(control) == "playing"
+    assert lector.log == ["start"]
+
+
+def test_pause_pauses_and_resumes_the_reading_without_asking_safari(lector: Lector) -> None:
+    control = lector.start()
+    lector.tab().front_failure = SafariError("Safari isn't running.")
+    control.choose("read")
+    control.tick()
+    control.choose("pause")
+    control.tick()
+    assert status(control) == "paused"
+    control.choose("pause")
+    control.tick()
+    assert status(control) == "playing"
+    assert control.state.message is None
+
+
+def test_pause_with_nothing_reading_does_nothing(lector: Lector) -> None:
     control = lector.start()
     lector.tab()
-    control.choose("listen")
+    control.choose("pause")
+    assert control.state == State("ready")
+    assert lector.log == []
+
+
+def test_read_page_on_its_page_while_the_voice_loads_does_nothing(lector: Lector) -> None:
+    control = lector.start(loaded=False)
+    lector.tab().front = True
+    control.choose("read")
+    control.choose("read")
+    assert control.state == State("loading", title="The Quiet Orchard")
+    assert lector.log == ["start"]
+
+
+def test_read_page_in_front_of_another_page_reads_that_page_instead_at_once(
+    lector: Lector,
+) -> None:
+    control = lector.start()
+    lector.tab()
+    control.choose("read")
     control.tick()
-    control.choose("listen")
-    assert control.state.reading is not None and control.state.reading.status == "playing"
+    second = lector.tab(InitAnswer("Another page", ANSWER.sentences))
+    control.choose("read")
+    # The new page is started before the reading it replaces is closed.
+    assert lector.log == ["start", "start", "destroy", "output closed"]
+    assert control.state.title == "Another page"
+    # How the reading replaced ended isn't said.
+    assert control.state.message is None
     control.tick()
-    assert control.state.reading is not None and control.state.reading.status == "paused"
-    control.choose("listen")
+    assert second.highlighted == [0]
+    assert not lector.lock_is_free()
+    tick_until(control, lambda: reading_ended(control))
+    assert lector.lock_is_free()
+
+
+def test_an_error_leaving_the_page_replaced_is_written_out(lector: Lector) -> None:
+    control = lector.start()
+    lector.tab().destroy_failure = RuntimeError("leaving broke")
+    control.choose("read")
+    control.tick()
+    lector.tab(InitAnswer("Another page", ANSWER.sentences))
+    control.choose("read")
+    assert control.state.title == "Another page"
+    assert "RuntimeError: leaving broke" in lector.said.getvalue()
+
+
+def test_another_page_with_nothing_to_read_leaves_the_reading_as_it_was(lector: Lector) -> None:
+    control = lector.start()
+    first = lector.tab()
+    control.choose("read")
+    control.tick()
+    lector.tab(InitAnswer("Empty", ()))
+    control.choose("read")
+    assert lector.log == ["start", "start", "destroy"]
+    assert control.state.title == "The Quiet Orchard"
+    assert control.state.message == "Nothing to read on this page."
+    control.tick()
+    assert first.highlighted == [0, 0]
+
+
+def test_another_page_whose_page_script_fails_leaves_the_reading_as_it_was(
+    lector: Lector,
+) -> None:
+    control = lector.start()
+    lector.tab()
+    control.choose("read")
     control.tick()
-    assert control.state.reading is not None and control.state.reading.status == "playing"
+    lector.tab().start_failure = SafariError("the page script didn't load")
+    control.choose("read")
+    assert lector.log == ["start", "start", "destroy"]
+    assert control.state.title == "The Quiet Orchard"
+    assert control.state.message == "the page script didn't load"
+
+
+def test_a_safari_problem_asking_what_is_in_front_leaves_the_reading_as_it_was(
+    lector: Lector,
+) -> None:
+    control = lector.start()
+    lector.tab().front_failure = SafariError("Safari has no window open.")
+    control.choose("read")
+    control.tick()
+    control.choose("read")
+    assert lector.log == ["start"]
+    assert status(control) == "playing"
+    assert control.state.message == "Safari has no window open."
+
+
+def test_a_safari_problem_finding_the_front_tab_leaves_the_reading_as_it_was(
+    lector: Lector,
+) -> None:
+    control = lector.start()
+    lector.tab()
+    control.choose("read")
+    control.tick()
+    lector.safari_failure = SafariError("Safari has no window open.")
+    control.choose("read")
+    assert lector.log == ["start"]
+    assert control.state.title == "The Quiet Orchard"
+    assert control.state.message == "Safari has no window open."
+
+
+def test_read_page_in_front_of_another_page_replaces_a_reading_waiting_for_the_voice(
+    lector: Lector,
+) -> None:
+    control = lector.start(loaded=False)
+    lector.tab()
+    control.choose("read")
+    second = lector.tab(InitAnswer("Another page", ANSWER.sentences))
+    control.choose("read")
+    assert lector.log == ["start", "start", "destroy"]
+    assert control.state == State("loading", title="Another page")
+    assert not lector.lock_is_free()
+    lector.voice.ready.set()
+    tick_until(control, lambda: control.state.reading is not None)
+    control.tick()
+    assert second.highlighted == [0]
 
 
 def test_next_and_previous_sentence_move_the_reading(lector: Lector) -> None:
     control = lector.start()
     lector.tab()
-    control.choose("listen")
+    control.choose("read")
     control.tick()
     control.choose("next")
     control.tick()
@@ -206,7 +348,7 @@ def test_next_and_previous_sentence_move_the_reading(lector: Lector) -> None:
 def test_stop_reading_ends_the_reading_at_its_next_tick_and_closes_it(lector: Lector) -> None:
     control = lector.start()
     lector.tab()
-    control.choose("listen")
+    control.choose("read")
     control.tick()
     control.choose("stop")
     control.tick()
@@ -218,7 +360,7 @@ def test_stop_reading_ends_the_reading_at_its_next_tick_and_closes_it(lector: Le
 def test_stop_reading_while_waiting_for_the_voice_leaves_the_page_at_once(lector: Lector) -> None:
     control = lector.start(loaded=False)
     lector.tab()
-    control.choose("listen")
+    control.choose("read")
     control.choose("stop")
     assert control.state == State("loading", message="Stopped.")
     assert lector.log == ["start", "destroy"]
@@ -254,7 +396,7 @@ def test_read_instead_with_nothing_reading_reads_the_front_tab(lector: Lector) -
 def test_a_page_with_nothing_to_read_is_left_and_said(lector: Lector) -> None:
     control = lector.start()
     lector.tab(InitAnswer("Empty", ()))
-    control.choose("listen")
+    control.choose("read")
     assert control.state == State("ready", message="Nothing to read on this page.")
     assert lector.log == ["start", "destroy"]
     assert lector.lock_is_free()
@@ -263,7 +405,7 @@ def test_a_page_with_nothing_to_read_is_left_and_said(lector: Lector) -> None:
 def test_a_safari_problem_is_said_and_nothing_is_read(lector: Lector) -> None:
     control = lector.start()
     lector.safari_failure = SafariError("Safari isn't running.")
-    control.choose("listen")
+    control.choose("read")
     assert control.state == State("ready", message="Safari isn't running.")
     assert lector.said.getvalue() == "Safari isn't running.\n"
 
@@ -271,7 +413,7 @@ def test_a_safari_problem_is_said_and_nothing_is_read(lector: Lector) -> None:
 def test_a_page_script_that_fails_is_said_and_the_page_left(lector: Lector) -> None:
     control = lector.start()
     lector.tab().start_failure = SafariError("the page script didn't load")
-    control.choose("listen")
+    control.choose("read")
     assert control.state == State("ready", message="the page script didn't load")
     assert lector.log == ["start", "destroy"]
     assert lector.lock_is_free()
@@ -283,7 +425,7 @@ def test_a_reading_while_lector_read_holds_the_lock_is_refused_before_the_page_i
     control = lector.start()
     lector.tab()
     with one_reading(lector.reading_lock):
-        control.choose("listen")
+        control.choose("read")
     assert control.state == State("ready", message="Lector is already reading a page.")
     assert lector.log == []
 
@@ -292,7 +434,7 @@ def test_a_voice_that_fails_to_load_is_said_and_a_waiting_reading_left(lector: L
     lector.voice.failure = KokoroNotDownloaded("Kokoro isn't fully downloaded.")
     control = lector.start(loaded=False)
     lector.tab()
-    control.choose("listen")
+    control.choose("read")
     lector.voice.ready.set()
     tick_until(control, lambda: control.state.voice == "failed")
     assert control.state == State("failed", message="Kokoro isn't fully downloaded.")
@@ -301,10 +443,26 @@ def test_a_voice_that_fails_to_load_is_said_and_a_waiting_reading_left(lector: L
     assert not control.busy
 
 
+def test_read_page_after_the_voice_failed_to_load_says_why_and_leaves_the_page(
+    lector: Lector,
+) -> None:
+    # The menu disables Read page then, but its shortcut still reaches `choose`.
+    lector.voice.failure = KokoroNotDownloaded("Kokoro isn't fully downloaded.")
+    control = lector.start(loaded=False)
+    lector.voice.ready.set()
+    tick_until(control, lambda: control.state.voice == "failed")
+    control.say("Something else.")
+    lector.tab()
+    control.choose("read")
+    assert control.state == State("failed", message="Kokoro isn't fully downloaded.")
+    assert lector.log == []
+    assert not control.busy
+
+
 def test_quit_closes_a_reading_in_order_at_once(lector: Lector) -> None:
     control = lector.start()
     lector.tab()
-    control.choose("listen")
+    control.choose("read")
     control.tick()
     control.quit()
     assert lector.log == ["start", "destroy", "output closed"]
@@ -317,7 +475,7 @@ def test_quit_does_not_wait_for_the_sentence_being_made(lector: Lector) -> None:
     lector.voice.synth = stuck
     control = lector.start()
     lector.tab()
-    control.choose("listen")
+    control.choose("read")
     control.tick()
     assert stuck.started.wait(5), "no sentence was started"
     began = time.monotonic()
@@ -333,7 +491,7 @@ def test_quit_does_not_wait_for_the_sentence_being_made(lector: Lector) -> None:
 def test_each_reading_logs_the_audio_output_it_opens(lector: Lector) -> None:
     control = lector.start()
     lector.tab()
-    control.choose("listen")
+    control.choose("read")
     control.tick()
     assert lector.said.getvalue() == "Audio output: Test Speakers\n"
 
@@ -341,7 +499,7 @@ def test_each_reading_logs_the_audio_output_it_opens(lector: Lector) -> None:
 def test_an_error_the_reading_did_not_expect_is_said_and_written_out(lector: Lector) -> None:
     control = lector.start()
     lector.tab().failure = RuntimeError("the page broke")
-    control.choose("listen")
+    control.choose("read")
     control.tick()
     assert control.state == State("ready", message="Reading failed: the page broke")
     assert "RuntimeError: the page broke" in lector.said.getvalue()
@@ -351,7 +509,7 @@ def test_an_error_the_reading_did_not_expect_is_said_and_written_out(lector: Lec
 def test_a_speed_changed_on_the_page_during_a_reading_is_saved(lector: Lector) -> None:
     control = lector.start()
     lector.tab().press({"cmd": "speed", "delta": 0.05})
-    control.choose("listen")
+    control.choose("read")
     control.tick()
     assert json.loads(lector.settings_file.read_text())["speed"] == 1.05
 
@@ -366,12 +524,12 @@ def test_what_the_saved_settings_get_wrong_is_said(lector: Lector) -> None:
 def test_the_last_message_stays_until_the_next_reading_starts(lector: Lector) -> None:
     control = lector.start()
     lector.tab(InitAnswer("Empty", ()))
-    control.choose("listen")
+    control.choose("read")
     assert control.state.message == "Nothing to read on this page."
     control.choose("next")
     assert control.state.message == "Nothing to read on this page."
     lector.tab()
-    control.choose("listen")
+    control.choose("read")
     assert control.state.message is None
 
 
@@ -387,6 +545,6 @@ def test_a_message_from_elsewhere_in_the_app_is_the_menu_s_line_and_is_logged(
 def test_saying_nothing_leaves_the_last_message(lector: Lector) -> None:
     control = lector.start()
     lector.tab(InitAnswer("Empty", ()))
-    control.choose("listen")
+    control.choose("read")
     control.say()
     assert control.state.message == "Nothing to read on this page."
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest tests/app/test_control.py`
Expected: 29 failed, 7 passed. `choose("read")` matches no case yet, so no reading starts: the failures are assertions on the log, the title or the message (`message: None != 'Reading failed: the page broke'`, say), not errors from the fakes.

- [x] **Step 4: Add the two choices** in `src/lector/app/menu.py` (one region: an Edit).

```diff
@@ -12,7 +12,7 @@ from typing import Literal
 from lector.core.session import Reading
 
 # What choosing a menu item asks the app to do.
-type Choice = Literal["listen", "stop", "next", "previous", "instead", "quit"]
+type Choice = Literal["listen", "read", "pause", "stop", "next", "previous", "instead", "quit"]
 # Whether Kokoro is still loading, loaded, or failed to load.
 type Voice = Literal["loading", "ready", "failed"]
 type Modifier = Literal["control", "option", "shift", "command"]
```

- [x] **Step 5: Implement** in `src/lector/app/control.py` (seven regions: one whole-file Write). `_read` decides what Read page does; `_start` gains `replacing` and the failed-voice guard; `_close_now` is Quit's close, shared.

```diff
@@ -40,6 +40,7 @@ from lector.safari.contract import ContractError, InitAnswer
 # What the reading's commands in the menu ask of a reading that has started.
 _COMMANDS: dict[Choice, Command] = {
     "listen": Toggle(),
+    "pause": Toggle(),
     "next": NextSentence(),
     "previous": PreviousSentence(),
 }
@@ -50,6 +51,10 @@ class Tab(Page, Protocol):
         """Put the page script in the tab, and find the page's title and sentences."""
         ...
 
+    def in_front(self) -> bool:
+        """Whether the tab's page is in the current tab of Safari's front window."""
+        ...
+
 
 @dataclass
 class _Reading:
@@ -120,7 +125,9 @@ class Control:
             case "listen" if current is None:
                 if (tab := self._front()) is not None:
                     self._start(tab)
-            case "listen" | "next" | "previous":
+            case "read":
+                self._read(current)
+            case "listen" | "pause" | "next" | "previous":
                 if current is not None and current.opened is not None:
                     current.opened.give(_COMMANDS[choice])
             case "stop":
@@ -164,16 +171,8 @@ class Control:
     def quit(self) -> None:
         """End any reading and close what it opened, at once, before the app stops."""
         self._instead = None
-        current = self._current
-        if current is None:
-            return
-        if current.opened is not None:
-            # The process is about to exit, so the sentence being made isn't waited for.
-            current.opened.abandon()
-            current.opened.interrupt()
-            # The tick that ends a reading closes what it opened.
-            current.opened.tick()
-        self._close(current)
+        if self._current is not None:
+            self._close_now(self._current, abandon=True)
 
     def _load(self, load_voice: Callable[[str], Synth], voice: str) -> None:
         try:
@@ -193,17 +192,42 @@ class Control:
             self.say(str(error))
             return None
 
-    def _start(self, tab: Tab) -> None:
+    def _read(self, current: _Reading | None) -> None:
+        """Read the front tab: with nothing reading, start it; with its page in front, pause
+        or resume the reading; with another page in front, read that page in its place, if
+        it has something to read. A Safari problem leaves the reading as it was."""
+        if current is None:
+            if (tab := self._front()) is not None:
+                self._start(tab)
+            return
+        try:
+            in_front = current.tab.in_front()
+        except SafariError as error:
+            self.say(str(error))
+            return
+        if in_front:
+            # A reading still waiting for the voice has nothing to pause yet.
+            if current.opened is not None:
+                current.opened.give(Toggle())
+        elif (tab := self._front()) is not None:
+            self._start(tab, replacing=current)
+
+    def _start(self, tab: Tab, replacing: _Reading | None = None) -> None:
         """Put the page script in the tab and find its sentences, now, then read them once
-        the voice has loaded."""
+        the voice has loaded. A reading it replaces is closed only once the tab is known to
+        have something to read."""
+        if self._voice_state() == "failed":
+            self.say(str(self._voice.exception()))
+            return
         # The last message stays until the next reading starts.
         self.message = None
         held = ExitStack()
-        try:
-            held.enter_context(one_reading(self._reading_lock))
-        except AlreadyReading as error:
-            self.say(str(error))
-            return
+        if replacing is None:
+            try:
+                held.enter_context(one_reading(self._reading_lock))
+            except AlreadyReading as error:
+                self.say(str(error))
+                return
         loaded = load(self._settings_file)
         self.say(*loaded.problems)
         try:
@@ -219,6 +243,11 @@ class Control:
             held.close()
             self.say("Nothing to read on this page.")
             return
+        if replacing is not None:
+            # The reading lock passes from the reading replaced, so `lector read` can't take
+            # it between the two.
+            held = replacing.held.pop_all()
+            self._close_now(replacing)
         remember = Remember(self._settings_file, loaded.settings)
         self._current = _Reading(
             tab, answer.title, answer.sentences, loaded.settings, remember, held
@@ -249,6 +278,20 @@ class Control:
         else:
             self._close(current, "Stopped.")
 
+    def _close_now(self, current: _Reading, *, abandon: bool = False) -> None:
+        """End the reading and close what it opened now, rather than at the next tick, without
+        saying how it ended. With `abandon`, as the app quits, the sentence being made isn't
+        waited for."""
+        if current.opened is not None:
+            if abandon:
+                current.opened.abandon()
+            current.opened.interrupt()
+            # The tick that ends a reading closes what it opened.
+            current.opened.tick()
+            if (error := current.opened.error) is not None:
+                self._trace(error)
+        self._close(current)
+
     def _close(self, current: _Reading, said: str | None = None) -> None:
         """Let go of a reading that has ended, or never opened: leave its page if it never
         opened (an opened one leaves its own), let go of the lock, say how it ended, and
```

- [x] **Step 6: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 765 passed and 16 expected failures; ruff clean; 93 files already formatted; basedpyright 0 errors; tsc clean; Biome checked 17 files.

- [x] **Step 7: Commit (owner)** — `Read page starts, pauses or replaces a reading by the front tab, checking a new page first, and Pause / Resume only pauses`

## Task 3: The menu and the chords switch to the new commands

The menu shows Read page, Pause / Resume, Stop reading, Next sentence and Previous sentence, each with its chord; the five chords are held as hot keys; Listen, Read front tab instead and ⌃⌥⌘L are gone, along with `Control`'s `_instead`. After this task the app behaves as spec §5.3 says.

- [x] **Step 1: Write the failing tests** in `tests/app/test_menu.py` (three regions: one whole-file Write).

```diff
@@ -39,15 +39,15 @@ def enabled(entries: tuple[Entry, ...]) -> set[Choice]:
     return {entry.choice for entry in entries if isinstance(entry, Item) and entry.enabled}
 
 
-def test_with_nothing_reading_the_menu_offers_to_listen_and_quit() -> None:
+def test_with_nothing_reading_the_menu_offers_to_read_the_page_and_quit() -> None:
     assert menu(State("ready")) == (
         Line("Not reading"),
         Separator(),
-        Item("Listen to front Safari tab", "listen", chord=SHORTCUTS["listen"]),
-        Item("Stop reading", "stop", enabled=False),
-        Item("Next sentence", "next", enabled=False),
-        Item("Previous sentence", "previous", enabled=False),
-        Item("Read front tab instead", "instead", chord=SHORTCUTS["instead"]),
+        Item("Read page", "read", chord=SHORTCUTS["read"]),
+        Item("Pause", "pause", enabled=False, chord=SHORTCUTS["pause"]),
+        Item("Stop reading", "stop", enabled=False, chord=SHORTCUTS["stop"]),
+        Item("Next sentence", "next", enabled=False, chord=SHORTCUTS["next"]),
+        Item("Previous sentence", "previous", enabled=False, chord=SHORTCUTS["previous"]),
         Separator(),
         Item("Quit Lector", "quit"),
     )
@@ -56,26 +56,26 @@ def test_with_nothing_reading_the_menu_offers_to_listen_and_quit() -> None:
 def test_while_the_voice_loads_the_menu_says_so_and_a_reading_can_still_be_asked_for() -> None:
     entries = menu(State("loading"))
     assert lines(entries) == ["Not reading", "Loading the voice…"]
-    assert enabled(entries) == {"listen", "instead", "quit"}
+    assert enabled(entries) == {"read", "quit"}
 
 
 def test_a_reading_waiting_for_the_voice_can_be_stopped_or_replaced() -> None:
     entries = menu(State("loading", title=TITLE))
     assert lines(entries) == [TITLE, "Loading the voice…"]
-    assert enabled(entries) == {"stop", "instead", "quit"}
+    assert enabled(entries) == {"read", "stop", "quit"}
 
 
 def test_a_reading_shows_its_title_and_where_it_is() -> None:
     entries = menu(State("ready", title=TITLE, reading=playing()))
     assert lines(entries) == [TITLE, "Sentence 12 of 307 · 1.10× · af_heart"]
-    assert item(entries, "listen") == Item("Pause", "listen", chord=SHORTCUTS["listen"])
-    assert enabled(entries) == {"listen", "stop", "next", "previous", "instead", "quit"}
+    assert item(entries, "pause") == Item("Pause", "pause", chord=SHORTCUTS["pause"])
+    assert enabled(entries) == {"read", "pause", "stop", "next", "previous", "quit"}
 
 
 def test_a_paused_reading_says_so_and_offers_to_resume() -> None:
     entries = menu(State("ready", title=TITLE, reading=replace(playing(), status="paused")))
     assert lines(entries)[1] == "Sentence 12 of 307 · 1.10× · af_heart · paused"
-    assert item(entries, "listen") == Item("Resume", "listen", chord=SHORTCUTS["listen"])
+    assert item(entries, "pause") == Item("Resume", "pause", chord=SHORTCUTS["pause"])
 
 
 def test_the_shortcuts_are_shown_beside_the_items_they_choose_whatever_their_titles() -> None:
@@ -87,11 +87,18 @@ def test_the_shortcuts_are_shown_beside_the_items_they_choose_whatever_their_tit
         entries = menu(state)
         chords = {entry.choice: entry.chord for entry in entries if isinstance(entry, Item)}
         assert {choice: chord.label for choice, chord in chords.items() if chord} == {
-            "listen": "⌃⌥L",
-            "instead": "⌃⌥⌘L",
+            "read": "⌃⌥L",
+            "pause": "⌃⌥P",
+            "stop": "⌃⌥S",
+            "next": "⌃⌥]",
+            "previous": "⌃⌥[",
         }
 
 
+def test_no_two_shortcuts_are_alike() -> None:
+    assert len(set(SHORTCUTS.values())) == len(SHORTCUTS)
+
+
 def test_a_chord_is_labelled_with_its_modifiers_in_apple_s_order() -> None:
     chord = Chord("l", frozenset({"command", "shift", "option", "control"}))
     assert chord.label == "⌃⌥⇧⌘L"
```

- [x] **Step 2:** in `tests/app/test_shortcuts.py` (three regions: one whole-file Write). The hot key numbered one past the last chord is the one no chord holds, now that there are five.

```diff
@@ -12,6 +12,7 @@ from lector.app.shortcuts import (
     EVENT_CLASS_KEYBOARD,
     EVENT_HOTKEY_PRESSED,
     EVENT_NOT_HANDLED,
+    KEY_CODES,
     PARAM_DIRECT_OBJECT,
     SIGNATURE,
     TYPE_HOTKEY_ID,
@@ -57,14 +58,20 @@ def test_a_press_makes_the_choice_of_its_chord() -> None:
     with Shortcuts(SHORTCUTS, pressed.append):
         assert press(2) == 0
         assert press(1) == 0
-    assert pressed == ["instead", "listen"]
+    assert pressed == ["pause", "read"]
+
+
+def test_every_shortcut_s_key_has_its_key_code() -> None:
+    # Carbon's codes for the keys' places on a US keyboard, from Events.h.
+    keys = {chord.key: KEY_CODES[chord.key] for chord in SHORTCUTS.values()}
+    assert keys == {"l": 0x25, "p": 0x23, "s": 0x01, "]": 0x1E, "[": 0x21}
 
 
 def test_a_press_of_a_hot_key_that_is_not_lector_s_is_left_alone() -> None:
     pressed: list[Choice] = []
     with Shortcuts(SHORTCUTS, pressed.append):
         assert press(1, signature=fourcc("Othr")) == EVENT_NOT_HANDLED
-        assert press(3) == EVENT_NOT_HANDLED
+        assert press(len(SHORTCUTS) + 1) == EVENT_NOT_HANDLED
     assert pressed == []
 
 
@@ -86,18 +93,18 @@ def test_a_press_that_fails_is_printed_and_still_taken(capsys: pytest.CaptureFix
 
 
 def test_a_chord_held_is_refused_to_a_second_holder_in_the_same_process() -> None:
-    with Shortcuts({"listen": UNUSED}, lambda _: None) as first:
+    with Shortcuts({"read": UNUSED}, lambda _: None) as first:
         assert first.hold() == ()
         # Holding again what is held already registers nothing more.
         assert first.hold() == ()
-        with Shortcuts({"listen": UNUSED}, lambda _: None) as second:
+        with Shortcuts({"read": UNUSED}, lambda _: None) as second:
             assert second.hold() == ("Couldn't set up the shortcut ⌃⌥⇧⌘L (error -9878).",)
 
 
 def test_a_chord_let_go_can_be_held_again() -> None:
-    with Shortcuts({"listen": UNUSED}, lambda _: None) as first:
+    with Shortcuts({"read": UNUSED}, lambda _: None) as first:
         assert first.hold() == ()
         first.let_go()
-        with Shortcuts({"listen": UNUSED}, lambda _: None) as second:
+        with Shortcuts({"read": UNUSED}, lambda _: None) as second:
             assert second.hold() == ()
         assert first.hold() == ()
```

- [x] **Step 3:** in `tests/app/test_status_menu.py` (many regions: one whole-file Write). `key_down` takes the key, what it types and its code, so the open-menu test can press ⌃⌥] as well as ⌃⌥L.

```diff
@@ -14,7 +14,6 @@ import pytest
 from AppKit import (
     NSApplication,
     NSEvent,
-    NSEventModifierFlagCommand,
     NSEventModifierFlagControl,
     NSEventModifierFlagOption,
     NSEventTypeKeyDown,
@@ -32,7 +31,7 @@ from lector.core.engine import FakeSynth
 ENTRIES = (
     Line("Not reading"),
     Separator(),
-    Item("Listen to front Safari tab", "listen"),
+    Item("Read page", "read"),
     Item("Stop reading", "stop", enabled=False),
 )
 
@@ -62,7 +61,7 @@ def test_the_menu_shows_its_lines_items_and_separators() -> None:
     assert shown(nsmenu) == [
         ("Not reading", False, None),
         ("-", False, None),
-        ("Listen to front Safari tab", True, "listen"),
+        ("Read page", True, "read"),
         ("Stop reading", False, "stop"),
     ]
 
@@ -75,7 +74,7 @@ def test_an_item_chosen_hands_its_choice_on() -> None:
     target = chooser(chosen.append)
     draw(nsmenu, ENTRIES, target)
     nsmenu.performActionForItemAtIndex_(2)
-    assert chosen == ["listen"]
+    assert chosen == ["read"]
 
 
 def test_a_menu_redrawn_with_the_same_shape_changes_its_items_where_they_stand() -> None:
@@ -89,14 +88,14 @@ def test_a_menu_redrawn_with_the_same_shape_changes_its_items_where_they_stand()
         (
             Line("The Quiet Orchard"),
             Separator(),
-            Item("Pause", "listen"),
+            Item("Pause", "pause"),
             Item("Stop reading", "stop"),
         ),
         target,
     )
     assert list(nsmenu.itemArray()) == before
     assert shown(nsmenu)[0] == ("The Quiet Orchard", False, None)
-    assert shown(nsmenu)[2:] == [("Pause", True, "listen"), ("Stop reading", True, "stop")]
+    assert shown(nsmenu)[2:] == [("Pause", True, "pause"), ("Stop reading", True, "stop")]
 
 
 def test_a_menu_redrawn_with_another_shape_is_made_again() -> None:
@@ -109,17 +108,18 @@ def test_a_menu_redrawn_with_another_shape_is_made_again() -> None:
 
 
 CHORDS = (
-    Item("Listen to front Safari tab", "listen", chord=SHORTCUTS["listen"]),
-    Item("Read front tab instead", "instead", chord=SHORTCUTS["instead"]),
+    Item("Read page", "read", chord=SHORTCUTS["read"]),
+    Item("Next sentence", "next", chord=SHORTCUTS["next"]),
     Item("Quit Lector", "quit"),
 )
 CONTROL_OPTION = NSEventModifierFlagControl | NSEventModifierFlagOption
 
 
-def key_down(modifiers: int) -> object:
-    """L pressed with the modifiers, as AppKit reports it."""
+def key_down(key: str, typed: str, code: int, modifiers: int) -> object:
+    """A key pressed with the modifiers, as AppKit reports it: `typed` is what it types with
+    them, on a US keyboard."""
     return NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(  # noqa: E501
-        NSEventTypeKeyDown, NSPoint(0, 0), modifiers, 0, 0, None, "¬", "l", False, 0x25
+        NSEventTypeKeyDown, NSPoint(0, 0), modifiers, 0, 0, None, typed, key, False, code
     )
 
 
@@ -130,7 +130,7 @@ def test_an_item_shows_its_chord_beside_it() -> None:
         (item.keyEquivalent(), item.keyEquivalentModifierMask()) for item in nsmenu.itemArray()
     ] == [
         ("l", CONTROL_OPTION),
-        ("l", CONTROL_OPTION | NSEventModifierFlagCommand),
+        ("]", CONTROL_OPTION),
         ("", 0),
     ]
 
@@ -141,10 +141,10 @@ def test_a_chord_the_open_menu_is_given_chooses_the_item_showing_it() -> None:
     nsmenu = NSMenu.alloc().init()
     target = chooser(chosen.append)
     draw(nsmenu, CHORDS, target)
-    assert nsmenu.performKeyEquivalent_(key_down(CONTROL_OPTION | NSEventModifierFlagCommand))
-    assert nsmenu.performKeyEquivalent_(key_down(CONTROL_OPTION))
-    assert not nsmenu.performKeyEquivalent_(key_down(NSEventModifierFlagControl))
-    assert chosen == ["instead", "listen"]
+    assert nsmenu.performKeyEquivalent_(key_down("]", "‘", 0x1E, CONTROL_OPTION))
+    assert nsmenu.performKeyEquivalent_(key_down("l", "¬", 0x25, CONTROL_OPTION))
+    assert not nsmenu.performKeyEquivalent_(key_down("l", "l", 0x25, NSEventModifierFlagControl))
+    assert chosen == ["next", "read"]
 
 
 class StandIn:
@@ -241,7 +241,7 @@ def shortcuts() -> FakeShortcuts:
 def test_quit_closes_the_reading_and_stops_the_app(tmp_path: Path) -> None:
     log: list[str] = []
     control = paused_reading(tmp_path, log)
-    choose_later("listen", 0.1)
+    choose_later("read", 0.1)
     choose_later("quit", 0.3)
     started = time.monotonic()
     run_app(control, StandIn, FakeShortcuts)
@@ -255,7 +255,7 @@ def test_quit_closes_the_reading_and_stops_the_app(tmp_path: Path) -> None:
 def test_a_kill_quits_as_quit_does_and_leaves_python_s_signal_handlers(tmp_path: Path) -> None:
     log: list[str] = []
     control = paused_reading(tmp_path, log)
-    choose_later("listen", 0.1)
+    choose_later("read", 0.1)
     threading.Timer(0.3, os.kill, (os.getpid(), signal.SIGTERM)).start()
     run_app(control, StandIn, FakeShortcuts)
     assert log == ["start", "destroy", "output closed"]
@@ -276,7 +276,7 @@ def test_the_app_holds_the_global_shortcuts_until_it_quits(tmp_path: Path) -> No
 def test_a_shortcut_pressed_acts_as_its_item_chosen_does(tmp_path: Path) -> None:
     log: list[str] = []
     control = paused_reading(tmp_path, log)
-    later(lambda: shortcuts().press("listen"), 0.1)
+    later(lambda: shortcuts().press("read"), 0.1)
     later(lambda: stand_in().choose("quit"), 0.3)
     run_app(control, StandIn, FakeShortcuts)
     assert log == ["start", "destroy", "output closed"]
@@ -294,7 +294,7 @@ def test_the_shortcuts_let_go_while_the_menu_is_open(tmp_path: Path) -> None:
 
 
 def test_a_shortcut_that_cannot_be_held_is_the_menu_s_message(tmp_path: Path) -> None:
-    FakeShortcuts.refused = ("listen",)
+    FakeShortcuts.refused = ("read",)
     control = paused_reading(tmp_path, [])
     choose_later("quit", 0.1)
     run_app(control, StandIn, FakeShortcuts)
```

- [x] **Step 4:** in `tests/app/test_control.py` (one region: an Edit), delete the two Read front tab instead tests.

```diff
@@ -367,32 +367,6 @@ def test_stop_reading_while_waiting_for_the_voice_leaves_the_page_at_once(lector
     assert lector.lock_is_free()
 
 
-def test_read_instead_reads_the_tab_in_front_when_chosen_once_the_reading_has_closed(
-    lector: Lector,
-) -> None:
-    control = lector.start()
-    lector.tab()
-    control.choose("listen")
-    control.tick()
-    second = lector.tab(InitAnswer("Another page", ANSWER.sentences))
-    control.choose("instead")
-    assert lector.tabs == []
-    assert lector.log == ["start"]
-    control.tick()
-    assert lector.log == ["start", "destroy", "output closed", "start"]
-    assert control.state.title == "Another page"
-    tick_until(control, lambda: control.state.reading is not None)
-    control.tick()
-    assert second.highlighted == [0]
-
-
-def test_read_instead_with_nothing_reading_reads_the_front_tab(lector: Lector) -> None:
-    control = lector.start()
-    lector.tab()
-    control.choose("instead")
-    assert control.state.title == "The Quiet Orchard"
-
-
 def test_a_page_with_nothing_to_read_is_left_and_said(lector: Lector) -> None:
     control = lector.start()
     lector.tab(InitAnswer("Empty", ()))
```

- [x] **Step 5: Run them and watch them fail**

Run: `uv run pytest tests/app`
Expected: 2 errors during collection: `tests/app/test_shortcuts.py`, `ImportError: cannot import name 'KEY_CODES'`, and `tests/app/test_status_menu.py`, `KeyError: 'read'`. Then `uv run pytest tests/app/test_menu.py tests/app/test_control.py`: 6 failed, 41 passed, the menu's tests (`test_no_two_shortcuts_are_alike` passes already, with two chords).

- [x] **Step 6: Implement** in `src/lector/app/menu.py` (four regions: one whole-file Write).

```diff
@@ -12,7 +12,7 @@ from typing import Literal
 from lector.core.session import Reading
 
 # What choosing a menu item asks the app to do.
-type Choice = Literal["listen", "read", "pause", "stop", "next", "previous", "instead", "quit"]
+type Choice = Literal["read", "pause", "stop", "next", "previous", "quit"]
 # Whether Kokoro is still loading, loaded, or failed to load.
 type Voice = Literal["loading", "ready", "failed"]
 type Modifier = Literal["control", "option", "shift", "command"]
@@ -50,10 +50,15 @@ class Chord:
         return "".join(symbols) + self.key.upper()
 
 
+_CONTROL_OPTION: frozenset[Modifier] = frozenset({"control", "option"})
+
 # The global shortcuts, built in until they can be changed, and what each chooses.
 SHORTCUTS: dict[Choice, Chord] = {
-    "listen": Chord("l", frozenset({"control", "option"})),
-    "instead": Chord("l", frozenset({"control", "option", "command"})),
+    "read": Chord("l", _CONTROL_OPTION),
+    "pause": Chord("p", _CONTROL_OPTION),
+    "stop": Chord("s", _CONTROL_OPTION),
+    "next": Chord("]", _CONTROL_OPTION),
+    "previous": Chord("[", _CONTROL_OPTION),
 }
 
 
@@ -85,7 +90,6 @@ type Entry = Line | Item | Separator
 
 def menu(state: State) -> tuple[Entry, ...]:
     reading = state.reading
-    waiting = state.title is not None and reading is None
     lines = [Line(_short(_title(state.title)))]
     if reading is not None:
         lines.append(Line(_short(_capitalized(status_line(reading)))))
@@ -93,22 +97,18 @@ def menu(state: State) -> tuple[Entry, ...]:
         lines.append(Line("Loading the voice…"))
     if state.message is not None:
         lines.append(Line(_short(state.message)))
-    can_start = state.voice != "failed"
-    chord = SHORTCUTS["listen"]
-    if reading is None:
-        listen = Item("Listen to front Safari tab", "listen", can_start and not waiting, chord)
-    elif reading.status == "paused":
-        listen = Item("Resume", "listen", chord=chord)
+    if reading is not None and reading.status == "paused":
+        pause = Item("Resume", "pause", chord=SHORTCUTS["pause"])
     else:
-        listen = Item("Pause", "listen", chord=chord)
+        pause = Item("Pause", "pause", reading is not None, SHORTCUTS["pause"])
     return (
         *lines,
         Separator(),
-        listen,
-        Item("Stop reading", "stop", state.title is not None),
-        Item("Next sentence", "next", reading is not None),
-        Item("Previous sentence", "previous", reading is not None),
-        Item("Read front tab instead", "instead", can_start, SHORTCUTS["instead"]),
+        Item("Read page", "read", state.voice != "failed", SHORTCUTS["read"]),
+        pause,
+        Item("Stop reading", "stop", state.title is not None, SHORTCUTS["stop"]),
+        Item("Next sentence", "next", reading is not None, SHORTCUTS["next"]),
+        Item("Previous sentence", "previous", reading is not None, SHORTCUTS["previous"]),
         Separator(),
         Item("Quit Lector", "quit"),
     )
```

- [x] **Step 7:** in `src/lector/app/shortcuts.py` (two regions: one whole-file Write).

```diff
@@ -22,7 +22,8 @@ def fourcc(text: str) -> int:
 
 
 # From Carbon's headers: Events.h for the keys and modifiers, CarbonEvents.h for the rest.
-_KEY_CODES = {"l": 0x25}
+# A key code is the key's place on a US keyboard, whatever the layout types there.
+KEY_CODES = {"l": 0x25, "p": 0x23, "s": 0x01, "]": 0x1E, "[": 0x21}
 _MODIFIERS: dict[Modifier, int] = {
     "command": 1 << 8,
     "shift": 1 << 9,
@@ -114,7 +115,7 @@ class Shortcuts:
                 continue
             ref = c_void_p()
             status = _carbon.RegisterEventHotKey(
-                _KEY_CODES[chord.key],
+                KEY_CODES[chord.key],
                 sum(_MODIFIERS[modifier] for modifier in chord.modifiers),
                 EventHotKeyID(SIGNATURE, number),
                 _carbon.GetEventDispatcherTarget(),
```

- [x] **Step 8:** in `src/lector/app/control.py` (five regions: one whole-file Write), delete Listen, Read front tab instead and `_instead`.

```diff
@@ -39,7 +39,6 @@ from lector.safari.contract import ContractError, InitAnswer
 
 # What the reading's commands in the menu ask of a reading that has started.
 _COMMANDS: dict[Choice, Command] = {
-    "listen": Toggle(),
     "pause": Toggle(),
     "next": NextSentence(),
     "previous": PreviousSentence(),
@@ -92,8 +91,6 @@ class Control:
         self._describe_output = describe_output
         self._log = log
         self._current: _Reading | None = None
-        # A tab to read once the reading being ended has closed.
-        self._instead: Tab | None = None
         self.message: str | None = None
         loaded = load(settings_file)
         self.say(*loaded.problems)
@@ -122,26 +119,14 @@ class Control:
         """Act on a choice from the menu."""
         current = self._current
         match choice:
-            case "listen" if current is None:
-                if (tab := self._front()) is not None:
-                    self._start(tab)
             case "read":
                 self._read(current)
-            case "listen" | "pause" | "next" | "previous":
+            case "pause" | "next" | "previous":
                 if current is not None and current.opened is not None:
                     current.opened.give(_COMMANDS[choice])
             case "stop":
                 if current is not None:
                     self._end(current)
-            case "instead":
-                # The tab is the one in front now, though it is read once the reading
-                # being ended has closed.
-                if (tab := self._front()) is not None:
-                    if current is None:
-                        self._start(tab)
-                    else:
-                        self._instead = tab
-                        self._end(current)
             case "quit":
                 self.quit()
 
@@ -170,7 +155,6 @@ class Control:
 
     def quit(self) -> None:
         """End any reading and close what it opened, at once, before the app stops."""
-        self._instead = None
         if self._current is not None:
             self._close_now(self._current, abandon=True)
 
@@ -294,16 +278,12 @@ class Control:
 
     def _close(self, current: _Reading, said: str | None = None) -> None:
         """Let go of a reading that has ended, or never opened: leave its page if it never
-        opened (an opened one leaves its own), let go of the lock, say how it ended, and
-        start the reading asked for instead."""
+        opened (an opened one leaves its own), let go of the lock, and say how it ended."""
         if current.opened is None:
             self._leave(current.tab)
         current.held.close()
         self._current = None
         self.say(*(text for text in (said, current.remember.problem) if text is not None))
-        if self._instead is not None:
-            tab, self._instead = self._instead, None
-            self._start(tab)
 
     def _leave(self, tab: Tab) -> None:
         try:
```

- [x] **Step 9: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 765 passed and 16 expected failures; ruff clean; 93 files already formatted; basedpyright 0 errors; tsc clean; Biome checked 17 files.

- [x] **Step 10: Commit (owner)** — `Show and hold the new commands' chords: ⌃⌥L Read page, ⌃⌥P Pause, ⌃⌥S Stop reading, ⌃⌥] and ⌃⌥[ next and previous`

## Task 4: The README, and the owner's walk

The README describes the new commands (the agent's doc, committed by the agent). Then the owner walks every command in their Safari, from its chord and its menu item, with other apps in front and with the menu open.

- [x] **Step 1: Amend the README (agent, committed)**: the "Never lose your place" bullet, and the `lector app` paragraph's commands and shortcuts, for spec §5.3.

- [x] **Step 2: The owner's walk.** Quit any running `lector app` first. The agent lists these steps in the chat turn:

1. Run `uv run lector app`, wait for the voice to load, and open Lector's menu. **Expect:** Read page ⌃⌥L; Pause ⌃⌥P, Stop reading ⌃⌥S, Next sentence ⌃⌥] and Previous sentence ⌃⌥[, all greyed; Quit Lector. Nothing shows ⌃⌥⌘L.
2. Bring an article (A) to the front in Safari and press ⌃⌥L. **Expect:** A reads from its first sentence.
3. With A still in front, press ⌃⌥L, then again. **Expect:** it pauses, then resumes where it was.
4. Switch to a terminal or editor, leaving A as Safari's front tab, and press ⌃⌥R, then again. **Expect:** pauses, then resumes. Then press ⌃⌥L from there. **Expect:** pauses too, since A is still Safari's front tab; press ⌃⌥R to resume.
5. Press ⌃⌥] twice. **Expect:** skips two sentences. Press ⌃⌥[ twice quickly. **Expect:** back two (the first press restarts the sentence). Wait a few seconds into a sentence and press ⌃⌥[ once. **Expect:** that sentence restarts.
6. Open another article (B) in a new tab, in front, and press ⌃⌥L. **Expect:** A stops and its highlight goes; B reads from its first sentence; the menu shows B's title and no message.
7. Open a page with nothing to read in a new tab (`about:blank`) and press ⌃⌥L. **Expect:** B keeps reading; the menu's message line says why nothing was read. **Judge:** is that message clear?
8. Go back to B's tab. Open Lector's menu and press ⌃⌥R. **Expect:** the menu closes and B pauses. Open it again and press ⌃⌥R. **Expect:** closes and resumes. Open it again and press ⌃⌥S. **Expect:** closes and B stops; the menu says "Stopped." with Pause, Stop and the sentence items greyed.
9. Press ⌃⌥R and ⌃⌥S with nothing reading. **Expect:** nothing happens.
10. From the menu, click Read page with B in front, then Pause, Resume, Next sentence, Previous sentence and Stop reading. **Expect:** each does what its chord did.
11. Quit Lector from its menu.

- [x] **Step 3: Record the walk's findings** (agent): anything that went other than expected becomes an added task here, test first, or is homed with the owner's agreement.

## Task 4b: Pause / Resume moves to ⌃⌥R (added after the walk)

The owner's walk (2026-12-21) found that with Lector's menu open, ⌃⌥P didn't pause: it moved the menu's highlight to the first line. The probe (`prototypes/hotkey/menu_keys.py`, committed with this task) showed ⌃⌥N does the same, moving it to the last line, while ⌃⌥L, K, J, R and U chose their items, so an open menu takes Control-P and Control-N as navigation before it matches a key equivalent (inferred from the pair, not measured). The owner chose to change the letter now and fix it properly with the shortcut recorder (roadmap, *Shortcut behaviour*). Pause / Resume becomes ⌃⌥R; the agent chose R, for Resume, from the letters the probe showed working, and the owner's apps are the check for a clash. The spec §5.3, the README, AGENTS.md and the roadmap are amended for it (agent, committed).

- [x] **Step 1: Write the failing tests** in `tests/app/test_menu.py` (two regions: one whole-file Write) and `tests/app/test_shortcuts.py` (one region: an Edit). The new test pins that no chord is P or N.

```diff
@@ -88,7 +88,7 @@ def test_the_shortcuts_are_shown_beside_the_items_they_choose_whatever_their_tit
         chords = {entry.choice: entry.chord for entry in entries if isinstance(entry, Item)}
         assert {choice: chord.label for choice, chord in chords.items() if chord} == {
             "read": "⌃⌥L",
-            "pause": "⌃⌥P",
+            "pause": "⌃⌥R",
             "stop": "⌃⌥S",
             "next": "⌃⌥]",
             "previous": "⌃⌥[",
@@ -99,6 +99,12 @@ def test_no_two_shortcuts_are_alike() -> None:
     assert len(set(SHORTCUTS.values())) == len(SHORTCUTS)
 
 
+def test_no_shortcut_is_a_key_an_open_menu_takes_as_navigation() -> None:
+    # Control-P and Control-N move an open menu's highlight, the Emacs-style previous and
+    # next line, before the menu tries a key equivalent (the owner's walk, 2026-12-21).
+    assert {chord.key for chord in SHORTCUTS.values()}.isdisjoint({"p", "n"})
+
+
 def test_a_chord_is_labelled_with_its_modifiers_in_apple_s_order() -> None:
     chord = Chord("l", frozenset({"command", "shift", "option", "control"}))
     assert chord.label == "⌃⌥⇧⌘L"
```

```diff
@@ -64,7 +64,7 @@ def test_a_press_makes_the_choice_of_its_chord() -> None:
 def test_every_shortcut_s_key_has_its_key_code() -> None:
     # Carbon's codes for the keys' places on a US keyboard, from Events.h.
     keys = {chord.key: KEY_CODES[chord.key] for chord in SHORTCUTS.values()}
-    assert keys == {"l": 0x25, "p": 0x23, "s": 0x01, "]": 0x1E, "[": 0x21}
+    assert keys == {"l": 0x25, "r": 0x0F, "s": 0x01, "]": 0x1E, "[": 0x21}
 
 
 def test_a_press_of_a_hot_key_that_is_not_lector_s_is_left_alone() -> None:
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_menu.py tests/app/test_shortcuts.py`
Expected: 3 failed, 18 passed: the labels (`{'pause': '⌃⌥P'} != {'pause': '⌃⌥R'}`), the key-code table (`'p'` against `'r'`) and the new test (`isdisjoint` false).

- [x] **Step 3: Implement** in `src/lector/app/menu.py` and `src/lector/app/shortcuts.py` (one region each: an Edit each). R's key code is Carbon's `kVK_ANSI_R`, `0x0F` (Events.h).

```diff
@@ -55,7 +55,7 @@ _CONTROL_OPTION: frozenset[Modifier] = frozenset({"control", "option"})
 # The global shortcuts, built in until they can be changed, and what each chooses.
 SHORTCUTS: dict[Choice, Chord] = {
     "read": Chord("l", _CONTROL_OPTION),
-    "pause": Chord("p", _CONTROL_OPTION),
+    "pause": Chord("r", _CONTROL_OPTION),
     "stop": Chord("s", _CONTROL_OPTION),
     "next": Chord("]", _CONTROL_OPTION),
     "previous": Chord("[", _CONTROL_OPTION),
```

```diff
@@ -23,7 +23,7 @@ def fourcc(text: str) -> int:
 
 # From Carbon's headers: Events.h for the keys and modifiers, CarbonEvents.h for the rest.
 # A key code is the key's place on a US keyboard, whatever the layout types there.
-KEY_CODES = {"l": 0x25, "p": 0x23, "s": 0x01, "]": 0x1E, "[": 0x21}
+KEY_CODES = {"l": 0x25, "r": 0x0F, "s": 0x01, "]": 0x1E, "[": 0x21}
 _MODIFIERS: dict[Modifier, int] = {
     "command": 1 << 8,
     "shift": 1 << 9,
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 766 passed and 16 expected failures; ruff clean; 93 files already formatted; basedpyright 0 errors; tsc clean; Biome checked 17 files. (A pause chord put back on N fails 2 tests.)

- [x] **Step 5: Commit (owner)** — `Move Pause / Resume to ⌃⌥R, since an open menu takes ⌃⌥P and ⌃⌥N as navigation`

- [x] **Step 6: The owner repeats walk steps 4 and 8 with ⌃⌥R** (Pause from another app, then every chord with the menu open), and the rest of the walk's steps stand.

## Task 5: Close out the slice

- [x] Review the slice's diffs end to end (agent)
- [x] Amend the spec where the slice deviated from its letter, and add an "as built" note to §5.3 (agent)
- [x] Write the slice index's Result note and tick this plan's boxes (agent)
- [ ] Offer the `auditing-names-and-comments` pass, since "Read page" and "Pause / Resume" are new vocabulary (agent)
- [ ] Merge (owner): `git checkout main && git merge phase3-slice4b-commands`

## Done when

In the owner's Safari, Read page, Pause / Resume, Stop reading, Next sentence and Previous sentence each do what spec §5.3 says from their chord and their menu item, with Safari, a terminal and an editor in front and with Lector's menu open (Task 4's walk); a page with nothing to read leaves the reading as it was; all gates green: 766 passed and 16 expected failures, ruff clean, 93 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

## Self-review

- **Spec coverage (§5.3):** Read page's three cases (Task 2: `_read`, with tests for each); a page with nothing to read and a Safari error each leaving the reading (Task 2, three tests); Pause / Resume never asking Safari and doing nothing with nothing reading (Task 2) and disabled then (Task 3); the five chords beside their items and held (Task 3); ⌃⌥⌘L let go (Task 3: `SHORTCUTS` no longer has it); the same page by token (Task 1); check, then swap (Task 2's log-order test); the label never changing (Task 3's menu tests); a reading waiting for the voice (Task 2, two tests; Task 3's menu test); Previous sentence's rule unchanged (no code: `PreviousSentence` as before). §2's principle and invariant 5 hold through the same tests.
- **Names across tasks:** `in_front` (bridge, `Tab` protocol, `FakeTab`), `_read`, `_start(tab, replacing)`, `_close_now(current, abandon)`, `KEY_CODES`, choices `"read"` and `"pause"` are used the same in every task.
- **Deferred, with homes:** a recorder for changing the chords, and global versions of the page's ⌥-keys (roadmap, *Shortcut behaviour*); a refused chord as a notification (slice 5); re-checking this paradigm after the week of daily use (roadmap, *Shortcut behaviour*).
