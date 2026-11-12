# Lector Phase 1 · Slice 7 — Safari bridge and `lector read`: Implementation Plan

This slice connects everything built so far to Safari. A `SafariTab` drives one tab through in-process `NSAppleScript` and implements the reader's `Page`. `lector read` finds the front tab, puts the page script in it, loads Kokoro, and runs the reading, with a status line in the terminal. A smoke script checks the bridge and the page script in real Safari, in a window of its own. The phase's exit walk, chaining operations across slices, is the close-out slice's.

Source of truth for the design is [the spec](../specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md) §4.1, §4.3, §5 and §9; the slice's scope is the Slice 7 entry in [the index](2026-11-07-lector-phase1-slices.md).

Branch: `phase1-slice7-bridge`, off `main` at `b835394`.

## Global constraints

- **Files touched, and only these:** `src/lector/safari/bridge.py` (new), `tests/safari/test_bridge.py` (new), `src/lector/app/reader.py`, `src/lector/app/host.py`, `tests/app/test_reader.py`, `tests/app/test_host.py`, `src/lector/cli.py` (new), `tests/test_cli.py` (new), `pyproject.toml`, `scripts/smoke_safari.py` (new); and, for the repaint fix the listening run called for (Task 6), `page/page_script.ts` and `tests/page/test_page_script.py`. The agent edits and commits the docs: this plan, the slice index, the spec, the roadmap, the README and `AGENTS.md`.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`). Each task is its own commit, and the commit is the owner's.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in plan order. Where a task changes several separate regions of a file, the agent applies them as one write of the whole file, checked byte-identical to the scratch copy first (`cmp`, which also catches a `\u2028` escape written as the real character).
- **No dependency added, and `uv.lock` doesn't change.** The console script is a `[project.scripts]` entry. No permission-file changes: every new path sits under `src/`, `tests/` or `scripts/`, which both files already gate.
- **Safari is touched only by the agent's smoke script, in a window it opens and closes**, and by the owner's listening run in Task 7. Nothing plays sound except that listening run: the smoke script's reading is the fake synth's silence.

## Decisions made before planning

Agreed with the owner on 2026-11-11, on the agent's recommendations, after a research pass in real Safari 27.2 (macOS 15.8.2) in a window of the agent's own. M is mechanism, B is behaviour, T is testing.

1. **M1. How the bridge tells that the page has gone.** Every call goes through a wrapper that answers `gone` when `window.__lector` is missing or holds another reading's token, which covers a reload and a navigation. Safari's error **-1728** ("Can't get tab 2 of window id 166246."), which a closed tab, a closed window and an out-of-range tab index all gave, also means gone. Every other Safari error ends the reading as failed with Safari's message, so a permission problem or a hang never reads as "the page went away". The wrapper also catches an error thrown in the page and answers its message, because Safari answers an empty "missing value" for `undefined`, `null`, a thrown error and a syntax error alike.
2. **M2. The JavaScript goes into an AppleScript string literal**, with `\` and `"` escaped, compiled per call. A tick call cost 2.6 ms at the median and 19 ms at worst in the research pass, compile included. Rejected: one compiled script taking the JavaScript as an Apple event parameter, which avoids escaping but adds PyObjC machinery with no measured need.
3. **M3. `lector read` finds the tab, puts the page script in it and calls `init` before loading Kokoro. This reverses the order in spec §5.** It reads the tab that was in front when the command was given, not whichever is in front 5 s later, and a Safari problem (Apple Events off, no window, no article) shows in under a second, not after the load. The cost: the page script sits in the page during the load, so the command destroys it in a `finally`, and `SafariTab.destroy` acts only on its first call. Task 7 amends spec §5.
4. **M4. `lector read` refuses when Safari isn't running** (`(application "Safari" is running) as text`, which doesn't launch it), since a `tell application "Safari"` would launch it.
5. **B1. The status line** reads `sentence 12 of 307 · 1.10× · af_heart · paused`, with a speed or voice that waits for the next sentence shown as `1.10× → 1.15×`. It is redrawn in place (`\r` and clear-to-end), only when it changes and only on a terminal. `read` gains an `after_tick` callback for it. Rejected: redrawing from inside the page's `tick`, which draws the state before that tick's keys took effect.
6. **B2. Endings and exit codes:**

   | Ending | Message | Exit code |
   | --- | --- | --- |
   | The last sentence | `Finished.` | 0 |
   | The page went away | `The page went away.` | 0 |
   | Ctrl-C, during the reading or the load | `Stopped.` | 130 |
   | A failed reading | `Reading failed: <message>` | 1 |
   | Before the reading: no Safari, no window, a Safari error, no article, Kokoro not downloaded, no audio output | one line naming it | 1 |

7. **B3. Kokoro's load is quieted by exact message**, during the load only: torch's three warnings (an LSTM's dropout, `weight_norm`'s deprecation, `torch.jit.script` on Python 3.14+) and `torch.distributed`'s "Redirects are currently not supported in MacOs." log line. A new warning still shows.
8. **B4. `--voice` must start with `a` or `b`**, checked before anything else runs (a `j…` voice raised `AssertionError` in kokoro and a `z…` voice `ModuleNotFoundError`). `--speed` outside 0.5–2.0 is refused, not quietly clamped as the session would. A well-formed but unknown name, such as `af_nope`, still gets Kokoro's "isn't fully downloaded" message after the load, which misleads for a typo. That is accepted here: the list of voices belongs to the any-article phase's voice menu, which needs one anyway (Task 7 re-homes it).
9. **T1. Bridge tests need no Safari.** They pass `SafariTab` a stand-in for the AppleScript runner that reads the JavaScript back out of the string literal through real `NSAppleScript` and runs it in a Playwright WebKit page holding the real page script. Error cases use stand-ins that raise. A separate test round-trips awkward strings, and the whole page script, through a real `NSAppleScript` `return "…"`.
10. **T2. Command tests**: the status line is a pure function, tested directly; `main` is tested with the tab, the voice loader and `read` stood in for through `monkeypatch`.
11. **T3. The smoke script** opens its own Safari window on the article fixture and checks:
    - `init` matches `tests/contract/init-answer.json`, and the highlight covers the right sentence with the adopted sheet's rule;
    - a silent reading with the fake synth runs to `finished` through the real audio output, timing Safari's answers;
    - the page is byte-identical afterwards;
    - a reload, then a closed window, each answer `gone`.

    Then it closes its window. It doesn't press ⌥-keys: that takes an Accessibility grant, which is the owner's to give, and would type into whatever window is in front. The owner's listening run checks the keys.

### Deviations found in scratch, disclosed here

- **D1. An empty answer means gone.** In real Safari, a tick sent the moment after `close window` got Safari's empty answer, not -1728: the window is still addressable while it closes, but its page no longer runs JavaScript. The wrapper answers text whenever it runs, so an empty answer means the page didn't run it. `tick` answers `GONE` for it, and `destroy` does nothing. A page script that doesn't load (`"ok"` not answered) is still an error.
- **D2. `after_tick` is called inside `Reader.tick`'s `try`**, not by the host's timer block, so an error in it (say, writing to a closed terminal) ends the reading as failed and is raised once everything is closed, like any other unexpected error, instead of silently stopping the timer. `read` passes it to the `Reader`.
- **D3. Bad arguments exit with argparse's usage line and status 2**, the convention for usage errors, not the 1 that B2 gives problems found after parsing.
- **D4. `tests/test_cli.py` must not import `huggingface_hub`.** A first draft imported it to skip when the weights were absent. Collected before the real-Kokoro tests, that import read `HF_HUB_OFFLINE` before `KokoroSynth` set it, and the network test in `tests/core/test_kokoro.py` then saw four lookups of `huggingface.co` and failed. The quiet-load test now runs entirely in a subprocess and skips on its exit status. Task 7 records this in AGENTS.md's stack notes.
- **D5. `lector.cli` imports `sounddevice` at the top**, to catch `PortAudioError`, so `lector --help` starts PortAudio too. It costs nothing noticeable; the player's own lazy import is still what keeps `lector.core` free of a device at import.

### Found by the owner's listening run, 2026-11-12

- **D6. Safari doesn't repaint a custom highlight whose registry entry is replaced or deleted.** In the listening run the status line and the page's registry both followed the reading, but after a jump or a big speed change old sentences stayed yellow until a scroll or a click repainted the page. The page script was calling `CSS.highlights.set(name, new Highlight(range))` per sentence and `CSS.highlights.delete(name)` for none. An eyes-on probe in the agent's own Safari 27.2 window, with the owner watching, isolated it (Playwright's WebKit can't show it, since the tests read the registry, not the screen):

  | Way of moving the highlight | What Safari painted |
  | --- | --- |
  | A new `Highlight` per sentence (the page script) | The first sentence only, and it stayed after `destroy` until a focus change |
  | The same, plus an ordinary page change each step (the background colour) | Correct: old cleared, new lit |
  | The same, plus re-applying the adopted sheet's rule | Each new sentence lit, but no old one ever cleared |
  | **One `Highlight`, `clear()` then `add()`** | **Correct, twice; `clear()` alone cleared the last sentence** |

  This is the class of WebKit invalidation bug in [259897](https://bugs.webkit.org/show_bug.cgi?id=259897) and [266250](https://bugs.webkit.org/show_bug.cgi?id=266250). The prototype hid it because it scrolled to every sentence. **Fix (Task 6):** the page script registers one `Highlight` when it loads, empties and refills it per sentence, and empties it in `destroy` before deleting the entry. Agreed with the owner:
  - **H1a. A sentence outside the article leaves the highlight registered and empty**, so `highlighted()` in the page tests answers `[]`, not `None`. Rejected: H1b, emptying then deleting and registering again on the way back, which is a path the probe never saw paint.
  - Rejected: an ordinary page change per step, which changes the page's DOM; re-applying the sheet's rule, which leaves old sentences lit; scrolling to each sentence, which follow-along scrolling may bring later but which only hides the bug.
- **D7. `test_destroy_leaves_another_readings_page_script` expects one highlight, not none.** The newer page script now registers its highlight on load, before any tick, so the page it leaves holds that script's entry. The test's point, that the old reading's `destroy` doesn't touch the newer script, now shows in the count as well.

Names introduced here: in `lector.safari.bridge`, `SafariTab` (`front`, `start`, `tick`, `destroy`), `SafariError` (with `number`), `run_applescript`, `literal`, `NO_SUCH_OBJECT`, `Run`; in `lector.cli`, `main`, `load_voice`, `parse_args`, `status_line`, `StatusLine` (`draw`, `end`), `LANGUAGES`; `after_tick` on `Reader` and `read`; the `lector` console script; `scripts/smoke_safari.py`.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `b835394` and run there, one commit per task, in plan order, with each test file applied and seen red before its implementation. The copy was an archive of `HEAD` plus the gitignored `wheels/`, then `npm ci`, then `uv sync` with `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`. The code blocks in this plan were generated from those commits, not retyped. Each task's **Expected:** line was observed in that copy. **One translation:** `ruff format --check` counts Markdown files, and this plan file post-dates the scratch base, so the real tree reads one higher than scratch (scratch 45, 45, 47, 47, 48 → real 46, 46, 48, 48, 49).

Specifically checked, rather than assumed:

- **Real Safari 27.2**, in windows the agent opened and closed:
  - `init` on the article fixture answers exactly `tests/contract/init-answer.json`, so `Intl.Segmenter` and the title joins agree with WebKit;
  - the adopted sheet's `::highlight(lector-sentence)` rule survives parsing, and the highlight's range is the sentence;
  - `destroy` leaves `outerHTML` identical, with no `__lector`, highlight or adopted sheet left;
  - a reload answers `gone` within a tick, since the old document still answers for a few milliseconds;
  - a closed tab and a closed window give -1728;
  - `undefined`, `null`, a throw and a syntax error all answer "missing value".
- **AppleScript string literals**: strings with quotes, backslashes, a trailing backslash, `\n`, `\r`, `\t`, U+2028/U+2029, emoji and the empty string, and the whole 10,708-character page script, came back unchanged through `return "…"`.
- **`application "Safari" is running`** answers `"true"` or `"false"` without launching anything, and `"false"` for an app that doesn't exist.
- **Kokoro's load output**, from a cold interpreter: the three warnings and one log line listed in B3, and nothing else. The log line comes from `logging.getLogger(__name__)` in `torch/distributed/elastic/multiprocessing/redirects.py` (torch's own `get_logger`, which resets levels, isn't used there), so setting that logger's level before the import holds. With the filters, a cold load printed nothing.
- **Voices**: the local cache holds `af_aoede`, `af_bella`, `af_heart`, `af_kore` and `af_nicole`; `af_nope` raises `KokoroNotDownloaded`, `zf_…` `ModuleNotFoundError`, `xx_…` `AssertionError` (B4).
- **The smoke script**, three runs and then once more from the clean per-task rebuild: all checks pass. The silent reading took 5.6 s for 133 ticks, Safari's answer p50 4.9 to 6.7 ms, max 25.6 to 27.7 ms. It left no window on screen. Its first draft found its window with `first window whose document is …`, which Safari refused after the window was made, and left a window open, which the agent closed. The final draft finds the one new window id. A new window's blank start page also reports `complete`, so the script waits for the fixture's own address too.
- **Safari keeps a closed window in its scripting model for a while**: after one run, `every window whose name is "The Quiet Orchard"` still counted one, with no tabs and `visible` false, and a second `close` couldn't remove it. It isn't on screen; earlier runs saw it gone within a second.
- **The tests catch what they claim**, by mutation, with `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider`. Each of these 20 mutations failed at least one test:
  - bridge: no backslash escaping; -1728 not gone on a tick; an empty answer raised; `destroy` acting twice; the token unchecked; no running check; no "no window" message; no `catch` in the wrapper; `destroy` raising on -1728;
  - reader and host: `after_tick` never called; `read` not passing `after_tick` on;
  - command: `destroy` only on success; Ctrl-C exiting 0; the status line drawn off a terminal, or redrawn unchanged; torch's logger left loud; a pending arrow while the sentence is being made; `--speed` or `--voice` unchecked; no article not refused.
- **A write turned an escape into the character**: writing `tests/safari/test_bridge.py` turned its `"\u2028 \u2029"` escapes into the real separators (AGENTS.md's stack note), and the test still passed, since it round-tripped the characters themselves. Restored with a `chr()`-built replace and checked by searching every new file for U+2028 and U+2029; Task 1's file is applied with a `cmp` against the scratch copy for the same reason.
- **Stable**: the bridge, app and command tests passed 10 runs out of 10 (71 tests, 7.9 to 9.2 s).
- **Each task's red** is named in its Step 2.
- **Task 6**, added after the listening run, was applied to a fresh archive of `261df37` (which already holds this plan, so `ruff format --check` reads the same 49 as the real tree):
  - the four test changes seen red against the unchanged page script, `4 failed, 50 passed`, each for the reason in Step 3;
  - then the fix: `222 passed, 3 warnings` and every gate clean; the page and bridge tests passed 5 runs out of 5;
  - by mutation, emptying the highlight only when a sentence is given fails `test_a_current_sentence_outside_the_article_clears_the_highlight`; replacing the `Highlight` and skipping the `clear()` in `destroy` are the reds already;
  - the paint itself only by eye, in the probe described under D6.

## Review focus

Inputs the tests don't exercise, and where each is handled:

- **Real ⌥-keys in Safari.** The keys' `event.code` values are checked in WebKit only. The owner's listening run in Task 7 presses each one.
- **Apple Events off, or the Automation permission refused.** Changing either is owner-only, so neither was produced. Both surface as a `SafariError` from the first `do JavaScript` (or the first `tell`), printed as Safari's one-line message with exit 1. The menu bar phase's first-run checks turn these into instructions.
- **A page that stops JavaScript running**, such as an `alert()` or a `beforeunload` prompt during a reading. `do JavaScript` waits, by default for up to AppleScript's two-minute timeout, and the tick waits with it, while the current sentence plays out. Not handled here; re-homed in Task 7 to the any-article phase's extraction hardening, which meets such pages.
- **A tab dragged to a new position mid-reading.** The tab is held by its index, so the reading then reaches another tab, whose page has no page script or another reading's, and the reading ends as gone. This is spec §5's known limit; the any-article phase owns sturdier tab identity.
- **A `destroy` that fails with a Safari error other than -1728**, in `main`'s `finally`, replaces the command's message with a traceback. It means Safari itself failed at the end of a reading; rare enough to leave loud.
- **The page's own JavaScript can see `window.__lector`**, call `tick` or `destroy`, and read the token. The page script runs in the page's world (that's what `do JavaScript` does), so a hostile page could end or steer a reading. Task 7 adds this to the roadmap's security review thread.

---

## Task 1: The Safari bridge

`SafariTab` drives one tab through in-process `NSAppleScript`: it finds the front tab (refusing to launch Safari), puts the page script in, calls `init`, `tick` and `destroy` through a wrapper that answers `gone` for a page that has gone, and implements the reader's `Page`. Nothing calls it yet.

- [x] **Step 1: Write the failing test** in `tests/safari/test_bridge.py` (new)

```python
# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
import re
from pathlib import Path

import pytest
from playwright.sync_api import Page

from lector.safari import page_script
from lector.safari.bridge import NO_SUCH_OBJECT, SafariError, SafariTab, literal, run_applescript
from lector.safari.contract import GONE, TickState, parse_init

FIXTURES = Path(__file__).parents[1] / "page" / "fixtures"
INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
DO_JAVASCRIPT = re.compile(
    r'tell application "Safari" to do JavaScript (".*") in tab (\d+) of window id (\d+)', re.S
)


class WebKitSafari:
    """Stands in for Safari behind AppleScript: runs each `do JavaScript` in a WebKit page,
    after real AppleScript has read the JavaScript back out of its string literal."""

    def __init__(self, page: Page) -> None:
        self.page = page
        self.places: list[tuple[int, int]] = []

    def __call__(self, source: str) -> str | None:
        match = DO_JAVASCRIPT.fullmatch(source)
        assert match is not None, source
        self.places.append((int(match[2]), int(match[3])))
        script = run_applescript(f"return {match[1]}")
        answer = self.page.evaluate("script => (0, eval)(script)", script)
        return None if answer is None else str(answer)


@pytest.fixture
def safari(page: Page) -> WebKitSafari:
    page.goto((FIXTURES / "article.html").as_uri())
    return WebKitSafari(page)


def started(safari: WebKitSafari) -> SafariTab:
    tab = SafariTab(77, 2, run=safari)
    tab.start()
    return tab


def lector_globals(page: Page) -> object:
    return page.evaluate("() => [typeof window.__lector, CSS.highlights.size]")


@pytest.mark.parametrize(
    "text",
    ['say "hi"', "a\\b", "end\\", "line\nbreak\r\ttab", "\u2028 \u2029", "⌥ 🎧 “quoted”", ""],
)
def test_a_literal_reads_back_as_the_same_text(text: str) -> None:
    assert run_applescript(f"return {literal(text)}") == text


def test_the_page_script_survives_being_put_in_a_literal() -> None:
    script = page_script()
    assert run_applescript(f"return {literal(script)}") == script


def test_an_applescript_error_carries_its_number() -> None:
    with pytest.raises(SafariError) as raised:
        run_applescript('error "no such tab" number -1728')
    assert raised.value.number == NO_SUCH_OBJECT
    assert str(raised.value) == "no such tab"


def test_start_injects_the_page_script_and_answers_its_sentences(safari: WebKitSafari) -> None:
    tab = SafariTab(77, 2, run=safari)
    assert tab.start() == parse_init(INIT_ANSWER.read_text(encoding="utf-8"))
    assert set(safari.places) == {(2, 77)}


def test_a_tick_highlights_and_hands_over_the_keys(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.page.keyboard.press("Alt+ArrowRight")
    assert tab.tick(TickState(3)) == '[{"cmd":"next"}]'
    assert tab.tick(TickState(3)) == "[]"
    assert lector_globals(safari.page) == ["object", 1]


def test_a_page_reloaded_since_start_has_gone(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.page.reload()
    assert tab.tick(TickState(0)) == GONE


def test_another_readings_page_script_is_gone_to_this_one(safari: WebKitSafari) -> None:
    tab = started(safari)
    started(safari)
    assert tab.tick(TickState(0)) == GONE


def test_destroy_removes_the_page_script_once(safari: WebKitSafari) -> None:
    tab = started(safari)
    tab.destroy()
    assert lector_globals(safari.page) == ["undefined", 0]
    calls = len(safari.places)
    tab.destroy()
    assert len(safari.places) == calls


def test_destroy_leaves_another_readings_page_script(safari: WebKitSafari) -> None:
    tab = started(safari)
    started(safari)
    tab.destroy()
    assert lector_globals(safari.page) == ["object", 0]


def test_an_error_thrown_on_the_page_is_raised_with_its_message(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.page.evaluate("() => { window.__lector.tick = () => { throw new Error('broken'); }; }")
    with pytest.raises(SafariError, match="the page script failed: Error: broken"):
        tab.tick(TickState(0))


def test_a_page_script_that_does_not_load_is_an_error() -> None:
    tab = SafariTab(77, 2, run=lambda _: None)
    with pytest.raises(SafariError, match="the page script didn't load"):
        tab.start()


class Refusing:
    """Stands in for Safari when the tab is closed, or for any other error."""

    def __init__(self, number: int) -> None:
        self.number = number
        self.calls = 0

    def __call__(self, source: str) -> str | None:
        self.calls += 1
        raise SafariError("Can’t get tab 2 of window id 77.", self.number)


def test_a_closed_tab_has_gone() -> None:
    assert SafariTab(77, 2, run=Refusing(NO_SUCH_OBJECT)).tick(TickState(0)) == GONE


def test_a_tab_that_answers_nothing_has_gone() -> None:
    # Safari's answer for a tab still closing, whose page runs no JavaScript.
    assert SafariTab(77, 2, run=lambda _: None).tick(TickState(0)) == GONE


def test_any_other_safari_error_is_raised() -> None:
    with pytest.raises(SafariError):
        SafariTab(77, 2, run=Refusing(-1743)).tick(TickState(0))


def test_destroying_a_closed_tab_does_nothing_and_asks_once() -> None:
    safari = Refusing(NO_SUCH_OBJECT)
    tab = SafariTab(77, 2, run=safari)
    tab.destroy()
    tab.destroy()
    assert safari.calls == 1


class Scripted:
    """Answers each AppleScript source with the next answer, recording the sources."""

    def __init__(self, *answers: str | SafariError) -> None:
        self.answers = list(answers)
        self.sources: list[str] = []

    def __call__(self, source: str) -> str | None:
        self.sources.append(source)
        answer = self.answers.pop(0)
        if isinstance(answer, SafariError):
            raise answer
        return answer


def test_front_finds_the_current_tab_of_the_front_window() -> None:
    safari = Scripted("true", "77 2", "[]")
    tab = SafariTab.front(run=safari)
    tab.tick(TickState(0))
    assert safari.sources[-1].endswith(" in tab 2 of window id 77")


def test_front_refuses_rather_than_launching_safari() -> None:
    safari = Scripted("false")
    with pytest.raises(SafariError, match="Safari isn't running"):
        SafariTab.front(run=safari)
    assert len(safari.sources) == 1
    assert "tell" not in safari.sources[0]


def test_front_says_when_safari_has_no_window() -> None:
    safari = Scripted("true", SafariError("Can’t get window 1.", NO_SUCH_OBJECT))
    with pytest.raises(SafariError, match="Safari has no window open"):
        SafariTab.front(run=safari)
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/safari/test_bridge.py`
Expected: FAIL at collection, `ModuleNotFoundError: No module named 'lector.safari.bridge'`

- [x] **Step 3: Implement** in `src/lector/safari/bridge.py` (new)

```python
# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
"""Drives one Safari tab through AppleScript's `do JavaScript`, run in-process.

`NSAppleScript` isn't thread-safe: two threads using it at once fail. Use a tab from one
thread only, the main run loop's.
"""

import json
import secrets
from collections.abc import Callable
from typing import Self

from Foundation import NSAppleScript

from lector.core.session import Sentence
from lector.safari import page_script
from lector.safari.contract import GONE, InitRequest, TickState, parse_init

# Safari's error number when the tab or window asked about no longer exists.
NO_SUCH_OBJECT = -1728
# What the call wrapper puts before the message of an error thrown on the page.
_FAILED = "error: "

type Run = Callable[[str], str | None]


class SafariError(Exception):
    """AppleScript or Safari reported an error, or the page script failed in the page."""

    def __init__(self, message: str, number: int | None = None) -> None:
        super().__init__(message)
        self.number = number


def run_applescript(source: str) -> str | None:
    """Run AppleScript and return its result as text, or None when it has no value. Safari
    answers None for a JavaScript result of undefined or null, and for a thrown error."""
    script = NSAppleScript.alloc().initWithSource_(source)
    result, error = script.executeAndReturnError_(None)
    if error is not None:
        number = error.get("NSAppleScriptErrorNumber")
        message = error.get("NSAppleScriptErrorMessage", "AppleScript failed")
        raise SafariError(str(message), None if number is None else int(number))
    return None if result is None else result.stringValue()


def literal(text: str) -> str:
    """The text as an AppleScript string literal."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


class SafariTab:
    """One Safari tab, found by its window's id and its place in that window, and the page
    script Lector puts in it for one reading."""

    def __init__(self, window_id: int, tab_index: int, run: Run = run_applescript) -> None:
        self._where = f"tab {tab_index} of window id {window_id}"
        self._run = run
        self._token = secrets.token_hex(8)
        self._destroyed = False

    @classmethod
    def front(cls, run: Run = run_applescript) -> Self:
        """The current tab of Safari's front window. Refuses rather than launching Safari."""
        if run('return (application "Safari" is running) as text') != "true":
            raise SafariError("Safari isn't running.")
        try:
            answer = run(
                'tell application "Safari" to return (id of front window as text) & " " & '
                "(index of current tab of front window as text)"
            )
        except SafariError as error:
            if error.number == NO_SUCH_OBJECT:
                raise SafariError("Safari has no window open.", error.number) from error
            raise
        window_id, tab_index = str(answer).split()
        return cls(int(window_id), int(tab_index), run)

    def start(self) -> tuple[Sentence, ...]:
        """Put the page script in the tab, and find the article's sentences."""
        loaded = self._javascript(page_script())
        if loaded != "ok":
            raise SafariError(f"the page script didn't load: it answered {loaded!r}")
        return parse_init(self._call(f"init({InitRequest(self._token).to_json()})", mine=False))

    def tick(self, state: TickState) -> str:
        """Highlight the current sentence and take the commands given since the last tick,
        as JSON text, or `GONE` once the page has gone."""
        try:
            return self._call(f"tick({state.to_json()})")
        except SafariError as error:
            if error.number == NO_SUCH_OBJECT:
                return GONE
            raise

    def destroy(self) -> None:
        """Remove the page script, if the page still has this reading's. Only the first call
        does anything, and a tab that has closed is left alone."""
        if self._destroyed:
            return
        self._destroyed = True
        try:
            self._call("destroy()")
        except SafariError as error:
            if error.number != NO_SUCH_OBJECT:
                raise

    def _call(self, call: str, *, mine: bool = True) -> str:
        """Call a method of the page script and answer its result as JSON text, or `GONE`
        when the page has no page script, or (when `mine`) another reading's, or when the
        page didn't run the call at all, as happens while its tab is closing."""
        missing = "lector === undefined"
        if mine:
            missing += f" || lector.token !== {json.dumps(self._token)}"
        answer = self._javascript(
            "(() => { const lector = window.__lector;"
            f" if ({missing}) return {json.dumps(GONE)};"
            f' try {{ return JSON.stringify(lector.{call}) ?? "null"; }}'
            f" catch (error) {{ return {json.dumps(_FAILED)} + error; }} }})()"
        )
        if answer is None:
            return GONE
        if answer.startswith(_FAILED):
            raise SafariError(f"the page script failed: {answer.removeprefix(_FAILED)}")
        return answer

    def _javascript(self, script: str) -> str | None:
        return self._run(
            f'tell application "Safari" to do JavaScript {literal(script)} in {self._where}'
        )
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `190 passed, 3 warnings` (24 in `tests/safari/test_bridge.py`); ruff clean; `46 files already formatted`; basedpyright `0 errors`; tsc clean; Biome `Checked 6 files`

- [ ] **Step 5: Commit (owner)**: `Add the Safari bridge: one tab driven through in-process AppleScript, a reloaded or closed page answering gone`

## Task 2: A callback after every tick

`read` takes an `after_tick` callback, which the `Reader` calls with the reading at the end of every tick, inside the `try` that keeps errors from escaping the run-loop timer (D2). `lector read` will draw its status line from it.

- [x] **Step 1: Write the failing tests.** In `tests/app/test_reader.py` (three regions, so one write of the whole file):

```diff
@@ -9,7 +9,7 @@ from fakes import FakePage
 from lector.app.reader import Ended, Reader
 from lector.core.engine import Engine, FakeSynth, Speech, Synth
 from lector.core.player import BLOCK_FRAMES, Player
-from lector.core.session import ReadingSettings, Rendition, Sentence
+from lector.core.session import Reading, ReadingSettings, Rendition, Sentence
 
 # 21 words each, so 2.1 s of fake speech: past the 1.5 s after which going back restarts.
 SENTENCES = tuple(Sentence(f"Sentence {i} {'word ' * 19}end.", i // 2) for i in range(6))
@@ -20,11 +20,16 @@ def rendition(index: int) -> Rendition:
 
 
 @contextmanager
-def reading(page: FakePage, synth: Synth | None = None) -> Iterator[tuple[Reader, Player, Engine]]:
+def reading(
+    page: FakePage,
+    synth: Synth | None = None,
+    after_tick: Callable[[Reading], None] | None = None,
+) -> Iterator[tuple[Reader, Player, Engine]]:
     player = Player()
     with Engine(synth or FakeSynth(), [s.text for s in SENTENCES]) as engine:
         settings = ReadingSettings("af_heart", 1.0)
-        yield Reader(page, engine, player, SENTENCES, settings), player, engine
+        reader = Reader(page, engine, player, SENTENCES, settings, after_tick)
+        yield reader, player, engine
 
 
 def block(player: Player) -> None:
@@ -210,3 +215,26 @@ def test_an_unexpected_error_ends_the_reading_and_is_kept_for_the_caller() -> No
         reader.tick()
     assert reader.ended == Ended("failed", "the page broke")
     assert reader.error is page.failure
+
+
+def test_the_caller_sees_the_reading_after_each_tick() -> None:
+    page = FakePage()
+    seen: list[int] = []
+    with reading(page, after_tick=lambda reading: seen.append(reading.current)) as (reader, _, _):
+        page.press({"cmd": "next"})
+        reader.tick()
+        page.gone = True
+        reader.tick()
+    assert seen == [1, 1]
+
+
+def test_an_error_after_a_tick_ends_the_reading_and_is_kept_for_the_caller() -> None:
+    failure = BrokenPipeError("the terminal has gone")
+
+    def broken(_: Reading) -> None:
+        raise failure
+
+    with reading(FakePage(), after_tick=broken) as (reader, _, _):
+        reader.tick()
+    assert reader.ended == Ended("failed", "the terminal has gone")
+    assert reader.error is failure
```

and in `tests/app/test_host.py` (one region, appended):

```diff
@@ -112,3 +112,17 @@ def test_a_repeating_timer_keeps_firing_while_a_menu_is_open() -> None:
     finally:
         timer.invalidate()
     assert len(fired) >= 10
+
+
+def test_the_caller_sees_every_sentence_after_a_tick() -> None:
+    log: list[str] = []
+    seen: list[int] = []
+    read(
+        FakePage(log),
+        FakeSynth(),
+        ARTICLE,
+        SETTINGS,
+        open_output=fake_output(log),
+        after_tick=lambda reading: seen.append(reading.current),
+    )
+    assert list(dict.fromkeys(seen)) == list(range(len(ARTICLE)))
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app`
Expected: `15 failed, 5 passed`: 14 with `TypeError: Reader.__init__() takes 6 positional arguments but 7 were given` (the `reading` helper now passes `after_tick`), and 1 with `TypeError: read() got an unexpected keyword argument 'after_tick'`

- [x] **Step 3: Implement.** In `src/lector/app/reader.py` (five regions, so one write of the whole file):

```diff
@@ -8,6 +8,7 @@ still be heard, so a key pressed then means what the listener hears. Audio goes
 the next sentence starts in the tick the last one finishes.
 """
 
+from collections.abc import Callable
 from dataclasses import dataclass
 from typing import Literal, Protocol
 
@@ -21,6 +22,7 @@ from lector.core.session import (
     Event,
     Pause,
     Play,
+    Reading,
     ReadingSettings,
     Rendition,
     Resume,
@@ -56,7 +58,8 @@ class Reader:
     only, except `interrupt`.
 
     An error ends the reading as failed. One the reading doesn't expect is also kept as
-    `error`, for the caller to raise once it has closed everything.
+    `error`, for the caller to raise once it has closed everything. `after_tick` is given
+    the reading after every tick, and an error it raises is treated the same way.
     """
 
     def __init__(
@@ -66,10 +69,12 @@ class Reader:
         player: Player,
         sentences: tuple[Sentence, ...],
         settings: ReadingSettings,
+        after_tick: Callable[[Reading], None] | None = None,
     ) -> None:
         self._page = page
         self._engine = engine
         self._player = player
+        self._after_tick = after_tick
         self._due: Rendition | None = None
         self._interrupted = False
         self.ended: Ended | None = None
@@ -88,6 +93,8 @@ class Reader:
         if self.ended is None:
             try:
                 self._tick()
+                if self._after_tick is not None:
+                    self._after_tick(self.reading)
             except Exception as error:
                 if not isinstance(error, ContractError | SynthesisError | PlayerError):
                     self.error = error
```

and in `src/lector/app/host.py` (two regions, so one write of the whole file):

```diff
@@ -24,7 +24,7 @@ from Foundation import NSPoint, NSRunLoop, NSRunLoopCommonModes, NSTimer
 from lector.app.reader import Ended, Page, Reader
 from lector.core.engine import Engine, Synth
 from lector.core.player import Player, output
-from lector.core.session import ReadingSettings, Sentence
+from lector.core.session import Reading, ReadingSettings, Sentence
 
 TICK_S = 0.040
 
@@ -36,13 +36,14 @@ def read(
     settings: ReadingSettings,
     *,
     open_output: Callable[[Player], AbstractContextManager[None]] = output,
+    after_tick: Callable[[Reading], None] | None = None,
 ) -> Ended:
     """Read the sentences aloud until the reading ends, then leave the page as it was. An
     error the reading didn't expect is raised once the page, the audio output and the
-    engine are closed."""
+    engine are closed. `after_tick` is given the reading after every tick."""
     player = Player()
     with Engine(synth, [s.text for s in sentences]) as engine, open_output(player):
-        reader = Reader(page, engine, player, tuple(sentences), settings)
+        reader = Reader(page, engine, player, tuple(sentences), settings, after_tick)
         ended = run(reader)
         if ended.reason != "gone":
             page.destroy()
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `193 passed, 3 warnings`; ruff clean; `46 files already formatted`; basedpyright `0 errors`; tsc clean; Biome `Checked 6 files`

- [ ] **Step 5: Commit (owner)**: `Call an after-tick callback from inside the reader's tick, so an error in it ends the reading`

## Task 3: The command's arguments and status line

`lector.cli` starts with the parts that don't touch Safari or Kokoro: `parse_args` (B4, D3), `status_line` and `StatusLine` (B1). `main` arrives in Task 4.

- [x] **Step 1: Write the failing test** in `tests/test_cli.py` (new)

```python
import io
from dataclasses import replace

import pytest

from lector.cli import StatusLine, parse_args, status_line
from lector.core.session import Reading, ReadingSettings, Rendition, Sentence

SENTENCES = tuple(Sentence(f"Sentence {i}.", i) for i in range(307))
SETTINGS = ReadingSettings("af_heart", 1.1)


def playing(current: int = 11, settings: ReadingSettings = SETTINGS) -> Reading:
    loaded = Rendition(current, SETTINGS.voice, SETTINGS.speed)
    return Reading(SENTENCES, settings, current, "playing", loaded)


class Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_the_status_line_counts_sentences_from_one() -> None:
    assert status_line(playing()) == "sentence 12 of 307 · 1.10× · af_heart"


def test_the_status_line_says_when_the_reading_is_paused() -> None:
    reading = replace(playing(), status="paused")
    assert status_line(reading) == "sentence 12 of 307 · 1.10× · af_heart · paused"


def test_the_status_line_marks_a_speed_waiting_for_the_next_sentence() -> None:
    reading = playing(settings=replace(SETTINGS, speed=1.15))
    assert status_line(reading) == "sentence 12 of 307 · 1.10× → 1.15× · af_heart"


def test_the_status_line_marks_a_voice_waiting_for_the_next_sentence() -> None:
    reading = playing(settings=replace(SETTINGS, voice="bf_emma"))
    assert status_line(reading) == "sentence 12 of 307 · 1.10× · af_heart → bf_emma"


def test_nothing_is_pending_while_the_sentence_is_being_made() -> None:
    reading = replace(playing(settings=replace(SETTINGS, speed=1.15)), loaded=None)
    assert status_line(reading) == "sentence 12 of 307 · 1.15× · af_heart"


def test_the_status_line_is_redrawn_in_place_only_when_it_changes() -> None:
    out = Terminal()
    status = StatusLine(out)
    status.draw(playing(11))
    status.draw(playing(11))
    status.draw(playing(12))
    status.end()
    assert out.getvalue() == (
        "\r\x1b[Ksentence 12 of 307 · 1.10× · af_heart"
        "\r\x1b[Ksentence 13 of 307 · 1.10× · af_heart\n"
    )


def test_no_status_line_is_drawn_when_the_output_is_not_a_terminal() -> None:
    out = io.StringIO()
    status = StatusLine(out)
    status.draw(playing())
    status.end()
    assert out.getvalue() == ""


def test_read_takes_the_voice_the_speed_and_when_changes_apply() -> None:
    settings = parse_args(["read", "--voice", "bf_emma", "--speed", "1.25", "--changes", "now"])
    assert settings == ReadingSettings("bf_emma", 1.25, "now")


def test_read_has_defaults() -> None:
    assert parse_args(["read"]) == ReadingSettings("af_heart", 1.0, "next")


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["--voice", "jf_alpha"], "'jf_alpha' isn't an American (a…) or British (b…) English"),
        (["--speed", "2.5"], "2.5 is outside 0.5 to 2.0"),
        (["--speed", "nan"], "nan is outside 0.5 to 2.0"),
        (["--speed", "fast"], "'fast' isn't a number"),
        (["--changes", "later"], "invalid choice: 'later'"),
    ],
)
def test_read_refuses_what_it_cannot_use(
    arguments: list[str], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exited:
        parse_args(["read", *arguments])
    assert exited.value.code == 2
    assert message in capsys.readouterr().err
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/test_cli.py`
Expected: FAIL at collection, `ModuleNotFoundError: No module named 'lector.cli'`

- [x] **Step 3: Implement** in `src/lector/cli.py` (new)

```python
"""`lector read`: reads the front Safari tab aloud, with a status line in the terminal."""

import argparse
from collections.abc import Sequence
from typing import TextIO

from lector.core.session import MAX_SPEED, MIN_SPEED, Reading, ReadingSettings

# Kokoro has a pipeline for American ("a") and British ("b") English only, and a voice's
# name starts with the letter of its pipeline.
LANGUAGES = ("a", "b")


def parse_args(argv: Sequence[str] | None = None) -> ReadingSettings:
    """The reading's settings from the command line. Exits with a usage message, status 2,
    for anything it can't use."""
    parser = argparse.ArgumentParser(prog="lector", description="Reads Safari articles aloud.")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("read", help="read the front Safari tab aloud")
    command.add_argument("--voice", type=_voice, default="af_heart", help="default: af_heart")
    command.add_argument(
        "--speed", type=_speed, default=1.0, help=f"{MIN_SPEED} to {MAX_SPEED}, default: 1.0"
    )
    command.add_argument(
        "--changes",
        choices=("next", "now"),
        default="next",
        help="a speed change applies from the next sentence, or now by restarting this one",
    )
    args = parser.parse_args(argv)
    return ReadingSettings(args.voice, args.speed, args.changes)


def status_line(reading: Reading) -> str:
    """For example `sentence 12 of 307 · 1.10× → 1.15× · af_heart · paused`, where the
    arrow marks a speed that waits for the next sentence."""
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


class StatusLine:
    """The reading's status line, redrawn in place whenever it changes, on a terminal only."""

    def __init__(self, out: TextIO) -> None:
        self._out = out
        self._shown: str | None = None

    def draw(self, reading: Reading) -> None:
        line = status_line(reading)
        if line != self._shown and self._out.isatty():
            # Back to the start of the line, and clear it.
            self._out.write(f"\r\x1b[K{line}")
            self._out.flush()
            self._shown = line

    def end(self) -> None:
        """Leave the status line as it is, so what follows starts on a line of its own."""
        if self._shown is not None:
            self._out.write("\n")
            self._shown = None


def _voice(name: str) -> str:
    if name[:1] not in LANGUAGES:
        raise argparse.ArgumentTypeError(
            f"{name!r} isn't an American (a…) or British (b…) English voice"
        )
    return name


def _speed(text: str) -> float:
    try:
        speed = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} isn't a number") from None
    if not MIN_SPEED <= speed <= MAX_SPEED:
        raise argparse.ArgumentTypeError(f"{speed} is outside {MIN_SPEED} to {MAX_SPEED}")
    return speed
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `207 passed, 3 warnings` (14 in `tests/test_cli.py`); ruff clean; `48 files already formatted`; basedpyright `0 errors`; tsc clean; Biome `Checked 6 files`

- [ ] **Step 5: Commit (owner)**: `Add lector's read arguments and its status line, marking a speed or voice that waits for the next sentence`

## Task 4: `lector read`

`main` finds the front tab, starts the page script and checks for an article before loading Kokoro (M3), loads it quietly (B3), runs the reading with the status line, and reports each ending (B2). The page script is destroyed in a `finally`, whatever happens after `start`. The `lector` console script points at it.

- [x] **Step 1: Write the failing tests** in `tests/test_cli.py` (two regions, so one write of the whole file):

```diff
@@ -1,10 +1,20 @@
 import io
-from dataclasses import replace
+import subprocess
+import sys
+from collections.abc import Callable
+from dataclasses import dataclass, field, replace
+from pathlib import Path
 
 import pytest
+from sounddevice import PortAudioError
 
-from lector.cli import StatusLine, parse_args, status_line
+from lector import cli
+from lector.app.reader import Ended, Reason
+from lector.cli import StatusLine, main, parse_args, status_line
+from lector.core.engine import FakeSynth, KokoroNotDownloaded, Synth
 from lector.core.session import Reading, ReadingSettings, Rendition, Sentence
+from lector.safari.bridge import SafariError
+from lector.safari.contract import ContractError, TickState, parse_init
 
 SENTENCES = tuple(Sentence(f"Sentence {i}.", i) for i in range(307))
 SETTINGS = ReadingSettings("af_heart", 1.1)
@@ -91,3 +101,185 @@ def test_read_refuses_what_it_cannot_use(
         parse_args(["read", *arguments])
     assert exited.value.code == 2
     assert message in capsys.readouterr().err
+
+
+ARTICLE = parse_init((Path(__file__).parent / "contract" / "init-answer.json").read_text())
+
+
+class FakeTab:
+    def __init__(self, sentences: tuple[Sentence, ...] = ARTICLE) -> None:
+        self.sentences = sentences
+        self.failure: Exception | None = None
+        self.log: list[str] = []
+
+    def start(self) -> tuple[Sentence, ...]:
+        self.log.append("start")
+        if self.failure is not None:
+            raise self.failure
+        return self.sentences
+
+    def tick(self, state: TickState) -> str:
+        return "[]"
+
+    def destroy(self) -> None:
+        self.log.append("destroy")
+
+
+@dataclass
+class Lector:
+    """`lector read` with Safari, Kokoro and the reading itself stood in for."""
+
+    tab: FakeTab = field(default_factory=FakeTab)
+    ended: Ended | BaseException = field(default_factory=lambda: Ended("finished"))
+    voice: Synth | BaseException = field(default_factory=FakeSynth)
+    calls: list[tuple[object, ...]] = field(default_factory=list)
+
+    def front(self) -> FakeTab:
+        return self.tab
+
+    def load_voice(self, voice: str) -> Synth:
+        self.calls.append(("load_voice", voice))
+        if isinstance(self.voice, BaseException):
+            raise self.voice
+        return self.voice
+
+    def read(
+        self,
+        page: FakeTab,
+        synth: Synth,
+        sentences: tuple[Sentence, ...],
+        settings: ReadingSettings,
+        *,
+        after_tick: Callable[[Reading], None] | None = None,
+    ) -> Ended:
+        self.calls.append(("read", sentences, settings, after_tick is not None))
+        if isinstance(self.ended, BaseException):
+            raise self.ended
+        return self.ended
+
+
+@pytest.fixture
+def lector(monkeypatch: pytest.MonkeyPatch) -> Lector:
+    stand_in = Lector()
+    monkeypatch.setattr(cli.SafariTab, "front", lambda: stand_in.front())
+    monkeypatch.setattr(cli, "load_voice", stand_in.load_voice)
+    monkeypatch.setattr(cli, "read", stand_in.read)
+    return stand_in
+
+
+def test_read_reads_the_front_tab_with_the_settings_given(lector: Lector) -> None:
+    assert main(["read", "--voice", "bf_emma", "--speed", "1.5"]) == 0
+    assert lector.calls == [
+        ("load_voice", "bf_emma"),
+        ("read", ARTICLE, ReadingSettings("bf_emma", 1.5, "next"), True),
+    ]
+    assert lector.tab.log == ["start", "destroy"]
+
+
+@pytest.mark.parametrize(
+    ("reason", "status", "said"),
+    [
+        ("finished", 0, "Finished."),
+        ("gone", 0, "The page went away."),
+        ("interrupted", 130, "Stopped."),
+    ],
+)
+def test_each_ending_is_reported(
+    lector: Lector, reason: Reason, status: int, said: str, capsys: pytest.CaptureFixture[str]
+) -> None:
+    lector.ended = Ended(reason)
+    assert main(["read"]) == status
+    out = capsys.readouterr().out
+    assert out == f"Found {len(ARTICLE)} sentences. Loading the voice…\n{said}\n"
+
+
+def test_a_failed_reading_says_why(lector: Lector, capsys: pytest.CaptureFixture[str]) -> None:
+    lector.ended = Ended("failed", "the audio callback failed: no device")
+    assert main(["read"]) == 1
+    assert capsys.readouterr().err == "Reading failed: the audio callback failed: no device\n"
+    assert lector.tab.log == ["start", "destroy"]
+
+
+def test_a_page_with_no_article_is_left_before_the_voice_loads(
+    lector: Lector, capsys: pytest.CaptureFixture[str]
+) -> None:
+    lector.tab = FakeTab(sentences=())
+    assert main(["read"]) == 1
+    assert capsys.readouterr().err == "No article text found on this page.\n"
+    assert lector.calls == []
+    assert lector.tab.log == ["start", "destroy"]
+
+
+def test_ctrl_c_while_the_voice_loads_leaves_the_page(
+    lector: Lector, capsys: pytest.CaptureFixture[str]
+) -> None:
+    lector.voice = KeyboardInterrupt()
+    assert main(["read"]) == 130
+    assert capsys.readouterr().out.endswith("Stopped.\n")
+    assert lector.tab.log == ["start", "destroy"]
+
+
+NOT_ALLOWED = "Not authorized to send Apple events to Safari."
+NOT_DOWNLOADED = "Kokoro isn't fully downloaded."
+
+
+@pytest.mark.parametrize(
+    ("step", "failure", "said"),
+    [
+        ("start", SafariError(NOT_ALLOWED, -1743), NOT_ALLOWED),
+        ("start", ContractError("not JSON: oops"), "not JSON: oops"),
+        ("load_voice", KokoroNotDownloaded(NOT_DOWNLOADED), NOT_DOWNLOADED),
+        (
+            "read",
+            PortAudioError("Error opening OutputStream"),
+            "No audio output: Error opening OutputStream",
+        ),
+    ],
+)
+def test_a_failure_before_the_reading_says_what_and_leaves_the_page(
+    lector: Lector, step: str, failure: Exception, said: str, capsys: pytest.CaptureFixture[str]
+) -> None:
+    match step:
+        case "start":
+            lector.tab.failure = failure
+        case "load_voice":
+            lector.voice = failure
+        case _:
+            lector.ended = failure
+    assert main(["read"]) == 1
+    assert capsys.readouterr().err == f"{said}\n"
+    assert lector.tab.log == ["start", "destroy"]
+
+
+def test_no_safari_tab_means_nothing_to_leave(
+    lector: Lector, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
+) -> None:
+    def no_safari() -> FakeTab:
+        raise SafariError("Safari isn't running.")
+
+    monkeypatch.setattr(cli.SafariTab, "front", no_safari)
+    assert main(["read"]) == 1
+    assert capsys.readouterr().err == "Safari isn't running.\n"
+    assert lector.calls == []
+
+
+# Exits with this when Kokoro's weights aren't downloaded.
+NOT_DOWNLOADED_STATUS = 3
+
+
+def test_the_voice_loads_without_torch_talking_about_itself() -> None:
+    # A fresh interpreter, since torch warns about some things only once per process, and
+    # importing huggingface_hub here would read HF_HUB_OFFLINE before Kokoro sets it.
+    loading = (
+        "import sys\n"
+        "from lector.cli import load_voice\n"
+        "from lector.core.engine import KokoroNotDownloaded\n"
+        "try:\n"
+        "    load_voice('af_heart')\n"
+        "except KokoroNotDownloaded:\n"
+        f"    sys.exit({NOT_DOWNLOADED_STATUS})\n"
+    )
+    result = subprocess.run([sys.executable, "-c", loading], capture_output=True, text=True)
+    if result.returncode == NOT_DOWNLOADED_STATUS:
+        pytest.skip("Kokoro's weights aren't downloaded")
+    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/test_cli.py`
Expected: FAIL at collection, `ImportError: cannot import name 'main' from 'lector.cli'`

- [x] **Step 3: Declare the console script** in `pyproject.toml`:

```diff
@@ -13,6 +13,9 @@ dependencies = [
     "sounddevice>=0.5.6",
 ]
 
+[project.scripts]
+lector = "lector.cli:main"
+
 [dependency-groups]
 dev = [
     "basedpyright>=1.40.2",
```

Run (agent, per-command approval): `uv sync`, then `git diff --stat uv.lock`
Expected: `~ lector==0.1.0` reinstalled; `uv.lock` unchanged

- [x] **Step 4: Implement** in `src/lector/cli.py` (two regions, so one write of the whole file):

```diff
@@ -1,14 +1,80 @@
 """`lector read`: reads the front Safari tab aloud, with a status line in the terminal."""
 
 import argparse
+import logging
+import re
+import sys
+import warnings
 from collections.abc import Sequence
 from typing import TextIO
 
+from sounddevice import PortAudioError
+
+from lector.app.host import read
+from lector.core.engine import KokoroNotDownloaded, KokoroSynth
 from lector.core.session import MAX_SPEED, MIN_SPEED, Reading, ReadingSettings
+from lector.safari.bridge import SafariError, SafariTab
+from lector.safari.contract import ContractError
 
 # Kokoro has a pipeline for American ("a") and British ("b") English only, and a voice's
 # name starts with the letter of its pipeline.
 LANGUAGES = ("a", "b")
+# What torch says about its own internals while Kokoro loads, none of it ours to act on:
+# three warnings, and a log line about a feature macOS lacks.
+_LOAD_WARNINGS = (
+    "dropout option adds dropout after all but last recurrent layer",
+    "`torch.nn.utils.weight_norm` is deprecated",
+    "`torch.jit.script` is not supported in Python 3.14+",
+)
+_LOAD_LOGGER = "torch.distributed.elastic.multiprocessing.redirects"
+_ENDINGS = {"finished": "Finished.", "gone": "The page went away.", "interrupted": "Stopped."}
+# The exit status for Ctrl-C, by the shell's convention: 128 plus SIGINT's number.
+_INTERRUPTED = 130
+
+
+def main(argv: Sequence[str] | None = None) -> int:
+    """`lector read`: read the front Safari tab aloud. Answers the exit status."""
+    settings = parse_args(argv)
+    status = StatusLine(sys.stdout)
+    tab: SafariTab | None = None
+    try:
+        # The tab is found before the voice loads, so it's the one in front when the
+        # command was given, and a problem with Safari shows at once.
+        tab = SafariTab.front()
+        sentences = tab.start()
+        if not sentences:
+            return _failed("No article text found on this page.")
+        print(f"Found {len(sentences)} sentences. Loading the voice…", flush=True)
+        synth = load_voice(settings.voice)
+        ended = read(tab, synth, sentences, settings, after_tick=status.draw)
+    except KeyboardInterrupt:
+        status.end()
+        print(_ENDINGS["interrupted"])
+        return _INTERRUPTED
+    except PortAudioError as error:
+        status.end()
+        return _failed(f"No audio output: {error}")
+    except (SafariError, ContractError, KokoroNotDownloaded) as error:
+        status.end()
+        return _failed(str(error))
+    finally:
+        # The page script is in the page from `start` on, whatever happens after.
+        if tab is not None:
+            tab.destroy()
+    status.end()
+    if ended.reason == "failed":
+        return _failed(f"Reading failed: {ended.message}")
+    print(_ENDINGS[ended.reason])
+    return _INTERRUPTED if ended.reason == "interrupted" else 0
+
+
+def load_voice(voice: str) -> KokoroSynth:
+    """Kokoro with the voice loaded, without torch's notes about its own internals."""
+    logging.getLogger(_LOAD_LOGGER).setLevel(logging.ERROR)
+    with warnings.catch_warnings():
+        for message in _LOAD_WARNINGS:
+            warnings.filterwarnings("ignore", message=re.escape(message))
+        return KokoroSynth(voice)
 
 
 def parse_args(argv: Sequence[str] | None = None) -> ReadingSettings:
@@ -85,3 +151,8 @@ def _speed(text: str) -> float:
     if not MIN_SPEED <= speed <= MAX_SPEED:
         raise argparse.ArgumentTypeError(f"{speed} is outside {MIN_SPEED} to {MAX_SPEED}")
     return speed
+
+
+def _failed(message: str) -> int:
+    print(message, file=sys.stderr)
+    return 1
```

- [x] **Step 5: Run the gates, and the script once**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `220 passed, 3 warnings` (27 in `tests/test_cli.py`, one of them loading Kokoro in a subprocess for about 4 s); ruff clean; `48 files already formatted`; basedpyright `0 errors`; tsc clean; Biome `Checked 6 files`

Run: `uv run lector read --speed 3`
Expected: `lector read: error: argument --speed: 3.0 is outside 0.5 to 2.0`, before Safari or Kokoro is touched

- [ ] **Step 6: Commit (owner)**: `Add lector read: the front tab found before the voice loads, each ending reported, the page always left as it was`

## Task 5: The real-Safari smoke script

`scripts/smoke_safari.py` checks in Safari what Playwright's WebKit can't vouch for (T3). It's run on request, not a gate.

- [x] **Step 1: Add** `scripts/smoke_safari.py` (new)

```python
"""Check the bridge and the page script in real Safari, in a window of the script's own.

    uv run scripts/smoke_safari.py

Playwright's WebKit isn't Safari, so this checks in Safari itself what the tests check
there: the sentences `init` finds, the highlight and its style, a silent reading from the
first sentence to the last, a reload and a closed window each ending a reading, and the
page left as it was. It opens a window on the article fixture and closes it at the end.
It makes no sound: the reading's speech is the fake synth's silence.

Needs Safari running, with Develop ▸ Allow JavaScript from Apple Events on. The ⌥-keys
aren't pressed here: pressing them takes an Accessibility grant, and would type into
whatever window is in front.
"""

import json
import statistics
import time
from collections.abc import Callable
from pathlib import Path

from lector.app.host import read
from lector.app.reader import Ended
from lector.core.engine import FakeSynth
from lector.core.session import ReadingSettings
from lector.safari.bridge import SafariError, SafariTab, literal, run_applescript
from lector.safari.contract import GONE, TickState, parse_init

TESTS = Path(__file__).parents[1] / "tests"
FIXTURE = (TESTS / "page" / "fixtures" / "article.html").as_uri()
INIT_ANSWER = TESTS / "contract" / "init-answer.json"
# What a page script could leave behind.
LEFTOVERS = (
    "JSON.stringify([typeof window.__lector, CSS.highlights.size,"
    " document.adoptedStyleSheets.length])"
)


class TimedTab:
    """A tab that times each tick, as the reading's page."""

    def __init__(self, tab: SafariTab) -> None:
        self.tab = tab
        self.ticks_ms: list[float] = []

    def tick(self, state: TickState) -> str:
        started = time.perf_counter()
        answer = self.tab.tick(state)
        self.ticks_ms.append((time.perf_counter() - started) * 1000)
        return answer

    def destroy(self) -> None:
        self.tab.destroy()


def main() -> None:
    window_id = open_window()
    try:
        check(window_id)
    finally:
        safari(f"close window id {window_id}", missing_ok=True)
    print("Smoke test passed.")


def check(window_id: int) -> None:
    def javascript(script: str) -> str | None:
        return safari(f"do JavaScript {literal(script)} in tab 1 of window id {window_id}")

    wait_for_load(javascript)
    page_before = javascript("document.documentElement.outerHTML")

    tab = SafariTab(window_id, 1)
    sentences = tab.start()
    assert sentences == parse_init(INIT_ANSWER.read_text(encoding="utf-8")), sentences
    print(f"ok: init found the {len(sentences)} sentences WebKit finds")

    assert tab.tick(TickState(2)) == "[]"
    highlighted = javascript(
        "[...CSS.highlights.get('lector-sentence')].map((range) => range.toString()).join('|')"
    )
    assert highlighted == sentences[2].text, highlighted
    rules = javascript(
        "document.adoptedStyleSheets.flatMap((sheet) => [...sheet.cssRules])"
        ".map((rule) => rule.cssText).join('|')"
    )
    assert rules == (
        "::highlight(lector-sentence) { background-color: rgba(255, 214, 10, 0.3); }"
    ), rules
    print("ok: the highlight covers sentence 3, styled from the adopted style sheet")

    timed = TimedTab(tab)
    started = time.perf_counter()
    ended = read(timed, FakeSynth(), sentences, ReadingSettings("af_heart", 2.0))
    assert ended == Ended("finished"), ended
    ticks = timed.ticks_ms
    print(
        f"ok: a silent reading ran to the end in {time.perf_counter() - started:.1f} s,"
        f" {len(ticks)} ticks, Safari's answer p50 {statistics.median(ticks):.1f} ms,"
        f" max {max(ticks):.1f} ms"
    )
    assert javascript(LEFTOVERS) == '["undefined",0,0]'
    assert javascript("document.documentElement.outerHTML") == page_before
    print("ok: the page is as it was, with nothing of Lector's left")

    reloaded = SafariTab(window_id, 1)
    reloaded.start()
    javascript("location.reload()")
    assert until_gone(reloaded), "a reloaded page never answered gone"
    print("ok: a reloaded page has gone")

    wait_for_load(javascript)
    closed = SafariTab(window_id, 1)
    closed.start()
    safari(f"close window id {window_id}")
    assert closed.tick(TickState(0)) == GONE
    closed.destroy()
    print("ok: a closed window has gone, and destroying its page does nothing")


def open_window() -> int:
    """A new Safari window on the article fixture, by its id."""
    if run_applescript('return (application "Safari" is running) as text') != "true":
        raise SystemExit("Safari isn't running.")
    answer = safari(
        "set earlier to id of every window\n"
        f"make new document with properties {{URL:{literal(FIXTURE)}}}\n"
        "repeat with opened in windows\n"
        "if earlier does not contain {id of opened} then return id of opened as text\n"
        "end repeat"
    )
    return int(str(answer))


def safari(commands: str, *, missing_ok: bool = False) -> str | None:
    try:
        return run_applescript(f'tell application "Safari"\n{commands}\nend tell')
    except SafariError:
        if missing_ok:
            return None
        raise


def wait_for_load(javascript: Callable[[str], str | None]) -> None:
    deadline = time.monotonic() + 10
    # A new window shows a blank page, already complete, before it starts on the fixture.
    loaded = (
        f"String(location.href === {json.dumps(FIXTURE)} && document.readyState === 'complete')"
    )
    while javascript(loaded) != "true":
        assert time.monotonic() < deadline, "the page never finished loading"
        time.sleep(0.1)


def until_gone(tab: SafariTab) -> bool:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if tab.tick(TickState(0)) == GONE:
            return True
        time.sleep(0.04)
    return False


if __name__ == "__main__":
    main()
```

- [x] **Step 2: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `220 passed, 3 warnings`; ruff clean; `49 files already formatted`; basedpyright `0 errors`; tsc clean; Biome `Checked 6 files`

- [x] **Step 3: Run it** (agent; it opens and closes its own Safari window, silently)

Run: `uv run scripts/smoke_safari.py`
Expected:

```
ok: init found the 16 sentences WebKit finds
ok: the highlight covers sentence 3, styled from the adopted style sheet
ok: a silent reading ran to the end in 5.6 s, 133 ticks, Safari's answer p50 … ms, max … ms
ok: the page is as it was, with nothing of Lector's left
ok: a reloaded page has gone
ok: a closed window has gone, and destroying its page does nothing
Smoke test passed.
```

(p50 was 4.9 to 6.7 ms and max 25.6 to 27.7 ms across scratch runs.)

- [x] **Step 4: Commit (owner)**: `Add a silent smoke script that checks the bridge and page script in a real Safari window of its own`

## Task 6: Keep one highlight so Safari repaints it

The listening run found that Safari repaints neither a replaced nor a deleted highlight (D6). The page script now keeps one `Highlight` for its life: registered when it loads, emptied and refilled per sentence, and emptied in `destroy` before its entry is deleted. The tests pin the object staying the same and being emptied; they can't see the paint, which the listening run in Task 7 checks.

- [x] **Step 1: Change the page script's tests:** `tests/page/test_page_script.py`

A sentence outside the article now leaves the highlight empty (H1a), and two new tests pin the one object and the emptying in `destroy`.

```diff
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -190,12 +190,36 @@
     init(page)
     tick(page, {"cur": 2})
     tick(page, {"cur": 16})
-    assert highlighted(page) is None
+    assert highlighted(page) == []
     tick(page, {"cur": 2})
     tick(page, {"cur": -1})
-    assert highlighted(page) is None
+    assert highlighted(page) == []
+
+
+# Safari repaints a highlight whose ranges change, but not one replaced or deleted in the
+# registry, so the highlight must stay the same object and be emptied before it goes.
+def test_the_highlight_is_one_object_for_the_whole_reading(page: Page) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    init(page)
+    tick(page, {"cur": 2})
+    page.evaluate("() => { window.__first = CSS.highlights.get('lector-sentence'); }")
+    for cur in (5, 16, 0):
+        tick(page, {"cur": cur})
+    assert page.evaluate("() => CSS.highlights.get('lector-sentence') === window.__first")
+    assert highlighted(page) == ["The Quiet Orchard"]
 
 
+def test_destroy_empties_the_highlight_before_removing_it(page: Page) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    init(page)
+    tick(page, {"cur": 3})
+    page.evaluate("() => { window.__shown = CSS.highlights.get('lector-sentence'); }")
+    page.evaluate("window.__lector.destroy()")
+    assert page.evaluate("() => window.__shown.size") == 0
+
+
 def test_tick_answers_no_commands_when_none_were_given(page: Page) -> None:
     open_fixture(page, "article.html")
     inject(page)
```

- [x] **Step 2: Change the bridge test that counts highlights:** `tests/safari/test_bridge.py` (D7)

```diff
--- a/tests/safari/test_bridge.py
+++ b/tests/safari/test_bridge.py
@@ -109,7 +109,7 @@
     tab = started(safari)
     started(safari)
     tab.destroy()
-    assert lector_globals(safari.page) == ["object", 0]
+    assert lector_globals(safari.page) == ["object", 1]
 
 
 def test_an_error_thrown_on_the_page_is_raised_with_its_message(safari: WebKitSafari) -> None:
```

- [x] **Step 3: Run them to see them fail**

Run: `uv run pytest tests/page/test_page_script.py tests/safari/test_bridge.py -q`
Expected: `4 failed, 50 passed`:
- `test_a_current_sentence_outside_the_article_clears_the_highlight`: `assert None == []`
- `test_the_highlight_is_one_object_for_the_whole_reading`: `assert False`
- `test_destroy_empties_the_highlight_before_removing_it`: `assert 1 == 0`
- `test_destroy_leaves_another_readings_page_script`: `assert ['object', 0] == ['object', 1]`

- [x] **Step 4: Keep one highlight:** `page/page_script.ts`

Three regions, so it's applied as one write of the whole file, checked with `cmp` against the scratch copy.

```diff
--- a/page/page_script.ts
+++ b/page/page_script.ts
@@ -44,11 +44,15 @@
   const segmenter = new Intl.Segmenter("en", { granularity: "sentence" });
 
   // The current sentence is drawn through the CSS Custom Highlight API, styled from an
-  // adopted style sheet, so neither touches the page's DOM.
+  // adopted style sheet, so neither touches the page's DOM. It's one Highlight for the
+  // script's life, emptied and refilled: Safari repaints a highlight when its ranges change,
+  // but not when its registry entry is replaced or deleted.
   const HIGHLIGHT = "lector-sentence";
   const style = new CSSStyleSheet();
   style.replaceSync(`::highlight(${HIGHLIGHT}) { background-color: rgba(255, 214, 10, 0.3); }`);
   document.adoptedStyleSheets = [...document.adoptedStyleSheets, style];
+  const current = new Highlight();
+  CSS.highlights.set(HIGHLIGHT, current);
 
   function paragraphText(element: Element): number {
     let total = 0;
@@ -235,9 +239,9 @@
   function highlight(index: number): void {
     if (index === highlighted) return;
     highlighted = index;
+    current.clear();
     const sentence = sentences[index];
-    if (sentence === undefined) CSS.highlights.delete(HIGHLIGHT);
-    else CSS.highlights.set(HIGHLIGHT, new Highlight(rangeOf(sentence)));
+    if (sentence !== undefined) current.add(rangeOf(sentence));
   }
 
   const lector: LectorPage = {
@@ -257,6 +261,8 @@
     },
     destroy() {
       document.removeEventListener("keydown", onKeyDown, true);
+      // Emptied first, so Safari repaints the sentence it last showed.
+      current.clear();
       CSS.highlights.delete(HIGHLIGHT);
       document.adoptedStyleSheets = document.adoptedStyleSheets.filter((sheet) => sheet !== style);
       delete window.__lector;
```

- [x] **Step 5: Say in the smoke script that the paint is checked by eye:** `scripts/smoke_safari.py`

```diff
--- a/scripts/smoke_safari.py
+++ b/scripts/smoke_safari.py
@@ -10,7 +10,8 @@
 
 Needs Safari running, with Develop ▸ Allow JavaScript from Apple Events on. The ⌥-keys
 aren't pressed here: pressing them takes an Accessibility grant, and would type into
-whatever window is in front.
+whatever window is in front. Nor is what Safari paints: the highlight is checked in the
+page, and only someone watching sees whether the screen keeps up with it.
 """
 
 import json
```

- [x] **Step 6: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `222 passed, 3 warnings`; ruff clean; `49 files already formatted`; basedpyright `0 errors`; tsc clean; Biome `Checked 6 files`

- [x] **Step 7: Run the smoke script** (agent, once the owner says Safari is free; it opens and closes its own window, silently)

Run: `uv run scripts/smoke_safari.py`
Expected: the six `ok:` lines in Task 5's Step 3, ending `Smoke test passed.` Observed 2026-11-12 on the real tree: all six, the silent reading `5.9 s, 132 ticks, Safari's answer p50 6.5 ms, max 26.1 ms`, and no window left open.

- [x] **Step 8: Commit (owner)**: `Keep one highlight for the whole reading, emptied and refilled, so Safari repaints every sentence change`

## Task 7: The owner's listening run, then close out the slice

- [x] **The first listening run (owner, 2026-11-12)** found everything working except the highlight's repaint after a jump or a speed change (D6), fixed in Task 6.
- [x] **The listening run (owner), again after Task 6 (2026-11-12): the highlight follows as expected.** With the test article (`https://www.equator.org/articles/arundhati-roy-artificial-intelligence`) as the current tab of Safari's front window, run `uv run lector read` and check:
  - it prints `Found … sentences. Loading the voice…` within a second;
  - speech starts about a second after the load;
  - the status line counts sentences;
  - the highlight follows the audio, and after ⌥-key jumps and a big speed change the old sentence clears as the new one lights, with no scrolling or clicking;
  - each ⌥-key works on the page: ⌥Space pauses and resumes (the status line says `paused`); ⌥← and ⌥→ move a sentence; ⌥↑ and ⌥↓ move a paragraph; ⌥= and ⌥− change the speed at the next sentence, with the arrow shown until then;
  - Ctrl-C prints `Stopped.` and leaves the page with no highlight.

  The exit walk in the close-out slice chains these with `--changes now`, reloads, navigation and the network check.
- [x] Review the slice's diffs end to end (agent)
- [x] Amend the spec (agent): §5's starting order (M3); §4.1 with the bridge as built (the wrapper, -1728 and an empty answer meaning gone, `destroy` once); §9's bridge question settled.
- [x] Record what was learned (agent):
  - AGENTS.md's stack notes: -1728 and an empty answer both mean the tab has gone; `is running` checks without launching; tests must not import `huggingface_hub` before `KokoroSynth` (D4); Safari keeps a closed window in its scripting model for a while; the PyObjC file-level comment now also covers `bridge.py` and `test_bridge.py`; Safari repaints a custom highlight when its ranges change but not when its registry entry is replaced or deleted, so the page script keeps one `Highlight` and empties it (D6), and only eyes on the page catch a regression.
  - The roadmap: the page script's exposure to page JavaScript joins the security review thread; an `alert()` or `beforeunload` prompt stalling the tick joins the any-article phase's extraction hardening; the voice list for `--voice` joins the any-article phase's voice menu (B4).
- [x] Add a *Use* section to the README for `lector read` and the smoke script (agent)
- [x] Write the slice index's Result note and tick this plan's boxes (agent)
- [x] Merge (owner): `git checkout main && git merge phase1-slice7-bridge`

## Done when

- The owner's listening run in Task 7 holds: the test article is read aloud with the highlight following and every ⌥-key working.
- The smoke script passes in real Safari.
- After Task 6, the highlight repaints in real Safari: each old sentence clears as the next lights, after jumps and speed changes alike.
- All gates are green: `222 passed, 3 warnings`, `49 files already formatted`.

## Self-review

- **Index coverage.** Each item in the Slice 7 index entry has a task:
  - the bridge (front window and tab, inject, `init`, the token-checked tick wrapper, Safari errors meaning gone, `destroy`): Task 1;
  - `lector.cli` with the console script, `--voice`, `--speed`, `--changes` and the status line: Tasks 3–4;
  - the torch warnings and the early `--voice` check, including `KokoroNotDownloaded` as one line: Tasks 3–4;
  - no sentences giving a one-line message: Task 4;
  - the smoke script and its four Safari checks: Task 5;
  - `destroy` tolerating a gone page: Task 1;
  - the status line redrawn once per tick by the command: Tasks 2–3;
  - Ctrl-C while Kokoro loads, `PortAudioError`, and a failed reading's message: Task 4.

  The index's "unknown first letter refused" is B4, and its well-formed-but-unknown remainder is re-homed in Task 7.
- **Spec coverage.** §4.1's contract calls (`InitRequest(token).to_json()`, `TickState(...).to_json()`, `parse_init`, `parse_commands` in the reader) are as specified; §4.2 invariant 2 holds, since all `NSAppleScript` use is on the main thread (the bridge is only called from `main` and the tick); §4.3's safety boundary holds, since the smoke script opens its own window and writes silence.
- **Placeholder scan.** None: every code block is generated from the scratch commits.
- **Names.** `after_tick` is the same in `Reader`, `read`, `main` and the tests. `SafariTab.start` answers `tuple[Sentence, ...]`, as `main` and `FakeTab` use. `GONE` comes from `lector.safari.contract` everywhere.
- **Deferred, with homes:** the voice list (any-article phase, voice menu); a page that blocks JavaScript (any-article phase, extraction hardening); the page's access to `window.__lector` (security review thread); Apple Events and Automation guidance (menu bar phase, first-run checks); sturdier tab identity (any-article phase, already in the roadmap); the exit walk (close-out slice).
