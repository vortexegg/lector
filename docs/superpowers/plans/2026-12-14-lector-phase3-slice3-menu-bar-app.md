# Lector Phase 3 · Slice 3 — The menu bar app: Implementation Plan

`uv run lector app` puts Lector in the menu bar with Kokoro loading on a thread of its own, and its menu starts a reading of the front Safari tab, pauses and resumes it, moves it a sentence on or back, stops it, replaces it with the tab in front, and quits, closing any reading first. The menu's first lines show the page's title, which the page script now answers with its sentences, and where the reading is. The shortcuts are slice 4, notifications slice 5, the log file, the install and launch at login slice 6, the icon and the menu's look slice 9, and the settings in the menu slice 10.

Source of truth for the design is [the spec](../specs/2026-12-12-lector-phase-3-menu-bar-app-design.md) §4.1 (*The page–app contract*, *One reading at a time*), §5.1, §5.2, §5.5 and §4.2's invariants 2, 3, 5 and 6; the slice's scope is the Slice 3 entry in [the index](2026-12-12-lector-phase3-slices.md).

Branch: `phase3-slice3-menu-bar-app`, off `main` at `930debf`.

## Global constraints

- **Files touched, and only these:** `page/contract.d.ts`, `page/main.ts`, `tests/contract/init-answer.json`, `src/lector/safari/contract.py`, `src/lector/safari/bridge.py`, `scripts/smoke_safari.py`, `src/lector/app/lock.py`, `src/lector/app/menu.py` (new), `src/lector/app/control.py` (new), `src/lector/app/status_menu.py` (new), `src/lector/app/reader.py`, `src/lector/app/host.py`, `src/lector/cli.py`, and their tests: `tests/safari/test_contract.py`, `tests/page/test_page_script.py`, `tests/app/fakes.py`, `tests/app/test_lock.py`, `tests/app/test_menu.py` (new), `tests/app/test_control.py` (new), `tests/app/test_status_menu.py` (new), `tests/app/test_reader.py`, `tests/app/test_host.py`, `tests/test_cli.py`. Then the agent's docs: this plan, the spec, the slice index, the README.
- **Every task ends green on every gate** (`uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in the order each task lists them (tests first). Each change is shown as a diff against the file as the task before left it; a new file is shown whole. A file changed in more than one place is one whole-file Write, checked with `cmp` against the scratch-verified copy first, and its escapes checked too (AGENTS.md's stack note on `\uXXXX`).
- **No test shows a status item in the menu bar, touches Safari, plays sound or writes outside a temporary folder.** The app's run-loop tests draw into a stand-in for the status item; the lock and settings paths are temporary.
- **The owner's Safari is the owner's.** The walk in Task 6 and the smoke script are the owner's, each step listed in the chat turn.

## Decisions made before planning

All the agent's, for the owner to confirm or change at sign-off. None changes the spec's letter except where noted, and Task 7 amends the spec for what was built.

1. **Three new modules, split by what they touch.** `lector.app.menu` is what the menu shows, as a pure function of the app's state. `lector.app.control` is what the app does (loads the voice, starts and ends readings, keeps the last message), tested against stand-ins with no AppKit. `lector.app.status_menu` draws the menu into an `NSStatusItem` and runs the main run loop. Only the last imports AppKit, and it carries the file-level PyObjC pragma, as `host.py` and `bridge.py` do.
2. **A menu choice acts at once, on the main thread; one that steers a reading is a command the reading takes at its next tick, after the page's own** (spec §4.2 invariant 2, the index's "menu actions becoming commands in the tick's command step"). Pause, Resume, Next and Previous sentence and Stop reading go through `OpenReading.give`, which already queues for the next tick; starting a reading calls Safari directly, which is safe because AppKit sends a menu's action on the main thread once the menu has closed. So the app needs no queue of its own.
3. **The tick runs only while there is something to do**: the voice loading, or a reading (waiting for the voice or open). An idle Lector has no timer, so it never wakes the Mac 25 times a second. The timer is in the common modes (invariant 3), so the menu's first lines keep updating while it is open.
4. **Ctrl-C and a kill quit as Quit does**, closing any reading first. With no timer running, Python's own signal handler would wait for the next event, so the app takes `SIGINT` and `SIGTERM` through PyObjC's `MachSignals`, which wakes the run loop through a Mach port (probed: a `SIGTERM` stopped an idle run loop in 0.51 s), and puts Python's handlers back when it returns (probed: `MachSignals` replaces the C handler while `signal.getsignal` still reports Python's, and `signal.signal` restores it). `SIGTERM` is what launchd sends at logout, which slice 6 relies on.
5. **Listen while the voice loads puts the page script in at once and reads once the voice is ready** (spec §5.1 says so for ⌃⌥L; the menu does the same). The page is the one in front when chosen, and a Safari problem shows at once. Stop reading lets go of such a reading at once.
6. **Read front tab instead asks Safari for the front tab when chosen, ends the reading, and starts the new one in the tick the old one closes**, so the old page script is gone before the new one goes in, even when both are the same tab. Asking for the front tab only reads Safari's window and tab numbers; it doesn't touch the page. If Safari can't answer, the reading goes on (never lose your place). Like ⌃⌥⌘L, with nothing reading it starts one.
7. **The menu's words** (slice 9's design session can change any of them): the first line is the page's title, or "Not reading", or "Untitled page" for a page with an empty title; the second is where the reading is, `lector read`'s status line with a capital S ("Sentence 12 of 58 · 1.10× · af_heart", with "· paused" and the arrow for a pending value), or "Loading the voice…"; then the last message. The item is "Listen to front Safari tab", "Pause" or "Resume". A line over 60 characters is cut short with "…". **No shortcut is shown beside an item yet**: ⌃⌥L doesn't work until slice 4 registers it, and showing it would mislead.
8. **`status_line` moves from `cli.py` into `lector.app.menu`**, so the terminal and the menu say the same thing from one function; the CLI imports it, and its tests stay where they are, importing it from its new home. The endings ("Finished.", "Stopped.", "The page went away.", "Reading failed: …") move from `cli.py` into `lector.app.reader` as `ending`, for the same reason.
9. **Messages until slice 5:** the menu's line, kept until the next reading starts, and the same text printed to standard error (the terminal running `lector app`; the log file is slice 6's). An error the reading didn't expect never stops the app: it is "Reading failed: …" with its traceback on standard error, and the tick timer catches anything that escapes, since an exception out of a run-loop timer stops it silently.
10. **The page's title through the contract:** `InitAnswer` gains a required `title`, `document.title` collapsed with the page script's existing `collapse`, possibly empty. Python's `parse_init` answers `InitAnswer(title, sentences)` and `SafariTab.start` returns it, so `lector read`, the smoke script and the tests take `.sentences` from it. The example gains `"title": "The Quiet Orchard"`, which adds no sentence, so the smoke script's indices hold (AGENTS.md's stack note), and its first check now covers the title in Safari too.
11. **Locks:** the app holds `app.lock` for its life (`one_app`, beside `one_reading` in `lector.app.lock`, sharing one helper), so a second copy says "Lector is already running." and exits with status 1; and the reading lock for each reading's life, so the app and `lector read` refuse each other. The app asks Safari for the front tab before it takes the reading lock, but a refusal comes before the page script goes in.
12. **The placeholder icon** is the SF Symbol `speaker.wave.2` as a template image, until slice 9.
13. **`OpenReading` gains a `reading` property** (where the reading stands as its last tick left it), so the menu can show it; `host._stop` becomes the public `stop_app`, which the app's loop uses as `run` does.

**Research pass (2026-12-14):** live menu updates are done by calling `NSMenuItem`'s setters from a timer in the common modes (cocoa-dev and Stack Overflow answers; `menuNeedsUpdate:` is only guaranteed when the menu opens), which is decision 3's timer; no Apple document says so directly, so the owner's walk checks it. App Nap can throttle the timers of an app with no window; nothing found says whether audio playback or an accessory app is exempt, and `lector read` has never shown it from a terminal. **Homed to slice 6**, the first time Lector runs as an app outside a terminal: its walk reads a long article with nothing else in front.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `930debf` (a `git worktree` in the scratch directory, with `data/`, `wheels/` and `node_modules/` linked in, and `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`), task by task, each task's tests run red before its code. Each **Expected:** line was observed in that copy, at that task's own commit there. The copy lacks this plan file, which `ruff format --check` counts, so the real tree's "files already formatted" is the scratch figure plus one, as the Expected lines below already give it.

Specifically checked, rather than assumed:

- **The gates at `930debf`** (`main`): 674 passed and 16 expected failures, ruff clean, 82 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.
- **Mutations**, run with `PYTHONDONTWRITEBYTECODE=1 -p no:cacheprovider`, each caught: never letting go of the reading lock (fails `test_read_instead_…` and `test_an_error_the_reading_did_not_expect_…`; the other tests' lock checks pass because CPython closes the abandoned lock file when the reading is dropped, so those two are what catch it); starting the instead tab at once (fails `test_read_instead_…`); Quit without closing the reading (fails `test_quit_closes_a_reading_in_order_at_once`); a voice failure leaving the waiting page (fails `test_a_voice_that_fails_to_load_…`); taking the reading lock after the page script goes in (fails `test_a_reading_while_lector_read_holds_the_lock_…`); not putting Python's signal handlers back (fails `test_a_kill_quits_as_quit_does_…`); and Quit not stopping the app (fails `test_quit_closes_the_reading_and_stops_the_app`, which needed a time bound: without it the watchdog's Ctrl-C after 10 s stopped the app and the test passed).
- **The real Kokoro loads through `Control` on its own thread:** a scratch probe made a `Control` with the CLI's `load_voice` and temporary paths; the constructor returned at once, the voice was ready after 3.2 s of ticks, and the synth then made speech on the main thread.
- **PyObjC's menu calls:** a menu item's action reaches a Python `NSObject` subclass's `chosen_:` through `performActionForItemAtIndex_` once an `NSApplication` exists, and a Python attribute can be set on such an object; **an item doesn't keep its target alive**, so a test that dropped its only reference to the target saw no call, and `StatusItem` keeps its own.
- **The app's tests are steady:** `tests/app/test_control.py`, `tests/app/test_status_menu.py` and `tests/test_cli.py` each passed three runs in a row.
- **`lector --help`** lists `app  put Lector in the menu bar, until it is quit` above `read  read the front Safari tab aloud`.
- **Not checked by the agent, and why:** `lector app` itself, which puts a status item in the owner's menu bar and reads their Safari, is the owner's walk in Task 6; so is the smoke script, which opens a Safari window.

---

## Task 1: The page's title, through the contract

The page script answers `init` with the page's title as well as its sentences, so the menu can say what is being read. Both sides of the contract and its example change together, and everything that took sentences from `start` or `parse_init` takes `.sentences` from the answer. Nothing shows the title until Task 4.

- [x] **Step 1: Write the failing tests** in `tests/safari/test_contract.py`

```diff
@@ -17,6 +17,7 @@ from lector.core.session import (
 )
 from lector.safari.contract import (
     ContractError,
+    InitAnswer,
     InitRequest,
     TickState,
     parse_commands,
@@ -30,6 +31,11 @@ def example(name: str) -> object:
     return json.loads((CONTRACT / f"{name}.json").read_text(encoding="utf-8"))
 
 
+def sentences(text: str) -> tuple[Sentence, ...]:
+    """The sentences in an init answer given only its sentences, with a title added."""
+    return parse_init(json.dumps({"title": "A page", **json.loads(text)})).sentences
+
+
 def test_init_request_matches_its_example() -> None:
     assert json.loads(InitRequest("3f9c2d71e8a64b05").to_json()) == example("init-request")
 
@@ -38,19 +44,25 @@ def test_tick_state_matches_its_example() -> None:
     assert json.loads(TickState(3).to_json()) == example("tick-state")
 
 
-def test_init_answer_becomes_sentences() -> None:
-    text = '{"sentences": [{"t": "A title", "p": 0}, {"t": "One.", "p": 2}, {"t": "Two.", "p": 2}]}'
-    assert parse_init(text) == (
-        Sentence("A title", 0),
-        Sentence("One.", 2),
-        Sentence("Two.", 2),
+def test_init_answer_becomes_the_page_s_title_and_its_sentences() -> None:
+    text = (
+        '{"title": "The Quiet Orchard", "sentences":'
+        ' [{"t": "A title", "p": 0}, {"t": "One.", "p": 2}, {"t": "Two.", "p": 2}]}'
     )
+    assert parse_init(text) == InitAnswer(
+        "The Quiet Orchard",
+        (Sentence("A title", 0), Sentence("One.", 2), Sentence("Two.", 2)),
+    )
+
+
+def test_a_page_with_no_title_is_not_malformed() -> None:
+    assert parse_init('{"title": "", "sentences": []}') == InitAnswer("", ())
 
 
 def test_an_unplaced_sentence_becomes_a_sentence_like_any_other() -> None:
     """The page highlights nothing while it is read, and the session needn't know."""
     text = '{"sentences": [{"t": "Mina Okafor", "p": 0, "unplaced": true}, {"t": "One.", "p": 1}]}'
-    assert parse_init(text) == (Sentence("Mina Okafor", 0), Sentence("One.", 1))
+    assert sentences(text) == (Sentence("Mina Okafor", 0), Sentence("One.", 1))
 
 
 def test_marks_and_breaks_become_offsets_in_the_sentence() -> None:
@@ -58,7 +70,7 @@ def test_marks_and_breaks_become_offsets_in_the_sentence() -> None:
         '{"sentences": [{"t": "A crate.1 Then nine.", "p": 0, "marks": [[8, 9]]},'
         ' {"t": "40trees bear.", "p": 1, "breaks": [2]}]}'
     )
-    assert parse_init(text) == (
+    assert sentences(text) == (
         Sentence("A crate.1 Then nine.", 0, marks=((8, 9),)),
         Sentence("40trees bear.", 1, breaks=(2,)),
     )
@@ -67,11 +79,11 @@ def test_marks_and_breaks_become_offsets_in_the_sentence() -> None:
 def test_offsets_after_an_emoji_count_characters_not_utf16_units() -> None:
     """The page counts an emoji as two units; Python counts it as one character."""
     text = '{"sentences": [{"t": "🍎 crate.1 Now", "p": 0, "marks": [[9, 10]], "breaks": [11]}]}'
-    assert parse_init(text) == (Sentence("🍎 crate.1 Now", 0, marks=((8, 9),), breaks=(10,)),)
+    assert sentences(text) == (Sentence("🍎 crate.1 Now", 0, marks=((8, 9),), breaks=(10,)),)
 
 
 def test_an_article_with_no_sentences_is_not_malformed() -> None:
-    assert parse_init('{"sentences": []}') == ()
+    assert sentences('{"sentences": []}') == ()
 
 
 @pytest.mark.parametrize(
@@ -79,8 +91,22 @@ def test_an_article_with_no_sentences_is_not_malformed() -> None:
     [
         "not json",
         "[]",
-        '{"sentences": {}}',
-        '{"sentences": [], "title": "Extra"}',
+        '{"sentences": []}',
+        '{"title": "A page"}',
+        '{"title": 1, "sentences": []}',
+        '{"title": null, "sentences": []}',
+        '{"title": "A page", "sentences": [], "lang": "en"}',
+        '{"title": "A page", "sentences": {}}',
+    ],
+)
+def test_malformed_init_answers_are_refused(text: str) -> None:
+    with pytest.raises(ContractError):
+        parse_init(text)
+
+
+@pytest.mark.parametrize(
+    "text",
+    [
         '{"sentences": ["One."]}',
         '{"sentences": [{"t": "One."}]}',
         '{"sentences": [{"t": "", "p": 0}]}',
@@ -109,16 +135,16 @@ def test_an_article_with_no_sentences_is_not_malformed() -> None:
         '{"sentences": [{"t": "40trees", "p": 0, "breaks": [2, 2]}]}',
     ],
 )
-def test_malformed_init_answers_are_refused(text: str) -> None:
+def test_malformed_sentences_are_refused(text: str) -> None:
     with pytest.raises(ContractError):
-        parse_init(text)
+        sentences(text)
 
 
 def test_a_paragraph_must_not_come_back_after_another() -> None:
     # The session finds a paragraph's sentences by looking at their neighbours.
     text = '{"sentences": [{"t": "One.", "p": 1}, {"t": "Two.", "p": 0}]}'
     with pytest.raises(ContractError, match="paragraph 0 follows paragraph 1"):
-        parse_init(text)
+        sentences(text)
 
 
 def test_every_command_becomes_a_session_command() -> None:
```

- [x] **Step 2: Add the title to the example** in `tests/contract/init-answer.json`

```diff
@@ -1,4 +1,5 @@
 {
+  "title": "The Quiet Orchard",
   "sentences": [
     { "t": "The Quiet Orchard", "p": 0 },
     { "t": "How an old orchard came back", "p": 1 },
```

- [x] **Step 3: Test the page's side** in `tests/page/test_page_script.py`

```diff
@@ -135,7 +135,14 @@ def test_init_on_the_article_gives_its_contract_example(page: Page) -> None:
 def test_init_answers_meet_the_python_contract(page: Page, fixture: str, count: int) -> None:
     open_fixture(page, fixture)
     inject(page)
-    assert len(parse_init(json.dumps(init(page)))) == count
+    assert len(parse_init(json.dumps(init(page))).sentences) == count
+
+
+def test_init_answers_the_page_s_title_with_its_whitespace_collapsed(page: Page) -> None:
+    open_fixture(page, "article.html")
+    page.evaluate("document.title = '  The Quiet\\n\\t Orchard '")
+    inject(page)
+    assert init(page)["title"] == "The Quiet Orchard"
 
 
 def test_a_page_with_no_article_element_is_read(page: Page) -> None:
```

- [x] **Step 4: Take the sentences from the answer** in `tests/app/test_host.py`

```diff
@@ -22,7 +22,7 @@ from lector.core.session import ReadingSettings, StopReading
 from lector.safari.contract import parse_init
 
 INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
-ARTICLE = parse_init(INIT_ANSWER.read_text(encoding="utf-8"))
+ARTICLE = parse_init(INIT_ANSWER.read_text(encoding="utf-8")).sentences
 SETTINGS = ReadingSettings("af_heart", 1.0)
 
 
```

and in `tests/test_cli.py`, whose stand-in tab answers as the bridge now does:

```diff
@@ -17,7 +17,7 @@ from lector.cli import StatusLine, main, parse_args, status_line
 from lector.core.engine import FakeSynth, KokoroNotDownloaded, Synth
 from lector.core.session import Reading, ReadingSettings, Rendition, Sentence
 from lector.safari.bridge import SafariError
-from lector.safari.contract import ContractError, TickState, parse_init
+from lector.safari.contract import ContractError, InitAnswer, TickState, parse_init
 
 SENTENCES = tuple(Sentence(f"Sentence {i}.", i) for i in range(307))
 SETTINGS = ReadingSettings("af_heart", 1.1)
@@ -106,7 +106,8 @@ def test_read_refuses_what_it_cannot_use(
     assert message in capsys.readouterr().err
 
 
-ARTICLE = parse_init((Path(__file__).parent / "contract" / "init-answer.json").read_text())
+ANSWER = parse_init((Path(__file__).parent / "contract" / "init-answer.json").read_text())
+ARTICLE = ANSWER.sentences
 
 
 class FakeTab:
@@ -115,11 +116,11 @@ class FakeTab:
         self.failure: Exception | None = None
         self.log: list[str] = []
 
-    def start(self) -> tuple[Sentence, ...]:
+    def start(self) -> InitAnswer:
         self.log.append("start")
         if self.failure is not None:
             raise self.failure
-        return self.sentences
+        return InitAnswer(ANSWER.title, self.sentences)
 
     def tick(self, state: TickState) -> str:
         return "[]"
```

- [x] **Step 5: Run them and watch them fail**

Run: `uv run pytest tests/safari/test_contract.py`
Expected: FAIL, `ImportError: cannot import name 'InitAnswer' from 'lector.safari.contract'`

- [x] **Step 6: Implement** in `src/lector/safari/contract.py`

```diff
@@ -48,6 +48,15 @@ class InitRequest:
         return json.dumps({"token": self.token})
 
 
+@dataclass(frozen=True, slots=True)
+class InitAnswer:
+    """What the page's `init` answers: the page's title, with whitespace collapsed (possibly
+    empty), and the article's sentences in reading order."""
+
+    title: str
+    sentences: tuple[Sentence, ...]
+
+
 @dataclass(frozen=True, slots=True)
 class TickState:
     """What the page's `tick` is given: the sentence to highlight."""
@@ -58,16 +67,19 @@ class TickState:
         return json.dumps({"cur": self.current})
 
 
-def parse_init(text: str) -> tuple[Sentence, ...]:
-    """The sentences in `init`'s answer, in reading order."""
-    items = _fields(_load(text), "sentences")["sentences"]
+def parse_init(text: str) -> InitAnswer:
+    """`init`'s answer: the page's title and its sentences."""
+    fields = _fields(_load(text), "title", "sentences")
+    title, items = fields["title"], fields["sentences"]
+    if not isinstance(title, str):
+        raise ContractError(f"title isn't text: {title!r}")
     if not isinstance(items, list):
         raise ContractError(f"sentences isn't a list: {items!r}")
     sentences = tuple(_sentence(item) for item in items)
     for before, after in pairwise(sentences):
         if after.paragraph < before.paragraph:
             raise ContractError(f"paragraph {after.paragraph} follows paragraph {before.paragraph}")
-    return sentences
+    return InitAnswer(title, sentences)
 
 
 def parse_commands(text: str) -> tuple[Command, ...]:
```

in `src/lector/safari/bridge.py`:

```diff
@@ -13,9 +13,8 @@ from typing import Self
 
 from Foundation import NSAppleScript
 
-from lector.core.session import Sentence
 from lector.safari import page_script
-from lector.safari.contract import GONE, InitRequest, TickState, parse_init
+from lector.safari.contract import GONE, InitAnswer, InitRequest, TickState, parse_init
 
 # Safari's error number when the tab or window asked about no longer exists.
 NO_SUCH_OBJECT = -1728
@@ -103,15 +102,16 @@ class SafariTab:
         window_id, tab_index = str(answer).split()
         return cls(int(window_id), int(tab_index), run)
 
-    def start(self) -> tuple[Sentence, ...]:
-        """Put the page script in the tab, and find the article's sentences."""
+    def start(self) -> InitAnswer:
+        """Put the page script in the tab, and find the page's title and its article's
+        sentences."""
         loaded = self._javascript(self._place, page_script())
         if loaded != "ok":
             raise SafariError(f"the page script didn't load: it answered {loaded!r}")
         request = InitRequest(self._token).to_json()
-        sentences = parse_init(self._ask(self._place, f"init({request})", mine=False))
+        answer = parse_init(self._ask(self._place, f"init({request})", mine=False))
         self._address = dict(self._tabs()).get(self._place, "")
-        return sentences
+        return answer
 
     def tick(self, state: TickState) -> str:
         """Highlight the current sentence and take the commands given since the last tick,
```

in `src/lector/cli.py`:

```diff
@@ -81,7 +81,7 @@ def _read(settings: ReadingSettings, remember: Callable[[Reading], None]) -> int
         # The tab is found before the voice loads, so it's the one in front when the
         # command was given, and a problem with Safari shows at once.
         tab = SafariTab.front()
-        sentences = tab.start()
+        sentences = tab.start().sentences
         if not sentences:
             return _failed("Nothing to read on this page.")
         print(f"Found {len(sentences)} sentences. Loading the voice…", flush=True)
```

in `page/contract.d.ts`:

```diff
@@ -22,7 +22,9 @@ interface InitRequest {
   token: string;
 }
 
+/** The page's title, `document.title` with whitespace collapsed, and its article's sentences. */
 interface InitAnswer {
+  title: string;
   sentences: PageSentence[];
 }
 
```

in `page/main.ts`:

```diff
@@ -12,6 +12,7 @@ import { createHighlight } from "./highlight";
 import { listenForKeys } from "./keys";
 import { breaksOf, marksOf } from "./marks";
 import { type Located, locateSentences, rangeOf } from "./sentences";
+import { collapse } from "./stream";
 
 // A page injected twice keeps only the newest script.
 window.__lector?.destroy();
@@ -42,6 +43,7 @@ const lector: LectorPage = {
     sentences = locateSentences(blocks);
     highlighted = -1;
     return {
+      title: collapse(document.title),
       sentences: sentences.map((sentence) => {
         const block = blocks[sentence.block];
         if (block.nodes.length === 0) {
```

and in `scripts/smoke_safari.py`, whose first check now compares the whole answer, title included:

```diff
@@ -76,9 +76,10 @@ def check(window_id: int) -> None:
     page_before = javascript("document.documentElement.outerHTML")
 
     tab = SafariTab(window_id, 1)
-    sentences = tab.start()
-    assert sentences == parse_init(INIT_ANSWER.read_text(encoding="utf-8")), sentences
-    print(f"ok: init found the {len(sentences)} sentences WebKit finds")
+    answer = tab.start()
+    assert answer == parse_init(INIT_ANSWER.read_text(encoding="utf-8")), answer
+    sentences = answer.sentences
+    print(f"ok: init found the title and the {len(sentences)} sentences WebKit finds")
 
     assert tab.tick(TickState(3)) == "[]"
     highlighted = javascript(HIGHLIGHTED)
```

- [x] **Step 7: Run the gates**

Run: the six gates
Expected: 680 passed and 16 expected failures; ruff clean; 83 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files

- [x] **Step 8: Commit (owner)** — `Answer the page's title with its sentences, for the menu to show`

## Task 2: One copy of the app

A second `lector app` must quit at once. The app gets a lock of its own, of the same kind as the reading lock and sharing its code, so that the running app doesn't hold the reading lock while nothing is being read.

- [x] **Step 1: Write the failing tests** in `tests/app/test_lock.py`

```diff
@@ -4,7 +4,7 @@ from pathlib import Path
 
 import pytest
 
-from lector.app.lock import AlreadyReading, one_reading
+from lector.app.lock import AlreadyReading, AlreadyRunning, one_app, one_reading
 
 # Holds the lock at the path given until it is killed.
 HOLDER = (
@@ -56,3 +56,18 @@ def test_a_lock_whose_holder_died_is_free(tmp_path: Path) -> None:
         holder.wait()
     with one_reading(lock):
         pass
+
+
+def test_a_second_copy_of_the_app_is_refused_while_the_first_runs(tmp_path: Path) -> None:
+    lock = tmp_path / "app.lock"
+    with (
+        one_app(lock),
+        pytest.raises(AlreadyRunning, match="Lector is already running"),
+        one_app(lock),
+    ):
+        pass
+
+
+def test_the_running_app_does_not_hold_the_reading_lock(tmp_path: Path) -> None:
+    with one_app(tmp_path / "app.lock"), one_reading(tmp_path / "reading.lock"):
+        pass
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_lock.py`
Expected: FAIL, `ImportError: cannot import name 'AlreadyRunning' from 'lector.app.lock'`

- [x] **Step 3: Implement** in `src/lector/app/lock.py`

```diff
@@ -1,7 +1,7 @@
-"""One reading at a time, across Lector's app and `lector read`.
+"""One reading at a time, across Lector's app and `lector read`, and one copy of the app.
 
-A reading holds an advisory lock on a file. The system lets go of it when the process
-ends, however it ends, so a crash never leaves it held.
+Each is an advisory lock on a file. The system lets go of it when the process ends,
+however it ends, so a crash never leaves it held.
 """
 
 import fcntl
@@ -9,21 +9,40 @@ from collections.abc import Iterator
 from contextlib import contextmanager
 from pathlib import Path
 
-READING_LOCK = Path.home() / "Library" / "Application Support" / "Lector" / "reading.lock"
+LOCKS = Path.home() / "Library" / "Application Support" / "Lector"
+READING_LOCK = LOCKS / "reading.lock"
+APP_LOCK = LOCKS / "app.lock"
 
 
 class AlreadyReading(Exception):
     """Another reading holds the lock."""
 
 
+class AlreadyRunning(Exception):
+    """Another copy of the app holds its lock."""
+
+
 @contextmanager
 def one_reading(path: Path) -> Iterator[None]:
     """Hold the reading lock at `path` for the block, or raise `AlreadyReading` at once."""
+    with _held(path, AlreadyReading("Lector is already reading a page.")):
+        yield
+
+
+@contextmanager
+def one_app(path: Path) -> Iterator[None]:
+    """Hold the app's lock at `path` for the block, or raise `AlreadyRunning` at once."""
+    with _held(path, AlreadyRunning("Lector is already running.")):
+        yield
+
+
+@contextmanager
+def _held(path: Path, refusal: Exception) -> Iterator[None]:
     path.parent.mkdir(parents=True, exist_ok=True)
     with path.open("a") as file:
         try:
             fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
         except BlockingIOError:
-            raise AlreadyReading("Lector is already reading a page.") from None
+            raise refusal from None
         # Closing the file lets go of the lock.
         yield
```

- [x] **Step 4: Run the gates**

Run: the six gates
Expected: 682 passed and 16 expected failures; ruff clean; 83 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files

- [x] **Step 5: Commit (owner)** — `Add the app's own lock, so a second copy is refused while the first runs`

## Task 3: What the menu shows

The menu as a pure function of the app's state: its lines (title, where the reading is or "Loading the voice…", the last message), the reading's items, enabled only where they apply, and Quit. `lector read`'s status line moves here, so the terminal and the menu say the same thing. Nothing draws the menu until Task 5.

- [x] **Step 1: Write the failing tests** in `tests/app/test_menu.py` (new)

```python
"""The menu's model: what it shows for each state of the app."""

from dataclasses import replace

from lector.app.menu import LONGEST, Choice, Entry, Item, Line, Separator, State, menu
from lector.core.session import Reading, ReadingSettings, Rendition, Sentence

SENTENCES = tuple(Sentence(f"Sentence {i}.", i) for i in range(307))
SETTINGS = ReadingSettings("af_heart", 1.1)
TITLE = "The Quiet Orchard"


def playing(settings: ReadingSettings = SETTINGS) -> Reading:
    loaded = Rendition(11, SETTINGS.voice, SETTINGS.speed)
    return Reading(SENTENCES, settings, 11, "playing", loaded)


def lines(entries: tuple[Entry, ...]) -> list[str]:
    return [entry.text for entry in entries if isinstance(entry, Line)]


def item(entries: tuple[Entry, ...], choice: Choice) -> Item:
    (found,) = [entry for entry in entries if isinstance(entry, Item) and entry.choice == choice]
    return found


def enabled(entries: tuple[Entry, ...]) -> set[Choice]:
    return {entry.choice for entry in entries if isinstance(entry, Item) and entry.enabled}


def test_with_nothing_reading_the_menu_offers_to_listen_and_quit() -> None:
    assert menu(State("ready")) == (
        Line("Not reading"),
        Separator(),
        Item("Listen to front Safari tab", "listen"),
        Item("Stop reading", "stop", enabled=False),
        Item("Next sentence", "next", enabled=False),
        Item("Previous sentence", "previous", enabled=False),
        Item("Read front tab instead", "instead"),
        Separator(),
        Item("Quit Lector", "quit"),
    )


def test_while_the_voice_loads_the_menu_says_so_and_a_reading_can_still_be_asked_for() -> None:
    entries = menu(State("loading"))
    assert lines(entries) == ["Not reading", "Loading the voice…"]
    assert enabled(entries) == {"listen", "instead", "quit"}


def test_a_reading_waiting_for_the_voice_can_be_stopped_or_replaced() -> None:
    entries = menu(State("loading", title=TITLE))
    assert lines(entries) == [TITLE, "Loading the voice…"]
    assert enabled(entries) == {"stop", "instead", "quit"}


def test_a_reading_shows_its_title_and_where_it_is() -> None:
    entries = menu(State("ready", title=TITLE, reading=playing()))
    assert lines(entries) == [TITLE, "Sentence 12 of 307 · 1.10× · af_heart"]
    assert item(entries, "listen") == Item("Pause", "listen")
    assert enabled(entries) == {"listen", "stop", "next", "previous", "instead", "quit"}


def test_a_paused_reading_says_so_and_offers_to_resume() -> None:
    entries = menu(State("ready", title=TITLE, reading=replace(playing(), status="paused")))
    assert lines(entries)[1] == "Sentence 12 of 307 · 1.10× · af_heart · paused"
    assert item(entries, "listen") == Item("Resume", "listen")


def test_a_speed_waiting_for_the_next_sentence_is_marked() -> None:
    reading = playing(replace(SETTINGS, speed=1.15))
    entries = menu(State("ready", title=TITLE, reading=reading))
    assert lines(entries)[1] == "Sentence 12 of 307 · 1.10× → 1.15× · af_heart"


def test_the_last_message_is_a_line_below_the_reading() -> None:
    entries = menu(State("ready", message="Nothing to read on this page."))
    assert lines(entries) == ["Not reading", "Nothing to read on this page."]


def test_a_voice_that_failed_to_load_leaves_nothing_to_start() -> None:
    message = "Kokoro isn't fully downloaded."
    entries = menu(State("failed", message=message))
    assert lines(entries) == ["Not reading", message]
    assert enabled(entries) == {"quit"}


def test_a_long_title_is_cut_short() -> None:
    title = "When a Walmart closes, what happens to the town it leaves behind? " * 2
    (line, *_) = lines(menu(State("ready", title=title)))
    assert len(line) == LONGEST
    assert line == title[: LONGEST - 1].rstrip() + "…"


def test_a_page_with_no_title_is_named_as_such() -> None:
    assert lines(menu(State("loading", title="")))[0] == "Untitled page"
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_menu.py`
Expected: FAIL, `ModuleNotFoundError: No module named 'lector.app.menu'`

- [x] **Step 3: Implement** in `src/lector/app/menu.py` (new)

```python
"""What Lector's menu shows, as a pure function of the app's state, so AppKit only draws it.

Its first lines say what is being read and where the reading is, then the last message;
below them are the reading's controls, then Quit. A control that doesn't apply now is
disabled; nothing that isn't built yet is shown.
"""

from dataclasses import dataclass
from typing import Literal

from lector.core.session import Reading

# What choosing a menu item asks the app to do.
type Choice = Literal["listen", "stop", "next", "previous", "instead", "quit"]
# Whether Kokoro is still loading, loaded, or failed to load.
type Voice = Literal["loading", "ready", "failed"]

# The longest line the menu shows; a longer one is cut short with an ellipsis, so a long
# title or message doesn't stretch the menu across the screen.
LONGEST = 60


@dataclass(frozen=True, slots=True)
class State:
    voice: Voice
    # The title of the page being read, or waiting for the voice to load; None with neither.
    title: str | None = None
    # The reading, once it has started.
    reading: Reading | None = None
    # The last message, kept until the next reading starts.
    message: str | None = None


@dataclass(frozen=True, slots=True)
class Line:
    """A line that only shows something."""

    text: str


@dataclass(frozen=True, slots=True)
class Item:
    """Something to choose."""

    title: str
    choice: Choice
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class Separator:
    pass


type Entry = Line | Item | Separator


def menu(state: State) -> tuple[Entry, ...]:
    reading = state.reading
    waiting = state.title is not None and reading is None
    lines = [Line(_short(_title(state.title)))]
    if reading is not None:
        lines.append(Line(_short(_capitalized(status_line(reading)))))
    elif state.voice == "loading":
        lines.append(Line("Loading the voice…"))
    if state.message is not None:
        lines.append(Line(_short(state.message)))
    can_start = state.voice != "failed"
    if reading is None:
        listen = Item("Listen to front Safari tab", "listen", can_start and not waiting)
    elif reading.status == "paused":
        listen = Item("Resume", "listen")
    else:
        listen = Item("Pause", "listen")
    return (
        *lines,
        Separator(),
        listen,
        Item("Stop reading", "stop", state.title is not None),
        Item("Next sentence", "next", reading is not None),
        Item("Previous sentence", "previous", reading is not None),
        Item("Read front tab instead", "instead", can_start),
        Separator(),
        Item("Quit Lector", "quit"),
    )


def status_line(reading: Reading) -> str:
    """For example `sentence 12 of 307 · 1.10× → 1.15× · af_heart · paused`, where the
    arrow marks a speed that waits for the next sentence. The menu shows it, and so does
    `lector read`'s status line in the terminal."""
    settings, loaded = reading.settings, reading.loaded
    speed = f"{settings.speed:.2f}×"
    voice = settings.voice
    if loaded is not None and loaded.speed != settings.speed:
        speed = f"{loaded.speed:.2f}× → {speed}"
    if loaded is not None and loaded.voice != settings.voice:
        voice = f"{loaded.voice} → {voice}"
    parts = [f"sentence {reading.current + 1} of {len(reading.sentences)}", speed, voice]
    if reading.status == "paused":
        parts.append("paused")
    return " · ".join(parts)


def _title(title: str | None) -> str:
    if title is None:
        return "Not reading"
    return title or "Untitled page"


def _capitalized(text: str) -> str:
    return text[:1].upper() + text[1:]


def _short(text: str) -> str:
    return text if len(text) <= LONGEST else text[: LONGEST - 1].rstrip() + "…"
```

- [x] **Step 4: Move `status_line` out of the CLI** in `src/lector/cli.py`

```diff
@@ -17,6 +17,7 @@ from sounddevice import PortAudioError
 
 from lector.app.host import read
 from lector.app.lock import READING_LOCK, AlreadyReading, one_reading
+from lector.app.menu import status_line
 from lector.app.settings import (
     CHANGES,
     SETTINGS_FILE,
@@ -138,22 +139,6 @@ def parse_args(argv: Sequence[str] | None = None) -> dict[str, Any]:
     return {name: value for name, value in given.items() if value is not None}
 
 
-def status_line(reading: Reading) -> str:
-    """For example `sentence 12 of 307 · 1.10× → 1.15× · af_heart · paused`, where the
-    arrow marks a speed that waits for the next sentence."""
-    settings, loaded = reading.settings, reading.loaded
-    speed = f"{settings.speed:.2f}×"
-    voice = settings.voice
-    if loaded is not None and loaded.speed != settings.speed:
-        speed = f"{loaded.speed:.2f}× → {speed}"
-    if loaded is not None and loaded.voice != settings.voice:
-        voice = f"{loaded.voice} → {voice}"
-    parts = [f"sentence {reading.current + 1} of {len(reading.sentences)}", speed, voice]
-    if reading.status == "paused":
-        parts.append("paused")
-    return " · ".join(parts)
-
-
 class StatusLine:
     """The reading's status line, redrawn in place whenever it changes, on a terminal only."""
 
```

and import it from its new home in `tests/test_cli.py`:

```diff
@@ -11,9 +11,10 @@ from sounddevice import PortAudioError
 
 from lector import cli
 from lector.app.lock import one_reading
+from lector.app.menu import status_line
 from lector.app.reader import Ended, Reason
 from lector.app.settings import DEFAULTS, Loaded, load
-from lector.cli import StatusLine, main, parse_args, status_line
+from lector.cli import StatusLine, main, parse_args
 from lector.core.engine import FakeSynth, KokoroNotDownloaded, Synth
 from lector.core.session import Reading, ReadingSettings, Rendition, Sentence
 from lector.safari.bridge import SafariError
```

- [x] **Step 5: Run the gates**

Run: the six gates
Expected: 692 passed and 16 expected failures; ruff clean; 85 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files

- [x] **Step 6: Commit (owner)** — `Describe the menu as a function of the app's state, sharing the status line with lector read`

## Task 4: What the app does

`Control` loads the voice once on a thread of its own, starts a reading of the front tab (or keeps it waiting for the voice), gives the reading the menu's commands, ends it, replaces it with the tab in front, closes it on Quit, and keeps the last message. It is tested against a stand-in Safari tab, Kokoro and audio output; Task 5 puts it in the menu bar. The test fakes gain a tab, and the audio output stand-in moves into them from `test_host.py` so both test files share it.

- [x] **Step 1: Add a stand-in tab, and the shared audio output,** to `tests/app/fakes.py`

```diff
@@ -1,6 +1,18 @@
 import json
+import threading
+import time
+from collections.abc import Callable, Iterator
+from contextlib import AbstractContextManager, contextmanager
+from pathlib import Path
 
-from lector.safari.contract import GONE, TickState
+import numpy as np
+
+from lector.core.player import BLOCK_FRAMES, Player
+from lector.safari.contract import GONE, InitAnswer, TickState, parse_init
+
+INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
+# The contract example's answer, as the page script gives it for tests/page/fixtures/article.html.
+ANSWER = parse_init(INIT_ANSWER.read_text(encoding="utf-8"))
 
 
 class FakePage:
@@ -31,3 +43,44 @@ class FakePage:
         self._log.append("destroy")
         if self.destroy_failure is not None:
             raise self.destroy_failure
+
+
+class FakeTab(FakePage):
+    """Stands in for a Safari tab: `start` answers as the page script would on its page."""
+
+    def __init__(self, answer: InitAnswer = ANSWER, log: list[str] | None = None) -> None:
+        super().__init__(log)
+        self.answer = answer
+        self.start_failure: Exception | None = None
+
+    def start(self) -> InitAnswer:
+        self._log.append("start")
+        if self.start_failure is not None:
+            raise self.start_failure
+        return self.answer
+
+
+def fake_output(log: list[str]) -> Callable[[Player], AbstractContextManager[None]]:
+    """Stands in for `output`: calls the player's callback from its own thread, as the audio
+    device does, about twenty times faster than real time."""
+
+    @contextmanager
+    def open_output(player: Player) -> Iterator[None]:
+        stopped = threading.Event()
+
+        def device() -> None:
+            block = np.zeros((BLOCK_FRAMES, 1), np.float32)
+            while not stopped.is_set():
+                player.callback(block, BLOCK_FRAMES, None, None)
+                time.sleep(0.001)
+
+        thread = threading.Thread(target=device, daemon=True)
+        thread.start()
+        try:
+            yield
+        finally:
+            stopped.set()
+            thread.join()
+            log.append("output closed")
+
+    return open_output
```

- [x] **Step 2: Use the shared output, and test the reading's new property,** in `tests/app/test_host.py`

```diff
@@ -4,21 +4,18 @@ import os
 import signal
 import threading
 import time
-from collections.abc import Callable, Iterator
-from contextlib import AbstractContextManager, contextmanager
+from collections.abc import Iterator
 from pathlib import Path
 
-import numpy as np
 import pytest
 from AppKit import NSEventTrackingRunLoopMode
-from fakes import FakePage
+from fakes import FakePage, fake_output
 from Foundation import NSDate, NSRunLoop
 
 from lector.app.host import OpenReading, read, repeat
 from lector.app.reader import Ended
 from lector.core.engine import FakeSynth
-from lector.core.player import BLOCK_FRAMES, Player
-from lector.core.session import ReadingSettings, StopReading
+from lector.core.session import NextSentence, ReadingSettings, StopReading
 from lector.safari.contract import parse_init
 
 INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
@@ -35,32 +32,6 @@ def watchdog() -> Iterator[None]:
     timer.cancel()
 
 
-def fake_output(log: list[str]) -> Callable[[Player], AbstractContextManager[None]]:
-    """Stands in for `output`: calls the player's callback from its own thread, as the audio
-    device does, about twenty times faster than real time."""
-
-    @contextmanager
-    def open_output(player: Player) -> Iterator[None]:
-        stopped = threading.Event()
-
-        def device() -> None:
-            block = np.zeros((BLOCK_FRAMES, 1), np.float32)
-            while not stopped.is_set():
-                player.callback(block, BLOCK_FRAMES, None, None)
-                time.sleep(0.001)
-
-        thread = threading.Thread(target=device, daemon=True)
-        thread.start()
-        try:
-            yield
-        finally:
-            stopped.set()
-            thread.join()
-            log.append("output closed")
-
-    return open_output
-
-
 def tick_to_its_end(reading: OpenReading) -> Ended:
     deadline = time.monotonic() + 5
     while reading.ended is None:
@@ -82,6 +53,20 @@ def test_a_reading_closes_what_it_opened_in_the_tick_it_ends() -> None:
     assert log == ["destroy", "output closed"]
 
 
+def test_the_reading_is_where_its_last_tick_left_it() -> None:
+    log: list[str] = []
+    reading = OpenReading(
+        FakePage(log), FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log)
+    )
+    assert reading.reading.current == 0
+    reading.give(NextSentence())
+    reading.tick()
+    assert reading.reading.current == 1
+    reading.give(StopReading())
+    reading.tick()
+    assert reading.ended == Ended("stopped")
+
+
 def test_one_synth_reads_one_reading_after_another() -> None:
     log: list[str] = []
     synth = FakeSynth()
```

- [x] **Step 3: Test the endings' sentences** in `tests/app/test_reader.py`

```diff
@@ -4,9 +4,10 @@ from collections.abc import Callable, Iterator
 from contextlib import contextmanager
 
 import numpy as np
+import pytest
 from fakes import FakePage
 
-from lector.app.reader import Ended, Reader
+from lector.app.reader import Ended, Reader, ending
 from lector.core.engine import Engine, FakeSynth, Speech, Synth
 from lector.core.player import BLOCK_FRAMES, Player
 from lector.core.session import (
@@ -275,3 +276,17 @@ def test_an_error_after_a_tick_ends_the_reading_and_is_kept_for_the_caller() ->
         reader.tick()
     assert reader.ended == Ended("failed", "the terminal has gone")
     assert reader.error is failure
+
+
+@pytest.mark.parametrize(
+    ("ended", "said"),
+    [
+        (Ended("finished"), "Finished."),
+        (Ended("stopped"), "Stopped."),
+        (Ended("gone"), "The page went away."),
+        (Ended("interrupted"), "Stopped."),
+        (Ended("failed", "the engine broke"), "Reading failed: the engine broke"),
+    ],
+)
+def test_each_ending_is_a_sentence(ended: Ended, said: str) -> None:
+    assert ending(ended) == said
```

- [x] **Step 4: Write the failing tests** in `tests/app/test_control.py` (new)

```python
"""The app's logic, against a stand-in Safari, Kokoro and audio output."""

import io
import json
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from fakes import ANSWER, FakeTab, fake_output

from lector.app.control import Control
from lector.app.lock import one_reading
from lector.app.menu import State
from lector.core.engine import FakeSynth, KokoroNotDownloaded, Synth
from lector.safari.bridge import SafariError
from lector.safari.contract import InitAnswer


@dataclass
class Voice:
    """Stands in for loading Kokoro: it loads at once, or when `ready` is set."""

    ready: threading.Event = field(default_factory=threading.Event)
    failure: Exception | None = None
    loaded: list[str] = field(default_factory=list)

    def load(self, voice: str) -> Synth:
        self.ready.wait(5)
        self.loaded.append(voice)
        if self.failure is not None:
            raise self.failure
        return FakeSynth()


@dataclass
class Lector:
    """The app's logic with Safari's front tabs, Kokoro, the audio output and the files it
    keeps stood in for."""

    folder: Path
    voice: Voice = field(default_factory=Voice)
    tabs: list[FakeTab] = field(default_factory=list)
    safari_failure: SafariError | None = None
    log: list[str] = field(default_factory=list)
    said: io.StringIO = field(default_factory=io.StringIO)

    @property
    def settings_file(self) -> Path:
        return self.folder / "settings.json"

    @property
    def reading_lock(self) -> Path:
        return self.folder / "reading.lock"

    def front(self) -> FakeTab:
        if self.safari_failure is not None:
            raise self.safari_failure
        return self.tabs.pop(0)

    def tab(self, answer: InitAnswer = ANSWER) -> FakeTab:
        """A tab that will be in front when Safari is next asked."""
        tab = FakeTab(answer, self.log)
        self.tabs.append(tab)
        return tab

    def start(self, *, loaded: bool = True) -> Control:
        if loaded:
            self.voice.ready.set()
        control = Control(
            self.voice.load,
            self.front,
            settings_file=self.settings_file,
            reading_lock=self.reading_lock,
            open_output=fake_output(self.log),
            log=self.said,
        )
        if loaded:
            tick_until(control, lambda: control.state.voice == "ready")
        return control

    def lock_is_free(self) -> bool:
        try:
            with one_reading(self.reading_lock):
                return True
        except Exception:
            return False


def tick_until(control: Control, done: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5
    while not done():
        assert time.monotonic() < deadline, "never happened"
        control.tick()
        time.sleep(0.002)


def reading_ended(control: Control) -> bool:
    return control.state.title is None


@pytest.fixture
def lector(tmp_path: Path) -> Lector:
    return Lector(tmp_path)


def test_the_voice_loads_on_its_own_thread_and_the_menu_says_so_meanwhile(lector: Lector) -> None:
    control = lector.start(loaded=False)
    control.tick()
    assert control.state == State("loading")
    assert control.busy
    lector.voice.ready.set()
    tick_until(control, lambda: control.state.voice == "ready")
    assert lector.voice.loaded == ["af_heart"]
    assert not control.busy


def test_the_voice_loaded_is_the_saved_one(lector: Lector) -> None:
    lector.settings_file.write_text(json.dumps({"voice": "bf_emma"}))
    lector.start()
    assert lector.voice.loaded == ["bf_emma"]


def test_listen_reads_the_front_tab_to_its_end_and_lets_go_of_it(lector: Lector) -> None:
    control = lector.start()
    tab = lector.tab()
    control.choose("listen")
    assert control.state.title == "The Quiet Orchard"
    assert control.busy
    tick_until(control, lambda: reading_ended(control))
    assert control.state == State("ready", message="Finished.")
    assert list(dict.fromkeys(tab.highlighted)) == list(range(len(ANSWER.sentences)))
    assert lector.log == ["start", "destroy", "output closed"]
    assert lector.lock_is_free()
    assert not control.busy


def test_one_voice_reads_one_reading_after_another(lector: Lector) -> None:
    control = lector.start()
    for _ in range(2):
        lector.tab()
        control.choose("listen")
        tick_until(control, lambda: reading_ended(control))
    assert lector.voice.loaded == ["af_heart"]
    assert lector.log == ["start", "destroy", "output closed"] * 2


def test_listen_while_the_voice_loads_starts_the_page_now_and_reads_it_once_loaded(
    lector: Lector,
) -> None:
    control = lector.start(loaded=False)
    lector.tab()
    control.choose("listen")
    control.tick()
    assert lector.log == ["start"]
    assert control.state == State("loading", title="The Quiet Orchard")
    lector.voice.ready.set()
    tick_until(control, lambda: control.state.reading is not None)


def test_listen_during_a_reading_pauses_it_and_again_resumes_it(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("listen")
    control.tick()
    control.choose("listen")
    assert control.state.reading is not None and control.state.reading.status == "playing"
    control.tick()
    assert control.state.reading is not None and control.state.reading.status == "paused"
    control.choose("listen")
    control.tick()
    assert control.state.reading is not None and control.state.reading.status == "playing"


def test_next_and_previous_sentence_move_the_reading(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("listen")
    control.tick()
    control.choose("next")
    control.tick()
    assert control.state.reading is not None and control.state.reading.current == 1
    control.choose("previous")
    control.tick()
    assert control.state.reading is not None and control.state.reading.current == 0


def test_stop_reading_ends_the_reading_at_its_next_tick_and_closes_it(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("listen")
    control.tick()
    control.choose("stop")
    control.tick()
    assert control.state == State("ready", message="Stopped.")
    assert lector.log == ["start", "destroy", "output closed"]
    assert lector.lock_is_free()


def test_stop_reading_while_waiting_for_the_voice_leaves_the_page_at_once(lector: Lector) -> None:
    control = lector.start(loaded=False)
    lector.tab()
    control.choose("listen")
    control.choose("stop")
    assert control.state == State("loading", message="Stopped.")
    assert lector.log == ["start", "destroy"]
    assert lector.lock_is_free()


def test_read_instead_reads_the_tab_in_front_when_chosen_once_the_reading_has_closed(
    lector: Lector,
) -> None:
    control = lector.start()
    lector.tab()
    control.choose("listen")
    control.tick()
    second = lector.tab(InitAnswer("Another page", ANSWER.sentences))
    control.choose("instead")
    assert lector.tabs == []
    assert lector.log == ["start"]
    control.tick()
    assert lector.log == ["start", "destroy", "output closed", "start"]
    assert control.state.title == "Another page"
    tick_until(control, lambda: control.state.reading is not None)
    control.tick()
    assert second.highlighted == [0]


def test_read_instead_with_nothing_reading_reads_the_front_tab(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("instead")
    assert control.state.title == "The Quiet Orchard"


def test_a_page_with_nothing_to_read_is_left_and_said(lector: Lector) -> None:
    control = lector.start()
    lector.tab(InitAnswer("Empty", ()))
    control.choose("listen")
    assert control.state == State("ready", message="Nothing to read on this page.")
    assert lector.log == ["start", "destroy"]
    assert lector.lock_is_free()


def test_a_safari_problem_is_said_and_nothing_is_read(lector: Lector) -> None:
    control = lector.start()
    lector.safari_failure = SafariError("Safari isn't running.")
    control.choose("listen")
    assert control.state == State("ready", message="Safari isn't running.")
    assert lector.said.getvalue() == "Safari isn't running.\n"


def test_a_page_script_that_fails_is_said_and_the_page_left(lector: Lector) -> None:
    control = lector.start()
    lector.tab().start_failure = SafariError("the page script didn't load")
    control.choose("listen")
    assert control.state == State("ready", message="the page script didn't load")
    assert lector.log == ["start", "destroy"]
    assert lector.lock_is_free()


def test_a_reading_while_lector_read_holds_the_lock_is_refused_before_the_page_is_touched(
    lector: Lector,
) -> None:
    control = lector.start()
    lector.tab()
    with one_reading(lector.reading_lock):
        control.choose("listen")
    assert control.state == State("ready", message="Lector is already reading a page.")
    assert lector.log == []


def test_a_voice_that_fails_to_load_is_said_and_a_waiting_reading_left(lector: Lector) -> None:
    lector.voice.failure = KokoroNotDownloaded("Kokoro isn't fully downloaded.")
    control = lector.start(loaded=False)
    lector.tab()
    control.choose("listen")
    lector.voice.ready.set()
    tick_until(control, lambda: control.state.voice == "failed")
    assert control.state == State("failed", message="Kokoro isn't fully downloaded.")
    assert lector.log == ["start", "destroy"]
    assert lector.lock_is_free()
    assert not control.busy


def test_quit_closes_a_reading_in_order_at_once(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("listen")
    control.tick()
    control.quit()
    assert lector.log == ["start", "destroy", "output closed"]
    assert control.state.title is None
    assert lector.lock_is_free()


def test_an_error_the_reading_did_not_expect_is_said_and_written_out(lector: Lector) -> None:
    control = lector.start()
    lector.tab().failure = RuntimeError("the page broke")
    control.choose("listen")
    control.tick()
    assert control.state == State("ready", message="Reading failed: the page broke")
    assert "RuntimeError: the page broke" in lector.said.getvalue()
    assert lector.lock_is_free()


def test_a_speed_changed_on_the_page_during_a_reading_is_saved(lector: Lector) -> None:
    control = lector.start()
    lector.tab().press({"cmd": "speed", "delta": 0.05})
    control.choose("listen")
    control.tick()
    assert json.loads(lector.settings_file.read_text())["speed"] == 1.05


def test_what_the_saved_settings_get_wrong_is_said(lector: Lector) -> None:
    lector.settings_file.write_text("{")
    control = lector.start()
    assert control.state.message is not None
    assert control.state.message.startswith("settings.json")


def test_the_last_message_stays_until_the_next_reading_starts(lector: Lector) -> None:
    control = lector.start()
    lector.tab(InitAnswer("Empty", ()))
    control.choose("listen")
    assert control.state.message == "Nothing to read on this page."
    control.choose("next")
    assert control.state.message == "Nothing to read on this page."
    lector.tab()
    control.choose("listen")
    assert control.state.message is None
```

- [x] **Step 5: Run them and watch them fail**

Run: `uv run pytest tests/app`
Expected: FAIL, `ImportError: cannot import name 'ending' from 'lector.app.reader'`, and `tests/app/test_control.py` failing to import `lector.app.control`

- [x] **Step 6: Implement** the endings in `src/lector/app/reader.py`

```diff
@@ -46,6 +46,21 @@ class Ended:
     message: str = ""
 
 
+_ENDINGS = {
+    "finished": "Finished.",
+    "stopped": "Stopped.",
+    "gone": "The page went away.",
+    "interrupted": "Stopped.",
+}
+
+
+def ending(ended: Ended) -> str:
+    """How the reading ended, in a sentence, for `lector read` to print and the menu to show."""
+    if ended.reason == "failed":
+        return f"Reading failed: {ended.message}"
+    return _ENDINGS[ended.reason]
+
+
 class Page(Protocol):
     def tick(self, state: TickState) -> str:
         """The page's answer: the commands pressed since the last tick, as JSON text, or
```

the reading's property in `src/lector/app/host.py`:

```diff
@@ -84,6 +84,11 @@ class OpenReading:
             self._reader = Reader(page, engine, player, tuple(sentences), settings, after_tick)
             self._opened = opened.pop_all()
 
+    @property
+    def reading(self) -> Reading:
+        """Where the reading stands, as its last tick left it."""
+        return self._reader.reading
+
     def give(self, command: Command) -> None:
         """Take a command from the app at the next tick."""
         self._reader.give(command)
```

the app's logic in `src/lector/app/control.py` (new):

```python
"""What Lector's menu bar app does, apart from drawing its menu: it loads the voice once,
starts and ends readings of the front Safari tab, and keeps the last message.

Everything here runs on the main thread except loading the voice, which takes a few
seconds on a thread of its own. A choice from the menu acts at once; one that steers a
reading is a command the reading takes at its next tick, after the page's own.
"""

import sys
import threading
import traceback
from collections.abc import Callable
from concurrent.futures import Future
from contextlib import AbstractContextManager, ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, TextIO

from sounddevice import PortAudioError

from lector.app.host import OpenReading
from lector.app.lock import AlreadyReading, one_reading
from lector.app.menu import Choice, State, Voice
from lector.app.reader import Page, ending
from lector.app.settings import Remember, load
from lector.core.engine import Synth
from lector.core.player import Player, output
from lector.core.session import (
    Command,
    NextSentence,
    PreviousSentence,
    ReadingSettings,
    Sentence,
    StopReading,
    Toggle,
)
from lector.safari.bridge import SafariError
from lector.safari.contract import ContractError, InitAnswer

# What the reading's commands in the menu ask of a reading that has started.
_COMMANDS: dict[Choice, Command] = {
    "listen": Toggle(),
    "next": NextSentence(),
    "previous": PreviousSentence(),
}


class Tab(Page, Protocol):
    def start(self) -> InitAnswer:
        """Put the page script in the tab, and find the page's title and sentences."""
        ...


@dataclass
class _Reading:
    """A page with the page script in it and the reading lock held: a reading, once the
    voice has loaded and it is opened."""

    tab: Tab
    title: str
    sentences: tuple[Sentence, ...]
    settings: ReadingSettings
    remember: Remember
    held: ExitStack
    opened: OpenReading | None = None


class Control:
    """The app's state and what it does, moved on by `tick` on the main run loop while
    `busy`. Messages go to `log` as well as the menu's line."""

    def __init__(
        self,
        load_voice: Callable[[str], Synth],
        front_tab: Callable[[], Tab],
        *,
        settings_file: Path,
        reading_lock: Path,
        open_output: Callable[[Player], AbstractContextManager[None]] = output,
        log: TextIO = sys.stderr,
    ) -> None:
        self._front_tab = front_tab
        self._settings_file = settings_file
        self._reading_lock = reading_lock
        self._open_output = open_output
        self._log = log
        self._current: _Reading | None = None
        # A tab to read once the reading being ended has closed.
        self._instead: Tab | None = None
        self.message: str | None = None
        loaded = load(settings_file)
        self._say(*loaded.problems)
        # Set from the loading thread; read on the main thread, which notices it in a tick.
        self._voice: Future[Synth] = Future()
        self._voice_noticed = False
        threading.Thread(
            target=self._load, args=(load_voice, loaded.settings.voice), daemon=True
        ).start()

    @property
    def state(self) -> State:
        """What the menu shows."""
        current = self._current
        if current is None:
            return State(self._voice_state(), message=self.message)
        reading = current.opened.reading if current.opened is not None else None
        return State(self._voice_state(), current.title, reading, self.message)

    @property
    def busy(self) -> bool:
        """Whether `tick` has anything to do: the voice is loading, or there is a reading."""
        return not self._voice_noticed or self._current is not None

    def choose(self, choice: Choice) -> None:
        """Act on a choice from the menu."""
        current = self._current
        match choice:
            case "listen" if current is None:
                if (tab := self._front()) is not None:
                    self._start(tab)
            case "listen" | "next" | "previous":
                if current is not None and current.opened is not None:
                    current.opened.give(_COMMANDS[choice])
            case "stop":
                if current is not None:
                    self._end(current)
            case "instead":
                # The tab is the one in front now, though it is read once the reading
                # being ended has closed.
                if (tab := self._front()) is not None:
                    if current is None:
                        self._start(tab)
                    else:
                        self._instead = tab
                        self._end(current)
            case "quit":
                self.quit()

    def tick(self) -> None:
        """Notice the voice has loaded, open a reading that waited for it, and move the
        reading on, letting go of it in the tick it ends."""
        if not self._voice_noticed and self._voice.done():
            self._voice_noticed = True
            if (error := self._voice.exception()) is not None:
                self._say(str(error))
                if self._current is not None:
                    self._close(self._current)
        current = self._current
        if current is None:
            return
        if current.opened is None:
            if self._voice_state() == "ready":
                self._open(current)
            return
        current.opened.tick()
        ended = current.opened.ended
        if ended is not None:
            if (error := current.opened.error) is not None:
                self._trace(error)
            self._close(current, ending(ended))

    def quit(self) -> None:
        """End any reading and close what it opened, at once, before the app stops."""
        self._instead = None
        current = self._current
        if current is None:
            return
        if current.opened is not None:
            current.opened.interrupt()
            # The tick that ends a reading closes what it opened.
            current.opened.tick()
        self._close(current)

    def _load(self, load_voice: Callable[[str], Synth], voice: str) -> None:
        try:
            self._voice.set_result(load_voice(voice))
        except Exception as error:
            self._voice.set_exception(error)

    def _voice_state(self) -> Voice:
        if not self._voice_noticed:
            return "loading"
        return "failed" if self._voice.exception() is not None else "ready"

    def _front(self) -> Tab | None:
        try:
            return self._front_tab()
        except SafariError as error:
            self._say(str(error))
            return None

    def _start(self, tab: Tab) -> None:
        """Put the page script in the tab and find its sentences, now, then read them once
        the voice has loaded."""
        # The last message stays until the next reading starts.
        self.message = None
        held = ExitStack()
        try:
            held.enter_context(one_reading(self._reading_lock))
        except AlreadyReading as error:
            self._say(str(error))
            return
        loaded = load(self._settings_file)
        self._say(*loaded.problems)
        try:
            answer = tab.start()
        except Exception as error:
            # The page script is in the page from `start` on, whatever happens after.
            self._leave(tab)
            held.close()
            self._fail(error)
            return
        if not answer.sentences:
            self._leave(tab)
            held.close()
            self._say("Nothing to read on this page.")
            return
        remember = Remember(self._settings_file, loaded.settings)
        self._current = _Reading(
            tab, answer.title, answer.sentences, loaded.settings, remember, held
        )
        if self._voice_state() == "ready":
            self._open(self._current)

    def _open(self, current: _Reading) -> None:
        try:
            current.opened = OpenReading(
                current.tab,
                self._voice.result(),
                current.sentences,
                current.settings,
                open_output=self._open_output,
                after_tick=current.remember,
            )
        except Exception as error:
            self._close(current)
            self._fail(error)

    def _end(self, current: _Reading) -> None:
        """End the reading: one that has opened at its next tick, one still waiting for the
        voice now."""
        if current.opened is not None:
            current.opened.give(StopReading())
        else:
            self._close(current, "Stopped.")

    def _close(self, current: _Reading, said: str | None = None) -> None:
        """Let go of a reading that has ended, or never opened: leave its page if it never
        opened (an opened one leaves its own), let go of the lock, say how it ended, and
        start the reading asked for instead."""
        if current.opened is None:
            self._leave(current.tab)
        current.held.close()
        self._current = None
        self._say(*(text for text in (said, current.remember.problem) if text is not None))
        if self._instead is not None:
            tab, self._instead = self._instead, None
            self._start(tab)

    def _leave(self, tab: Tab) -> None:
        try:
            tab.destroy()
        except Exception as error:
            self._trace(error)

    def _fail(self, error: Exception) -> None:
        if isinstance(error, SafariError | ContractError):
            self._say(str(error))
        elif isinstance(error, PortAudioError):
            self._say(f"No audio output: {error}")
        else:
            self._trace(error)
            self._say(f"Reading failed: {error}")

    def _say(self, *texts: str) -> None:
        if texts:
            self.message = " ".join(texts)
            for text in texts:
                print(text, file=self._log, flush=True)

    def _trace(self, error: Exception) -> None:
        traceback.print_exception(error, file=self._log)
```

and the endings' new home in `src/lector/cli.py`:

```diff
@@ -18,6 +18,7 @@ from sounddevice import PortAudioError
 from lector.app.host import read
 from lector.app.lock import READING_LOCK, AlreadyReading, one_reading
 from lector.app.menu import status_line
+from lector.app.reader import Ended, ending
 from lector.app.settings import (
     CHANGES,
     SETTINGS_FILE,
@@ -39,12 +40,6 @@ _LOAD_WARNINGS = (
     "`torch.jit.script` is not supported in Python 3.14+",
 )
 _LOAD_LOGGER = "torch.distributed.elastic.multiprocessing.redirects"
-_ENDINGS = {
-    "finished": "Finished.",
-    "stopped": "Stopped.",
-    "gone": "The page went away.",
-    "interrupted": "Stopped.",
-}
 # The exit status for Ctrl-C, by the shell's convention: 128 plus SIGINT's number.
 _INTERRUPTED = 130
 
@@ -90,7 +85,7 @@ def _read(settings: ReadingSettings, remember: Callable[[Reading], None]) -> int
         ended = read(tab, synth, sentences, settings, after_tick=after_tick)
     except KeyboardInterrupt:
         status.end()
-        print(_ENDINGS["interrupted"])
+        print(ending(Ended("interrupted")))
         return _INTERRUPTED
     except PortAudioError as error:
         status.end()
@@ -104,8 +99,8 @@ def _read(settings: ReadingSettings, remember: Callable[[Reading], None]) -> int
             tab.destroy()
     status.end()
     if ended.reason == "failed":
-        return _failed(f"Reading failed: {ended.message}")
-    print(_ENDINGS[ended.reason])
+        return _failed(ending(ended))
+    print(ending(ended))
     return _INTERRUPTED if ended.reason == "interrupted" else 0
 
 
```

- [x] **Step 7: Run the gates**

Run: the six gates
Expected: 719 passed and 16 expected failures; ruff clean; 87 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files

- [x] **Step 8: Commit (owner)** — `Add the app's logic: the voice loaded once on its own thread, readings started, steered, replaced and closed, and the last message kept`

## Task 5: Lector in the menu bar

The status item draws the menu from `Control`'s state, changing its items where they stand so an open menu updates in place, and hands each choice to `Control`. The main run loop ticks while something is going and stops on Quit, Ctrl-C or a kill. `lector app` runs it, holding the app's lock.

- [x] **Step 1: Write the failing tests** in `tests/app/test_status_menu.py` (new)

```python
# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
"""The menu drawn from its model, and the app on the main run loop. No test here shows a
status item in the menu bar: the app's tests draw into a stand-in."""

import os
import signal
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

import pytest
from AppKit import NSApplication, NSMenu
from fakes import FakeTab, fake_output

from lector.app.control import Control
from lector.app.host import repeat
from lector.app.menu import Choice, Entry, Item, Line, Separator
from lector.app.status_menu import chooser, draw, run_app
from lector.core.engine import FakeSynth

ENTRIES = (
    Line("Not reading"),
    Separator(),
    Item("Listen to front Safari tab", "listen"),
    Item("Stop reading", "stop", enabled=False),
)


@pytest.fixture(autouse=True)
def watchdog() -> Iterator[None]:
    """Quit an app that never quits, so its test fails instead of hanging."""
    timer = threading.Timer(10, os.kill, (os.getpid(), signal.SIGINT))
    timer.start()
    yield
    timer.cancel()


def shown(nsmenu: object) -> list[tuple[str, bool, object]]:
    return [
        ("-", False, None)
        if item.isSeparatorItem()
        else (item.title(), item.isEnabled(), item.representedObject())
        for item in nsmenu.itemArray()
    ]


def test_the_menu_shows_its_lines_items_and_separators() -> None:
    nsmenu = NSMenu.alloc().init()
    nsmenu.setAutoenablesItems_(False)
    draw(nsmenu, ENTRIES, chooser(lambda _: None))
    assert shown(nsmenu) == [
        ("Not reading", False, None),
        ("-", False, None),
        ("Listen to front Safari tab", True, "listen"),
        ("Stop reading", False, "stop"),
    ]


def test_an_item_chosen_hands_its_choice_on() -> None:
    NSApplication.sharedApplication()
    chosen: list[Choice] = []
    nsmenu = NSMenu.alloc().init()
    # A menu item doesn't keep its target alive, so the test does.
    target = chooser(chosen.append)
    draw(nsmenu, ENTRIES, target)
    nsmenu.performActionForItemAtIndex_(2)
    assert chosen == ["listen"]


def test_a_menu_redrawn_with_the_same_shape_changes_its_items_where_they_stand() -> None:
    nsmenu = NSMenu.alloc().init()
    nsmenu.setAutoenablesItems_(False)
    target = chooser(lambda _: None)
    draw(nsmenu, ENTRIES, target)
    before = list(nsmenu.itemArray())
    draw(
        nsmenu,
        (
            Line("The Quiet Orchard"),
            Separator(),
            Item("Pause", "listen"),
            Item("Stop reading", "stop"),
        ),
        target,
    )
    assert list(nsmenu.itemArray()) == before
    assert shown(nsmenu)[0] == ("The Quiet Orchard", False, None)
    assert shown(nsmenu)[2:] == [("Pause", True, "listen"), ("Stop reading", True, "stop")]


def test_a_menu_redrawn_with_another_shape_is_made_again() -> None:
    nsmenu = NSMenu.alloc().init()
    nsmenu.setAutoenablesItems_(False)
    target = chooser(lambda _: None)
    draw(nsmenu, ENTRIES, target)
    draw(nsmenu, (Line("The Quiet Orchard"), Line("Finished."), *ENTRIES[1:]), target)
    assert [title for title, _, _ in shown(nsmenu)][:3] == ["The Quiet Orchard", "Finished.", "-"]


class StandIn:
    """Stands in for the status item: keeps what it is asked to draw, and lets a test
    choose from it."""

    made: StandIn | None = None

    def __init__(self, choose: Callable[[Choice], None]) -> None:
        self.choose = choose
        self.drawn: list[tuple[Entry, ...]] = []
        StandIn.made = self

    def draw(self, entries: Sequence[Entry]) -> None:
        self.drawn.append(tuple(entries))


def later(call: Callable[[], None], after_s: float) -> None:
    """Call once on the main run loop, after `after_s`."""

    def once() -> None:
        timer.invalidate()
        call()

    timer = repeat(once, after_s)


def paused_reading(tmp_path: Path, log: list[str]) -> Control:
    """The app with a voice loaded and a front tab whose reading pauses at once, so only
    quitting ends it."""
    tab = FakeTab(log=log)
    tab.press({"cmd": "toggle"})
    return Control(
        lambda _: FakeSynth(),
        lambda: tab,
        settings_file=tmp_path / "settings.json",
        reading_lock=tmp_path / "reading.lock",
        open_output=fake_output(log),
    )


def choose_later(choice: Choice, after_s: float) -> None:
    def call() -> None:
        assert StandIn.made is not None
        StandIn.made.choose(choice)

    later(call, after_s)


def test_quit_closes_the_reading_and_stops_the_app(tmp_path: Path) -> None:
    log: list[str] = []
    control = paused_reading(tmp_path, log)
    choose_later("listen", 0.1)
    choose_later("quit", 0.3)
    started = time.monotonic()
    run_app(control, StandIn)
    # Quit stopped it, not the watchdog.
    assert time.monotonic() - started < 2
    assert log == ["start", "destroy", "output closed"]
    assert StandIn.made is not None
    assert any(entries[0] == Line("The Quiet Orchard") for entries in StandIn.made.drawn)


def test_a_kill_quits_as_quit_does_and_leaves_python_s_signal_handlers(tmp_path: Path) -> None:
    log: list[str] = []
    control = paused_reading(tmp_path, log)
    choose_later("listen", 0.1)
    threading.Timer(0.3, os.kill, (os.getpid(), signal.SIGTERM)).start()
    run_app(control, StandIn)
    assert log == ["start", "destroy", "output closed"]
    # Ctrl-C reaches Python again, as it did before the app ran.
    with pytest.raises(KeyboardInterrupt):
        os.kill(os.getpid(), signal.SIGINT)
        time.sleep(1)
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_status_menu.py`
Expected: FAIL, `ModuleNotFoundError: No module named 'lector.app.status_menu'`

- [x] **Step 3: Make the run loop's stop public** in `src/lector/app/host.py`

```diff
@@ -127,7 +127,7 @@ def run(reading: OpenReading) -> Ended:
         reading.tick()
         if reading.ended is not None:
             timer.invalidate()
-            _stop(app)
+            stop_app(app)
 
     timer = repeat(tick, TICK_S)
     interrupt = signal.signal(signal.SIGINT, lambda *_: reading.interrupt())
@@ -148,7 +148,7 @@ def repeat(call: Callable[[], None], interval_s: float) -> Any:
     return timer
 
 
-def _stop(app: Any) -> None:
+def stop_app(app: Any) -> None:
     """Make `app.run()` return. `stop:` takes effect only once the app handles another
     event, so post one."""
     app.stop_(None)
```

- [x] **Step 4: Implement** in `src/lector/app/status_menu.py` (new)

```python
# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
"""Lector in the menu bar: a status item whose menu is drawn from the app's state, and the
main run loop the app runs on until it quits.

The app is ticked every 40 ms while it has something to do, in the common modes, so the
tick and the menu's first lines go on while the menu is open; with nothing to do there is
no timer, so an idle Lector doesn't wake the Mac. Ctrl-C and a kill, such as launchd's at
logout, quit as Quit does, closing any reading first. They reach the app through a Mach
port on the run loop, which wakes it as a timer would; Python's own signal handler would
wait for the next timer to run.
"""

import signal
import traceback
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSImage,
    NSMenu,
    NSMenuItem,
    NSStatusBar,
    NSVariableStatusItemLength,
)
from Foundation import NSObject
from PyObjCTools import MachSignals

from lector.app.control import Control
from lector.app.host import TICK_S, repeat, stop_app
from lector.app.menu import Choice, Entry, Item, Line, Separator, menu

# The status item's icon, an SF Symbol, until Lector has an icon of its own.
ICON = "speaker.wave.2"
QUIT_SIGNALS = (signal.SIGINT, signal.SIGTERM)


class StatusMenu(Protocol):
    def draw(self, entries: Sequence[Entry]) -> None: ...


class Chooser(NSObject):
    """The target of the menu's items: hands each choice on to `choose`."""

    def chosen_(self, item: Any) -> None:
        self.choose(item.representedObject())


def chooser(choose: Callable[[Choice], None]) -> Any:
    target = Chooser.alloc().init()
    target.choose = choose
    return target


class StatusItem:
    """Lector's status item in the menu bar, with its menu."""

    def __init__(self, choose: Callable[[Choice], None]) -> None:
        # Kept here, since a menu item doesn't keep its target alive.
        self._chooser = chooser(choose)
        self._menu = NSMenu.alloc().init()
        # Each item is enabled or not as the menu's model says.
        self._menu.setAutoenablesItems_(False)
        icon = NSImage.imageWithSystemSymbolName_accessibilityDescription_(ICON, "Lector")
        # A template image is drawn in the menu bar's colour, light or dark.
        icon.setTemplate_(True)
        self._item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        self._item.button().setImage_(icon)
        self._item.setMenu_(self._menu)
        self._shown: tuple[Entry, ...] = ()

    def draw(self, entries: Sequence[Entry]) -> None:
        if tuple(entries) != self._shown:
            draw(self._menu, entries, self._chooser)
            self._shown = tuple(entries)


def draw(nsmenu: Any, entries: Sequence[Entry], target: Any) -> None:
    """Make the menu show the entries. While it holds the same kinds of entry in the same
    places, its items are changed where they stand, so an open menu updates in place."""
    items = list(nsmenu.itemArray())
    if [_kind(entry) for entry in entries] != [_shown_kind(item) for item in items]:
        nsmenu.removeAllItems()
        items = [_new_item(entry, target) for entry in entries]
        for item in items:
            nsmenu.addItem_(item)
    for item, entry in zip(items, entries, strict=True):
        match entry:
            case Line(text):
                _set_title(item, text)
            case Item(title, choice, enabled):
                _set_title(item, title)
                item.setRepresentedObject_(choice)
                item.setEnabled_(enabled)
            case Separator():
                pass


def run_app(
    control: Control, status_menu: Callable[[Callable[[Choice], None]], StatusMenu] = StatusItem
) -> None:
    """Show Lector in the menu bar and run the main run loop until Quit, Ctrl-C or a kill."""
    app = NSApplication.sharedApplication()
    # No Dock icon and no menu bar of its own.
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    timer: Any = None

    def refresh() -> None:
        nonlocal timer
        shown.draw(menu(control.state))
        if control.busy and timer is None:
            timer = repeat(tick, TICK_S)
        elif not control.busy and timer is not None:
            timer.invalidate()
            timer = None

    def tick() -> None:
        # An exception out of a run-loop timer would stop it for good, without a word.
        try:
            control.tick()
            refresh()
        except Exception:
            traceback.print_exc()

    def choose(choice: Choice) -> None:
        control.choose(choice)
        if choice == "quit":
            stop()
        else:
            refresh()

    def stop() -> None:
        if timer is not None:
            timer.invalidate()
        stop_app(app)

    def quit_on(_signal: int) -> None:
        control.quit()
        stop()

    shown = status_menu(choose)
    handlers = {number: signal.getsignal(number) for number in QUIT_SIGNALS}
    for number in QUIT_SIGNALS:
        MachSignals.signal(number, quit_on)
    try:
        refresh()
        app.run()
    finally:
        # Python's own handlers, which the Mach port's replaced.
        for number, handler in handlers.items():
            if handler is not None:
                signal.signal(number, handler)


def _kind(entry: Entry) -> str:
    return type(entry).__name__


def _shown_kind(item: Any) -> str:
    if item.isSeparatorItem():
        return "Separator"
    return "Line" if item.action() is None else "Item"


def _new_item(entry: Entry, target: Any) -> Any:
    if isinstance(entry, Separator):
        return NSMenuItem.separatorItem()
    if isinstance(entry, Line):
        item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("", None, "")
        item.setEnabled_(False)
        return item
    item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("", "chosen:", "")
    item.setTarget_(target)
    return item


def _set_title(item: Any, title: str) -> None:
    if item.title() != title:
        item.setTitle_(title)
```

- [x] **Step 5: Write the failing tests for `lector app`** in `tests/test_cli.py`

```diff
@@ -2,6 +2,7 @@ import io
 import json
 import subprocess
 import sys
+import time
 from collections.abc import Callable
 from dataclasses import dataclass, field, replace
 from pathlib import Path
@@ -10,7 +11,8 @@ import pytest
 from sounddevice import PortAudioError
 
 from lector import cli
-from lector.app.lock import one_reading
+from lector.app.control import Control
+from lector.app.lock import one_app, one_reading
 from lector.app.menu import status_line
 from lector.app.reader import Ended, Reason
 from lector.app.settings import DEFAULTS, Loaded, load
@@ -81,11 +83,15 @@ def test_no_status_line_is_drawn_when_the_output_is_not_a_terminal() -> None:
 
 def test_read_takes_the_voice_the_speed_and_when_changes_apply() -> None:
     given = parse_args(["read", "--voice", "bf_emma", "--speed", "1.25", "--changes", "now"])
-    assert given == {"voice": "bf_emma", "speed": 1.25, "changes": "now"}
+    assert given == ("read", {"voice": "bf_emma", "speed": 1.25, "changes": "now"})
 
 
 def test_read_leaves_out_what_it_is_not_given() -> None:
-    assert parse_args(["read", "--speed", "1.25"]) == {"speed": 1.25}
+    assert parse_args(["read", "--speed", "1.25"]) == ("read", {"speed": 1.25})
+
+
+def test_app_takes_nothing() -> None:
+    assert parse_args(["app"]) == ("app", {})
 
 
 @pytest.mark.parametrize(
@@ -132,7 +138,8 @@ class FakeTab:
 
 @dataclass
 class Lector:
-    """`lector read` with Safari, Kokoro and the reading itself stood in for."""
+    """`lector read` and `lector app` with Safari, Kokoro, the reading and the menu bar
+    stood in for."""
 
     tab: FakeTab = field(default_factory=FakeTab)
     ended: Ended | BaseException = field(default_factory=lambda: Ended("finished"))
@@ -167,11 +174,21 @@ class Lector:
             raise self.ended
         return self.ended
 
+    def run_app(self, control: Control) -> None:
+        self.calls.append(("run_app",))
+        deadline = time.monotonic() + 5
+        while control.state.voice == "loading":
+            assert time.monotonic() < deadline, "the voice never loaded"
+            control.tick()
+            time.sleep(0.002)
+
 
 @pytest.fixture
 def lector(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Lector:
     stand_in = Lector()
     monkeypatch.setattr(cli, "READING_LOCK", tmp_path / "reading.lock")
+    monkeypatch.setattr(cli, "APP_LOCK", tmp_path / "app.lock")
+    monkeypatch.setattr(cli, "run_app", stand_in.run_app)
     monkeypatch.setattr(cli, "SETTINGS_FILE", tmp_path / "settings.json")
     monkeypatch.setattr(cli.SafariTab, "front", lambda: stand_in.front())
     monkeypatch.setattr(cli, "load_voice", stand_in.load_voice)
@@ -361,3 +378,19 @@ def test_the_voice_loads_without_torch_talking_about_itself() -> None:
     if result.returncode == NOT_DOWNLOADED_STATUS:
         pytest.skip("Kokoro's weights aren't downloaded")
     assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
+
+
+def test_app_puts_lector_in_the_menu_bar_with_the_saved_voice(lector: Lector) -> None:
+    cli.SETTINGS_FILE.write_text(json.dumps(SAVED))
+    assert main(["app"]) == 0
+    # The voice loads on its own thread, as the app starts running.
+    assert sorted(lector.calls) == [("load_voice", "bf_emma"), ("run_app",)]
+
+
+def test_a_second_copy_of_the_app_quits_at_once(
+    lector: Lector, capsys: pytest.CaptureFixture[str]
+) -> None:
+    with one_app(cli.APP_LOCK):
+        assert main(["app"]) == 1
+    assert capsys.readouterr().err == "Lector is already running.\n"
+    assert lector.calls == []
```

- [x] **Step 6: Run them and watch them fail**

Run: `uv run pytest tests/test_cli.py`
Expected: FAIL, 3 failed and 22 errors: the three `parse_args` tests, which get a dict where they expect a pair, and every test using the `lector` fixture, with `AttributeError: <module 'lector.cli' …> has no attribute 'APP_LOCK'`

- [x] **Step 7: Implement** in `src/lector/cli.py`

```diff
@@ -1,7 +1,8 @@
-"""`lector read`: reads the front Safari tab aloud, with a status line in the terminal.
+"""Lector's commands: `lector app` puts Lector in the menu bar, and `lector read` reads the
+front Safari tab aloud, with a status line in the terminal.
 
-It starts from the saved settings, and a speed changed during the reading is saved for
-the next. The settings given on the command line are for that run only.
+Both start from the saved settings, and a speed changed during a reading is saved for the
+next. The settings given to `lector read` on the command line are for that run only.
 """
 
 import argparse
@@ -15,8 +16,16 @@ from typing import Any, TextIO
 
 from sounddevice import PortAudioError
 
+from lector.app.control import Control
 from lector.app.host import read
-from lector.app.lock import READING_LOCK, AlreadyReading, one_reading
+from lector.app.lock import (
+    APP_LOCK,
+    READING_LOCK,
+    AlreadyReading,
+    AlreadyRunning,
+    one_app,
+    one_reading,
+)
 from lector.app.menu import status_line
 from lector.app.reader import Ended, ending
 from lector.app.settings import (
@@ -27,6 +36,7 @@ from lector.app.settings import (
     speed_problem,
     voice_problem,
 )
+from lector.app.status_menu import run_app
 from lector.core.engine import KokoroNotDownloaded, KokoroSynth
 from lector.core.session import MAX_SPEED, MIN_SPEED, Reading, ReadingSettings
 from lector.safari.bridge import SafariError, SafariTab
@@ -45,8 +55,11 @@ _INTERRUPTED = 130
 
 
 def main(argv: Sequence[str] | None = None) -> int:
-    """`lector read`: read the front Safari tab aloud. Answers the exit status."""
-    given = parse_args(argv)
+    """Run the command given: `lector app`, or `lector read` to read the front Safari tab
+    aloud. Answers the exit status."""
+    command, given = parse_args(argv)
+    if command == "app":
+        return _app()
     try:
         # One page is read at a time, by the app or here.
         with one_reading(READING_LOCK):
@@ -63,6 +76,19 @@ def main(argv: Sequence[str] | None = None) -> int:
         return _failed(str(error))
 
 
+def _app() -> int:
+    """Lector in the menu bar, until it quits. Answers the exit status."""
+    try:
+        with one_app(APP_LOCK):
+            control = Control(
+                load_voice, SafariTab.front, settings_file=SETTINGS_FILE, reading_lock=READING_LOCK
+            )
+            run_app(control)
+            return 0
+    except AlreadyRunning as error:
+        return _failed(str(error))
+
+
 def _read(settings: ReadingSettings, remember: Callable[[Reading], None]) -> int:
     """Read the front Safari tab with these settings, giving `remember` the reading after
     every tick. Answers the exit status."""
@@ -113,11 +139,13 @@ def load_voice(voice: str) -> KokoroSynth:
         return KokoroSynth(voice)
 
 
-def parse_args(argv: Sequence[str] | None = None) -> dict[str, Any]:
-    """The settings given on the command line, by name; one not given is left out, so the
-    saved one is used. Exits with a usage message, status 2, for anything it can't use."""
+def parse_args(argv: Sequence[str] | None = None) -> tuple[str, dict[str, Any]]:
+    """The command given, and the settings given with it by name; one not given is left
+    out, so the saved one is used. Exits with a usage message, status 2, for anything it
+    can't use."""
     parser = argparse.ArgumentParser(prog="lector", description="Reads Safari articles aloud.")
     commands = parser.add_subparsers(dest="command", required=True)
+    commands.add_parser("app", help="put Lector in the menu bar, until it is quit")
     command = commands.add_parser("read", help="read the front Safari tab aloud")
     command.add_argument("--voice", type=_voice, help="default: the voice last used")
     command.add_argument(
@@ -130,8 +158,10 @@ def parse_args(argv: Sequence[str] | None = None) -> dict[str, Any]:
         " default: as last set",
     )
     args = parser.parse_args(argv)
+    if args.command == "app":
+        return "app", {}
     given = {"voice": args.voice, "speed": args.speed, "changes": args.changes}
-    return {name: value for name, value in given.items() if value is not None}
+    return "read", {name: value for name, value in given.items() if value is not None}
 
 
 class StatusLine:
```

- [x] **Step 8: Run the gates**

Run: the six gates
Expected: 728 passed and 16 expected failures; ruff clean; 89 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files

- [x] **Step 9: Commit (owner)** — `Put Lector in the menu bar with lector app: a status item drawn from the app's state, ticked while something is going, quit by its menu, Ctrl-C or a kill`

## Task 5b: Quit doesn't wait for the sentence being made, and the log names the audio output

Added after the owner's walk of Task 6 (2026-12-17). Three findings: Quit paused noticeably; the first launch played through the laptop speakers and ignored the system volume while headphones were the selected output (not reproduced; its home is the audio-changes slice); and Previous sentence restarts rather than going back (pinned to the on-page controls phase). This task is the first and the diagnostic half of the second.

**The pause, measured in scratch (2026-12-17).** Closing a silent output stream takes 0.11 s whether stopped or aborted; the process's exit with Kokoro loaded takes 0.47 s; `Engine.close` joined the worker, which was making a sentence, and took 1.32 s, 0.93 s and 0.32 s when called 0.05 s, 0.4 s and 1.0 s after a request. The join is right when a reading is replaced, since the next reading uses the same synth, but wrong on Quit, where nothing will. Exiting while the daemon worker was inside Kokoro was clean: 8 runs, status 0, nothing on standard error, 0.47 s each.

**The device line.** `Audio output: MacBook Pro Speakers (PortAudio knows of: MacBook Pro Speakers, …)` goes to the app's log (standard error until the install slice gives it a file) as each reading opens. PortAudio reads its device list when it starts, so a stale list would show a device missing from it.

Scratch commit `aefb35b`: 733 passed and 16 expected failures; ruff clean; 89 files already formatted; basedpyright 0 errors. Single mutations, each caught for its reason: Quit not abandoning (took over 2 s), `close` still joining, no log line, and the line without the known outputs.

- [x] **Step 1: `src/lector/core/engine.py`.** `Engine.abandon`: stop the worker without waiting for the sentence it is making. A later `close` (the reading's exit stack) then doesn't wait either. The worker is a daemon thread, so the exit doesn't wait for it.

```diff
diff --git a/src/lector/core/engine.py b/src/lector/core/engine.py
index e47340d..d3d056a 100644
--- a/src/lector/core/engine.py
+++ b/src/lector/core/engine.py
@@ -153,4 +153,5 @@ class Engine:
         self._wanted: tuple[Rendition, ...] = ()
         self._closed = False
+        self._abandoned = False
         self._failure: tuple[Rendition, Exception] | None = None
         # Guards everything above, and wakes the worker when it changes.
@@ -182,9 +183,19 @@ class Engine:
 
     def close(self) -> None:
-        """Stop the worker, waiting for the sentence it is making."""
+        """Stop the worker, waiting for the sentence it is making (unless abandoned)."""
         with self._changed:
             self._closed = True
             self._changed.notify()
-        self._worker.join()
+        if not self._abandoned:
+            self._worker.join()
+
+    def abandon(self) -> None:
+        """Stop the worker without waiting for the sentence it is making, for a process that
+        is about to exit: the worker is a daemon thread, so the exit doesn't wait for it
+        either. Nothing else may use the synth afterwards, and a later `close` doesn't wait."""
+        with self._changed:
+            self._abandoned = True
+            self._closed = True
+            self._changed.notify()
 
     def _work(self) -> None:
```

- [x] **Step 2: `src/lector/core/player.py`.** `describe_output`: the default output device's name and the outputs PortAudio knows of, for the log.

```diff
diff --git a/src/lector/core/player.py b/src/lector/core/player.py
index e7b6740..50d28c1 100644
--- a/src/lector/core/player.py
+++ b/src/lector/core/player.py
@@ -110,4 +110,18 @@ class Player:
 
 
+def describe_output() -> str:
+    """The output device a reading opened now would play through, and the output devices
+    PortAudio knows of, for the log: PortAudio reads its device list when it starts, so a
+    long-running app can show a device that is no longer the one macOS has chosen."""
+    import sounddevice
+
+    try:
+        default = sounddevice.query_devices(kind="output")
+        known = [d["name"] for d in sounddevice.query_devices() if d["max_output_channels"] > 0]
+    except sounddevice.PortAudioError as error:
+        return f"no audio output ({error})"
+    return f"{default['name']} (PortAudio knows of: {', '.join(known)})"
+
+
 @contextmanager
 def output(player: Player) -> Iterator[None]:
```

- [x] **Step 3: `src/lector/app/host.py`.** `OpenReading.abandon`, and the docstring's account of what closing waits for.

```diff
diff --git a/src/lector/app/host.py b/src/lector/app/host.py
index 70d95e1..5b1255b 100644
--- a/src/lector/app/host.py
+++ b/src/lector/app/host.py
@@ -59,6 +59,6 @@ class OpenReading:
     run loop. In the tick that ends it, it closes what it opened: the page (unless it has
     gone), then the audio output, which drains, then the engine, which waits for the
-    sentence it is making. The synth isn't the reading's: it outlives the reading, so the
-    next one starts without loading Kokoro again."""
+    sentence it is making, unless the app is quitting. The synth isn't the reading's: it
+    outlives the reading, so the next one starts without loading Kokoro again."""
 
     def __init__(
@@ -82,4 +82,5 @@ class OpenReading:
             engine = opened.enter_context(Engine(synth, texts))
             opened.enter_context(open_output(player))
+            self._engine = engine
             self._reader = Reader(page, engine, player, tuple(sentences), settings, after_tick)
             self._opened = opened.pop_all()
@@ -98,4 +99,8 @@ class OpenReading:
         self._reader.interrupt()
 
+    def abandon(self) -> None:
+        """Don't wait for the sentence being made when the reading closes, as the app quits."""
+        self._engine.abandon()
+
     def tick(self) -> None:
         """Move the reading on, and close it in the tick it ends. This never raises, as a
```

- [x] **Step 4: `src/lector/app/control.py`.** `quit` abandons before it interrupts, and each reading logs the audio output as it opens.

```diff
diff --git a/src/lector/app/control.py b/src/lector/app/control.py
index d7fef30..5c4bb3a 100644
--- a/src/lector/app/control.py
+++ b/src/lector/app/control.py
@@ -25,5 +25,5 @@ from lector.app.reader import Page, ending
 from lector.app.settings import Remember, load
 from lector.core.engine import Synth
-from lector.core.player import Player, output
+from lector.core.player import Player, describe_output, output
 from lector.core.session import (
     Command,
@@ -78,4 +78,5 @@ class Control:
         reading_lock: Path,
         open_output: Callable[[Player], AbstractContextManager[None]] = output,
+        describe_output: Callable[[], str] = describe_output,
         log: TextIO = sys.stderr,
     ) -> None:
@@ -84,4 +85,5 @@ class Control:
         self._reading_lock = reading_lock
         self._open_output = open_output
+        self._describe_output = describe_output
         self._log = log
         self._current: _Reading | None = None
@@ -167,4 +169,6 @@ class Control:
             return
         if current.opened is not None:
+            # The process is about to exit, so the sentence being made isn't waited for.
+            current.opened.abandon()
             current.opened.interrupt()
             # The tick that ends a reading closes what it opened.
@@ -224,4 +228,5 @@ class Control:
 
     def _open(self, current: _Reading) -> None:
+        print(f"Audio output: {self._describe_output()}", file=self._log, flush=True)
         try:
             current.opened = OpenReading(
```

- [x] **Step 5: `tests/core/test_engine.py`.** The abandoned engine returns at once from `close`.

```diff
diff --git a/tests/core/test_engine.py b/tests/core/test_engine.py
index 6960bd4..570f42b 100644
--- a/tests/core/test_engine.py
+++ b/tests/core/test_engine.py
@@ -152,4 +152,19 @@ def test_closing_waits_for_the_sentence_being_made_and_starts_no_more() -> None:
 
 
+def test_an_abandoned_engine_does_not_wait_for_the_sentence_being_made() -> None:
+    synth = GatedSynth()
+    engine = Engine(synth, TEXTS)
+    engine.request(Synthesize(rendition(0), (rendition(1),)))
+    synth.wait_until_started()
+    abandoning = threading.Thread(target=lambda: (engine.abandon(), engine.close()))
+    abandoning.start()
+    abandoning.join(1)
+    assert not abandoning.is_alive()
+    synth.let_through(1)
+    time.sleep(0.05)
+    # The sentence in hand is finished, and no other is started.
+    assert spoken(synth) == [TEXTS[0]]
+
+
 def test_the_least_recently_used_speech_is_dropped_past_the_cache_size() -> None:
     with Engine(FakeSynth(), TEXTS, cache_size=2) as engine:
```

- [x] **Step 6: `tests/core/test_player.py`.** `describe_output`, with `sounddevice.query_devices` stood in for, for the normal and the no-output case.

```diff
diff --git a/tests/core/test_player.py b/tests/core/test_player.py
index 3fa5aaa..fabe178 100644
--- a/tests/core/test_player.py
+++ b/tests/core/test_player.py
@@ -6,5 +6,5 @@ import pytest
 
 from lector.core.engine import SAMPLE_RATE, FakeSynth, Speech
-from lector.core.player import BLOCK_FRAMES, Player, PlayerError, output
+from lector.core.player import BLOCK_FRAMES, Player, PlayerError, describe_output, output
 from lector.core.session import Rendition
 
@@ -174,2 +174,29 @@ def test_plays_silence_through_the_default_output_device() -> None:
             time.sleep(0.01)
     assert player.position_s == silence.duration_s == 0.2
+
+
+def test_the_output_described_is_the_default_one_with_the_outputs_known(
+    monkeypatch: pytest.MonkeyPatch,
+) -> None:
+    sounddevice = pytest.importorskip("sounddevice")
+    speakers = {"name": "MacBook Pro Speakers", "max_output_channels": 2}
+    headphones = {"name": "Headphones", "max_output_channels": 2}
+    microphone = {"name": "MacBook Pro Microphone", "max_output_channels": 0}
+
+    def query_devices(device: None = None, kind: str | None = None) -> object:
+        return headphones if kind == "output" else [microphone, speakers, headphones]
+
+    monkeypatch.setattr(sounddevice, "query_devices", query_devices)
+    assert describe_output() == (
+        "Headphones (PortAudio knows of: MacBook Pro Speakers, Headphones)"
+    )
+
+
+def test_no_output_device_is_described_as_such(monkeypatch: pytest.MonkeyPatch) -> None:
+    sounddevice = pytest.importorskip("sounddevice")
+
+    def query_devices(device: None = None, kind: str | None = None) -> object:
+        raise sounddevice.PortAudioError("Error querying device -1")
+
+    monkeypatch.setattr(sounddevice, "query_devices", query_devices)
+    assert describe_output() == "no audio output (Error querying device -1)"
```

- [x] **Step 7: `tests/app/test_control.py`.** `StuckSynth` and `Voice.synth`; Quit not waiting; the log line.

```diff
diff --git a/tests/app/test_control.py b/tests/app/test_control.py
index c5953c8..f86a13b 100644
--- a/tests/app/test_control.py
+++ b/tests/app/test_control.py
@@ -15,9 +15,23 @@ from lector.app.control import Control
 from lector.app.lock import one_reading
 from lector.app.menu import State
-from lector.core.engine import FakeSynth, KokoroNotDownloaded, Synth
+from lector.core.engine import FakeSynth, KokoroNotDownloaded, Speech, Synth
 from lector.safari.bridge import SafariError
 from lector.safari.contract import InitAnswer
 
 
+class StuckSynth(FakeSynth):
+    """Takes five seconds over each sentence, unless it is released."""
+
+    def __init__(self) -> None:
+        super().__init__()
+        self.started = threading.Event()
+        self.release = threading.Event()
+
+    def synthesize(self, text: str, voice: str, speed: float) -> Speech:
+        self.started.set()
+        self.release.wait(5)
+        return super().synthesize(text, voice, speed)
+
+
 @dataclass
 class Voice:
@@ -27,4 +41,5 @@ class Voice:
     failure: Exception | None = None
     loaded: list[str] = field(default_factory=list)
+    synth: Synth = field(default_factory=FakeSynth)
 
     def load(self, voice: str) -> Synth:
@@ -33,5 +48,5 @@ class Voice:
         if self.failure is not None:
             raise self.failure
-        return FakeSynth()
+        return self.synth
 
 
@@ -76,4 +91,5 @@ class Lector:
             reading_lock=self.reading_lock,
             open_output=fake_output(self.log),
+            describe_output=lambda: "Test Speakers",
             log=self.said,
         )
@@ -297,4 +313,30 @@ def test_quit_closes_a_reading_in_order_at_once(lector: Lector) -> None:
 
 
+def test_quit_does_not_wait_for_the_sentence_being_made(lector: Lector) -> None:
+    stuck = StuckSynth()
+    lector.voice.synth = stuck
+    control = lector.start()
+    lector.tab()
+    control.choose("listen")
+    control.tick()
+    assert stuck.started.wait(5), "no sentence was started"
+    began = time.monotonic()
+    try:
+        control.quit()
+        assert time.monotonic() - began < 2
+    finally:
+        stuck.release.set()
+    assert lector.log == ["start", "destroy", "output closed"]
+    assert lector.lock_is_free()
+
+
+def test_each_reading_logs_the_audio_output_it_opens(lector: Lector) -> None:
+    control = lector.start()
+    lector.tab()
+    control.choose("listen")
+    control.tick()
+    assert lector.said.getvalue() == "Audio output: Test Speakers\n"
+
+
 def test_an_error_the_reading_did_not_expect_is_said_and_written_out(lector: Lector) -> None:
     control = lector.start()
```

- [x] **Step 8: Run the gates**

Run: the six gates
Expected: 733 passed and 16 expected failures; ruff clean; 89 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files

- [x] **Step 9: Commit (owner)** — `Quit without waiting for the sentence being made, and log the audio output each reading opens`

## Task 6: The owner's walk, and the docs

The README gains `lector app`; then the owner checks the slice's done-when in their own Safari, and runs the smoke script, since the bridge's `start` changed. The agent lists every step in the chat turn (AGENTS.md); the steps are recorded here so the Result note can cite them.

- [x] **Step 1: Add `lector app` to the README** (agent), with what it does until the install slice: run from a terminal, Ctrl-C or Quit to stop, messages in the menu and on standard error.

- [x] **Step 2: The walk (owner)**, with an article open in Safari:

1. `uv run lector app`. A speaker icon appears in the menu bar. Its menu says "Not reading" and "Loading the voice…" for a few seconds, then only "Not reading".
2. Choose **Listen to front Safari tab**. The article is read from its first sentence, highlighted; the menu's first lines are its title and "Sentence 1 of N · 1.10× · af_heart" (the saved speed and voice).
3. **Judge:** hold the menu open for a few sentences. Does the sentence count go up while it is open?
4. Choose **Pause**: the voice stops and the item says "Resume"; choose **Resume**: it carries on.
5. Choose **Next sentence**, then **Previous sentence**: the reading moves on one, then back.
6. Choose **Stop reading**: the voice stops, the highlight goes, and the menu says "Not reading" and "Stopped.".
7. Bring another article's tab to the front and choose **Listen** again: it starts within a moment, with no "Loading the voice…" (Kokoro wasn't loaded again).
8. While it reads, bring the first article's tab to the front and choose **Read front tab instead**: the second stops and the first is read from its first sentence.
9. In a second terminal, `uv run lector read`: refused with "Lector is already reading a page.", status 1.
10. Choose **Quit Lector** while it reads: the voice stops, the highlight goes, the icon leaves the menu bar, and the first terminal's prompt returns.
11. `uv run lector app` again, and in the second terminal `uv run lector app`: "Lector is already running.", status 1.
12. Ctrl-C in the first terminal: the icon goes and the prompt returns.

- [x] **Step 3: The smoke script (owner):** `uv run python scripts/smoke_safari.py`. It opens its own Safari window, checks the answer (title included), the highlight and a silent reading, and closes its window; it ends "Smoke test passed."

## Task 7: Close out the slice

- [x] Review the slice's diffs end to end (agent)
- [x] Amend the spec where the plan deviated from its letter, and record what was built: §4.1's contract and lock notes, §5.2's menu as built, §9's menu-slice question (agent)
- [x] Write the slice index's Result note and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase3-slice3-menu-bar-app`

## Done when

In the owner's Safari, the menu reads an article from its start to Stop reading, then another, without Kokoro loading again (walk steps 1–7), the rest of the walk goes as listed, and the smoke script passes; all gates green: 728 passed and 16 expected failures; ruff clean; 89 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files

## Self-review

- **Spec coverage:** the index's Introduces line, item by item: `lector app` (Task 5); the app's lock (Task 2); Kokoro on a worker thread with "Loading the voice…" (Tasks 3 and 4); the status item with a placeholder icon and the menu as a pure function of the app's state, drawn by AppKit (Tasks 3 and 5); now playing from `InitAnswer`'s `title`, both sides and the example (Task 1); Listen/Pause, Stop reading, next and previous sentence, Read front tab instead, Quit through `stop:` (Tasks 4 and 5). Its Tests line: the menu's model for idle, loading, reading, paused and a pending value (`test_menu.py`); menu actions becoming commands the reading takes at its next tick (`test_control.py`'s pause, next and previous tests); `title` through the contract (`test_contract.py`, `test_page_script.py`); Quit closing a reading in order (`test_control.py`, `test_status_menu.py`); the second copy quitting (`test_lock.py`, `test_cli.py`).
- **The spec's §9 question for this slice:** the menu's first lines are redrawn while it is open by the common-mode tick (decision 3), checked by the owner in walk step 3. The slider and the voice list are slice 10's, as the index has it.
- **Placeholders:** none; every step has its code, and every Expected line was observed.
- **Names across tasks:** `InitAnswer` (Task 1) is what `Tab.start` answers in Task 4; `State`, `Choice` and `Voice` (Task 3) are what `Control` builds and takes (Task 4) and `status_menu` draws and passes (Task 5); `ending` (Task 4) replaces the CLI's `_ENDINGS`; `stop_app` (Task 5) replaces `host._stop`.
- **Deferred, with homes:** the shortcuts beside the menu's items, with the shortcuts (slice 4); notifications for the menu's messages (slice 5); the log file, and checking for App Nap once Lector runs as an app outside a terminal (slice 6); `scripts/check_offline.py` covering the app's warm start (exit criterion 6), which needs a way to start the app headless, to slice 6 with the other `scripts/` work there; the icon and the menu's words (slice 9); the voice, speed and "when changes apply" in the menu, and checking the saved voice against the downloaded ones (slice 10).
- **The index's stale numbers** (its Conventions and slice 3 entry still say "slice 8" for the icon and "slice 7" for the Safari setting, from before the security review was moved ahead of them) are corrected with this plan's commit.
