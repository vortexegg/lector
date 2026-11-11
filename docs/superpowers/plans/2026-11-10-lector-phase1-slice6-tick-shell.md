# Lector Phase 1 · Slice 6 — Tick shell: Implementation Plan

This slice builds the shell that drives a reading: a `Reader` that moves one reading on a tick at a time (the page's commands, the player's finished sentence, the engine's audio, the session's actions), and a host that runs it on AppKit's main run loop every 40 ms, with Ctrl-C ending it cleanly. The page is reached through a `Page` protocol, so everything here is tested against a fake page, the fake synth, and the real player driven by a stand-in for the audio device. Nothing here talks to Safari: the bridge that implements `Page` over `NSAppleScript`, and the `lector read` command, are the bridge slice's.

Source of truth for the design is [the spec](../specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md) §2, §4.1–4.2 and §9; the slice's scope is the Slice 6 entry in [the index](2026-11-07-lector-phase1-slices.md).

Branch: `phase1-slice6-tick-shell`, off `main` at `cb986ab`.

## Global constraints

- **Files touched, and only these:** `pyproject.toml`, `uv.lock`, `src/lector/safari/contract.py`, `src/lector/app/reader.py` (new), `src/lector/app/host.py` (new), `tests/app/fakes.py` (new), `tests/app/test_reader.py` (new), `tests/app/test_host.py` (new). The agent edits and commits the docs: this plan, the slice index, the spec and `AGENTS.md`.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`). Each task is its own commit, and the commit is the owner's.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in plan order. Where a task changes several separate regions of a file, the agent applies them as one write of the whole file, checked byte-identical to the scratch copy first.
- **One dependency added:** `pyobjc-framework-cocoa` 13.0 (released 2026-10-30, the latest). No permission-file changes: every new path sits under `src/` or `tests/`, which both files already gate.
- **Nothing touches Safari or plays sound.** The host tests run the real `NSApplication` run loop in the test process, with the accessory policy (no Dock icon, no window), and a fake audio device.

## Decisions made before planning

Agreed with the owner on 2026-11-10, on the agent's recommendations. M is mechanism, B is behaviour, T is testing.

1. **M1. Our own run and stop, not `PyObjCTools.AppHelper`.** In PyObjC 13.0's source, `AppHelper.stopEventLoop` and its Ctrl-C handler (`installMachInterrupt`) both end in `NSApp().terminate_`, which calls C `exit()` and skips every Python `finally` block, which is where a reading closes its stream, its engine and the page script. `runEventLoop` also shows an alert panel on an unexpected exception. Instead: `app.run()`, stopped with `app.stop_(None)` plus a posted application-defined event (`stop:` waits for an event to take effect; without one, `run()` never returned in scratch). Ctrl-C is a Python `signal.signal(SIGINT, …)` handler, which CPython runs in the main thread at the next Python callback, the next tick: it took 16 ms in scratch. The handler only sets a flag, since it can run in the middle of a tick, and the previous handler is restored when `run` returns.
2. **M2. The tick never raises.** An exception escaping an `NSTimer` block is swallowed with no output, and the timer stops firing while `isValid` still answers true (seen in scratch: stuck at 3 ticks, no traceback, the process hung). So `Reader.tick` catches everything: `ContractError`, `SynthesisError` and `PlayerError` end the reading as `failed` with their message and their cause's; anything else does the same and is also kept as `Reader.error`, which `read` raises once the page, output and engine are closed.
3. **M3. PyObjC's untyped names stay in `host.py`.** basedpyright reports every `from AppKit import …` as an unknown import symbol, since PyObjC makes its names at run time. A file-level `# pyright: reportAttributeAccessIssue=false` contains it to `host.py` (and `test_host.py`), and `reader.py` imports no PyObjC at all, so it stays fully checked. Rejected: a per-line ignore on every PyObjC line, and hand-written stubs.
4. **B1. Each tick: commands, then the finished sentence, then audio. This is a deviation from the index.** The index and spec §9 put the finished flag first, from a hazard reproduced against the session alone: a restart, then a cache hit, then a *stale* finished flag skips the sentence. Against the real `Player`, which makes a new track on every `play` and drops it on `stop`, a finished flag read when it's stepped can't be stale; in scratch, none of the six orders skipped a sentence that way, and only reading the flag at the start of the tick but stepping it at the end did. The order does decide what a key pressed in the tick a sentence finishes means. "Finished" is when its last audio reaches the device, about 15 to 55 ms before it's heard, so commands go first and mean what the listener is hearing: ⌥→ goes to the next sentence (finished-first skipped it), and ⌥← on a sentence over 1.5 s restarts it. Audio goes last, so the next sentence starts in the tick the last one finishes, with no gap added. The three tests that pin it are in Task 2; between them, each of the other five orders fails at least one. Task 5 amends the index and spec §9.
5. **B2. A command's position is 0 while the current sentence's audio isn't loaded.** After a sentence finishes, the player still holds it until the next `play`, so its `position_s` describes the sentence before. Without this, ⌥← while the next sentence is being made restarted that sentence instead of going back (seen in scratch). Every order needs it.
6. **B3. How a reading ends.** `read()` returns `Ended(reason, message)`, `reason` one of `finished`, `gone`, `interrupted` or `failed`, so the bridge slice's command can choose its words and exit code. Ending stops the player at once. On the way out, `read` destroys the page script (unless the page has gone), then closes the output, then the engine. Closing the output plays out what the device already holds (`OutputStream.__exit__` calls `stop()`, which "waits until all pending audio buffers have been played"), so the last sentence's tail isn't cut. Closing the engine waits for the sentence it's making.
7. **T1. The page seam is a `Page` protocol**, `tick(state: TickState) -> str` (the page's answer as JSON text, or `GONE`) and `destroy()`. `GONE = "gone"` joins the contract module. The bridge slice implements it, mapping the Safari error a closed tab gives to `GONE`.
8. **T2. Reader tests call `tick()` by hand**, with an `Engine` over `FakeSynth` and the real `Player`, whose callback the test calls as the device would. **T3. Host tests run the real `NSApplication` loop in pytest**, with a thread calling the player's callback as PortAudio does, about 20 times faster than real time. The done-when run reads `tests/contract/init-answer.json`'s 16 sentences to the end.

### Deviations found in scratch, disclosed here

- **D1. `repeat(call, interval_s)` is public in `host.py`.** Spec invariant 5 (every run-loop timer in the common modes) had no enforcement. Pulling the timer out lets a test run the main run loop in `NSEventTrackingRunLoopMode`, the mode an open menu uses, and count fires; with the timer in the default mode, that test fails. The menu bar phase's timers can use it too.
- **D2. The terminal status line is the bridge slice's.** Spec §9 lists its redraw under this slice, but the index already gives the status line to `lector.cli`. `Reader.reading` is public, so the command can draw from it each tick. Task 5 amends spec §9.

Names introduced here: `GONE`; in `lector.app.reader`, `Reader` (`tick`, `interrupt`, `reading`, `ended`, `error`), `Ended`, `Reason`, `Page`; in `lector.app.host`, `read`, `run`, `repeat`, `TICK_S`; in the tests, `FakePage`.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `cb986ab` and run there, one commit per task. The copy was an archive of `HEAD` plus the gitignored `wheels/`, then `npm ci`, then `uv sync` with `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`. The code blocks in this plan were taken from those commits, not retyped. Each task's **Expected:** line was observed in that copy. **One translation:** `ruff format --check` counts Markdown files, and this plan file post-dates the scratch base, so the real tree reads one higher than scratch (scratch 37, 40, 40, 42 → real 38, 41, 41, 43).

Specifically checked, rather than assumed:

- **`AppHelper` in PyObjC 13.0**, read in `PyObjCTools/AppHelper.py`: `stopEventLoop`, `PyObjCAppHelperRunLoopStopper.stop` and `machInterrupt` all reach `NSApp().terminate_` when an `NSApplication` exists (M1).
- **`app.run()` / `app.stop_` plus a posted event**, in a throwaway script and then in the tests: `run()` returns and `finally` runs; it runs again in the same process (every host test does this); without the posted event it never returned (killed by `timeout` after 8 s).
- **Ctrl-C**: a Python SIGINT handler, with `os.kill(os.getpid(), SIGINT)` from another thread during `app.run()`, ran 15.8 to 16.0 ms after the signal was sent.
- **An exception in a timer block**: no output, the timer stuck at 3 fires with `isValid()` true, and the process hung (M2).
- **The event order**, against the real `Player`, `Engine(FakeSynth())` and the session, for all six orders and for ⌥→ and ⌥← in the tick sentence 1 (2.1 s) finishes: only finished-first orders sent ⌥→ to sentence 3; no order with live reads skipped a sentence on ⌥←; reading the finished flag at the tick's start and stepping it last did (B1). Without B2, ⌥← restarted sentence 2 under every order.
- **basedpyright 1.40 on PyObjC**: `from AppKit import NSApplication` and the rest are each an error, "unknown import symbol (reportAttributeAccessIssue)"; the file-level comment clears them. `NSEventTrackingRunLoopMode` is in `AppKit`, not `Foundation`. basedpyright and pytest both resolve `from fakes import FakePage` from the test file's own folder, with no `__init__.py`.
- **sounddevice 0.5.6**: `OutputStream.__exit__` calls `stop()` then `close()`, and `stop()` drains the device's buffers (B3).
- **The tests catch what they claim**, by mutation, with `PYTHONDONTWRITEBYTECODE=1` (see the next point). Each of the five other event orders failed one to three of the three order tests. Each of these failed exactly one test: no position 0 while unloaded; no player stop on ending; an interrupt that ends the reading at once instead of at the next tick; keeping an expected error as `Reader.error`; the timer in the default mode; not restoring the SIGINT handler; destroying a page that has gone; not raising `Reader.error`. Destroying the page after the output closed failed 3.
- **A trap in the mutation runs themselves**: rewriting a module to a variant of the same size within the same second left Python's cached bytecode in use, since the `.pyc` check compares only modification time and size, so each run tested the variant before it. Every figure above is from runs with bytecode caching off.
- **Stable**: `tests/app` passed 10 runs out of 10 (17 tests, 1.76 to 1.81 s), and the whole suite twice more, with the host tests' run loop and Playwright's WebKit in the same process.
- **Each task's red** is named in its Step 2.

## Review focus

Inputs the tests don't exercise, and where each is handled:

- **Real Safari, a real device, real Kokoro.** The page is a fake, the device a thread, the synth instant. The bridge slice's smoke test and the owner's listening run are the checks; the exit walk judges the result end to end.
- **Ctrl-C before or after the run loop.** The handler is installed only while `run` is going. Ctrl-C while Kokoro loads, or while `read` is closing the engine (which waits for the sentence being made, up to about 3 s for a very long one), raises `KeyboardInterrupt` as usual: the `with` blocks still close the output and the engine, but the page script isn't destroyed if the reading hadn't ended. The bridge slice's command owns what happens around `read`.
- **The audio device failing to open.** `output` raising `sounddevice.PortAudioError` comes straight out of `read` before anything is injected or ticked. The bridge slice's command turns it into a message; device changes mid-reading are the menu bar phase's.
- **`destroy` failing** because the page went away between the last tick and the end. The fake can't do this; the bridge slice's `Page` decides whether a Safari error from `destroy` is ignored.
- **The highlight lags a key by one tick.** The page gets the sentence to highlight before the tick's commands move it, so a skip shows on the page up to 40 ms after it's heard. Too small to matter; the exit walk can judge it.

---

## Task 1: PyObjC

Declare `pyobjc-framework-cocoa`, which brings `pyobjc-core`. Nothing imports it yet, so the tests are unchanged.

- [x] **Step 1: Declare it** in `pyproject.toml`:

```diff
@@ -9,6 +9,7 @@ dependencies = [
     "kokoro>=0.9.4",
     "misaki[en]>=0.9.4",
     "numpy>=2.5.4",
+    "pyobjc-framework-cocoa>=13.0",
     "sounddevice>=0.5.6",
 ]
```

- [x] **Step 2: Lock and install** (agent, per-command approval)

Run: `uv sync`, then `diff uv.lock <scratch copy's uv.lock>`
Expected: `pyobjc-core==13.0` and `pyobjc-framework-cocoa==13.0` installed; no difference from scratch's `uv.lock` (25 lines added: the two packages and their entries under `lector`)

- [x] **Step 3: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `149 passed, 3 warnings`; `All checks passed!`; `38 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 6 files`

- [x] **Step 4: Commit (owner)** — `Add PyObjC's Cocoa bindings for the app's run loop`

## Task 2: The reader

`Reader` moves one reading on a tick at a time: it gives the page the sentence to highlight, takes its commands, tells the session what the player and engine report, in the order B1 sets, and carries out the session's actions. It keeps the session's latest `due` from `Synthesize`, so it polls the engine for exactly the audio the session is waiting for. Errors arrive in Task 3; here an error would still escape `tick`.

- [x] **Step 1: Write the fake page** in `tests/app/fakes.py` (new):

```python
import json

from lector.safari.contract import GONE, TickState


class FakePage:
    """Stands in for the page script behind the bridge. It records the sentence each tick
    highlights, and answers each tick with the commands pressed since the last one."""

    def __init__(self, log: list[str] | None = None) -> None:
        self.highlighted: list[int] = []
        self.gone = False
        self.failure: Exception | None = None
        self._pressed: list[dict[str, object]] = []
        self._log = log if log is not None else []

    def press(self, *commands: dict[str, object]) -> None:
        self._pressed.extend(commands)

    def tick(self, state: TickState) -> str:
        if self.failure is not None:
            raise self.failure
        if self.gone:
            return GONE
        self.highlighted.append(state.current)
        answer, self._pressed = json.dumps(self._pressed), []
        return answer

    def destroy(self) -> None:
        self._log.append("destroy")
```

- [x] **Step 2: Write the failing tests** in `tests/app/test_reader.py` (new):

```python
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import numpy as np
from fakes import FakePage

from lector.app.reader import Ended, Reader
from lector.core.engine import Engine, FakeSynth, Speech, Synth
from lector.core.player import BLOCK_FRAMES, Player
from lector.core.session import ReadingSettings, Rendition, Sentence

# 21 words each, so 2.1 s of fake speech: past the 1.5 s after which going back restarts.
SENTENCES = tuple(Sentence(f"Sentence {i} {'word ' * 19}end.", i // 2) for i in range(6))


def rendition(index: int) -> Rendition:
    return Rendition(index, "af_heart", 1.0)


@contextmanager
def reading(page: FakePage, synth: Synth | None = None) -> Iterator[tuple[Reader, Player, Engine]]:
    player = Player()
    with Engine(synth or FakeSynth(), [s.text for s in SENTENCES]) as engine:
        settings = ReadingSettings("af_heart", 1.0)
        yield Reader(page, engine, player, SENTENCES, settings), player, engine


def block(player: Player) -> None:
    """One block of the audio device's callback."""
    player.callback(np.zeros((BLOCK_FRAMES, 1), np.float32), BLOCK_FRAMES, None, None)


def play_out(player: Player) -> None:
    """Hand the device all of the sentence loaded."""
    while player.finished is None:
        block(player)


def tick_until(reader: Reader, done: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5
    while not done():
        assert time.monotonic() < deadline, "the reader never got there"
        reader.tick()
        time.sleep(0.002)


def made(engine: Engine, wanted: Rendition) -> Speech:
    deadline = time.monotonic() + 5
    while (speech := engine.get(wanted)) is None:
        assert time.monotonic() < deadline, f"{wanted} was never made"
        time.sleep(0.002)
    return speech


class HeldSynth(FakeSynth):
    """Makes every sentence at once except one, which waits until the test releases it."""

    def __init__(self, held: str) -> None:
        super().__init__()
        self.held = held
        self.release = threading.Event()

    def synthesize(self, text: str, voice: str, speed: float) -> Speech:
        if text == self.held:
            self.release.wait(timeout=5)
        return super().synthesize(text, voice, speed)


def test_a_reading_plays_every_sentence_to_the_end() -> None:
    page = FakePage()
    with reading(page) as (reader, player, _):
        deadline = time.monotonic() + 10
        while reader.ended is None:
            assert time.monotonic() < deadline, "the reading never ended"
            reader.tick()
            if reader.reading.loaded is not None:
                play_out(player)
            time.sleep(0.002)
    assert reader.ended == Ended("finished")
    assert list(dict.fromkeys(page.highlighted)) == list(range(len(SENTENCES)))


def test_a_key_reaches_the_session_and_the_player() -> None:
    page = FakePage()
    with reading(page) as (reader, player, _):
        tick_until(reader, lambda: reader.reading.loaded is not None)
        page.press({"cmd": "toggle"})
        reader.tick()
        assert reader.reading.status == "paused"
        block(player)
        assert player.position_s == 0.0


def test_the_next_sentence_starts_in_the_tick_the_last_one_finishes() -> None:
    with reading(FakePage()) as (reader, player, engine):
        tick_until(reader, lambda: reader.reading.loaded == rendition(0))
        made(engine, rendition(1))
        play_out(player)
        reader.tick()
        assert reader.reading.loaded == rendition(1)


def test_next_as_a_sentence_finishes_goes_to_the_sentence_after_it() -> None:
    # The sentence is still being heard when its last audio reaches the device, so the key
    # means the sentence after it, not the one after that.
    page = FakePage()
    with reading(page) as (reader, player, engine):
        tick_until(reader, lambda: reader.reading.loaded == rendition(0))
        made(engine, rendition(1))
        play_out(player)
        page.press({"cmd": "next"})
        reader.tick()
        assert reader.reading.current == 1


def test_previous_as_a_long_sentence_finishes_restarts_it() -> None:
    page = FakePage()
    with reading(page) as (reader, player, engine):
        tick_until(reader, lambda: reader.reading.loaded == rendition(0))
        play_out(player)
        tick_until(reader, lambda: reader.reading.loaded == rendition(1))
        made(engine, rendition(2))
        play_out(player)
        page.press({"cmd": "prev"})
        reader.tick()
        assert reader.reading.loaded == rendition(1)


def test_previous_while_the_next_sentence_is_made_goes_back_to_the_one_before() -> None:
    # The player still holds the finished sentence's audio, and its position is no guide to
    # where the reading is.
    synth = HeldSynth(SENTENCES[2].text)
    page = FakePage()
    with reading(page, synth) as (reader, player, _):
        tick_until(reader, lambda: reader.reading.loaded == rendition(0))
        play_out(player)
        tick_until(reader, lambda: reader.reading.loaded == rendition(1))
        play_out(player)
        reader.tick()
        assert (reader.reading.current, reader.reading.loaded) == (2, None)
        page.press({"cmd": "prev"})
        reader.tick()
        assert reader.reading.current == 1
        synth.release.set()


def test_a_page_that_has_gone_ends_the_reading_and_silences_it() -> None:
    page = FakePage()
    with reading(page) as (reader, player, _):
        tick_until(reader, lambda: reader.reading.loaded is not None)
        block(player)
        page.gone = True
        reader.tick()
        assert reader.ended == Ended("gone")
        assert player.position_s == 0.0


def test_an_interrupt_ends_the_reading_at_the_next_tick_and_ticks_stop() -> None:
    page = FakePage()
    with reading(page) as (reader, _, _):
        reader.tick()
        reader.interrupt()
        assert reader.ended is None
        reader.tick()
        assert reader.ended == Ended("interrupted")
        reader.tick()
        assert len(page.highlighted) == 1
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest tests/app`
Expected: collection error, `ImportError: cannot import name 'GONE' from 'lector.safari.contract'`

- [x] **Step 4: Add `GONE` to the contract** in `src/lector/safari/contract.py`:

```diff
@@ -29,6 +29,9 @@ from lector.core.session import (
 
 # The furthest one speed change can move: from one end of the range to the other.
 MAX_SPEED_CHANGE = MAX_SPEED - MIN_SPEED
+# The bridge's answer in place of the page's once the page has gone: reloaded, navigated
+# away from, or closed.
+GONE = "gone"
 
 
 class ContractError(ValueError):
```

- [x] **Step 5: Implement** in `src/lector/app/reader.py` (new):

```python
"""One reading, moved on a tick at a time from the app's main thread.

Each tick gives the page the sentence to highlight and takes the commands pressed since
the last tick, then tells the session what the player and the engine report, in that
order: commands, then a finished sentence, then audio that has arrived. Commands go first
because the player finishes a sentence as its last audio reaches the device, while it can
still be heard, so a key pressed then means what the listener hears. Audio goes last, so
the next sentence starts in the tick the last one finishes.
"""

from dataclasses import dataclass
from typing import Literal, Protocol

from lector.core.engine import Engine, Speech
from lector.core.player import Player
from lector.core.session import (
    Action,
    AudioReady,
    CommandGiven,
    End,
    Event,
    Pause,
    Play,
    ReadingSettings,
    Rendition,
    Resume,
    Sentence,
    SentenceFinished,
    Stop,
    Synthesize,
    start,
    step,
)
from lector.safari.contract import GONE, TickState, parse_commands

type Reason = Literal["finished", "gone", "interrupted", "failed"]


@dataclass(frozen=True, slots=True)
class Ended:
    reason: Reason
    message: str = ""


class Page(Protocol):
    def tick(self, state: TickState) -> str:
        """The page's answer: the commands pressed since the last tick, as JSON text, or
        `GONE` once the page has gone."""
        ...

    def destroy(self) -> None: ...


class Reader:
    """Reads one page's sentences through an engine and a player. Call it from one thread
    only, except `interrupt`."""

    def __init__(
        self,
        page: Page,
        engine: Engine,
        player: Player,
        sentences: tuple[Sentence, ...],
        settings: ReadingSettings,
    ) -> None:
        self._page = page
        self._engine = engine
        self._player = player
        self._due: Rendition | None = None
        self._interrupted = False
        self.ended: Ended | None = None
        self.reading, actions = start(sentences, settings)
        self._carry_out(actions)

    def interrupt(self) -> None:
        """End the reading at the next tick. Safe to call from a signal handler, which can
        run in the middle of a tick."""
        self._interrupted = True

    def tick(self) -> None:
        if self.ended is not None:
            return
        if self._interrupted:
            self._end(Ended("interrupted"))
            return
        answer = self._page.tick(TickState(self.reading.current))
        if answer == GONE:
            self._end(Ended("gone"))
            return
        for command in parse_commands(answer):
            # Until the current sentence's audio is loaded, the player still holds the
            # sentence before it, so its position says nothing about this one.
            position_s = self._player.position_s if self.reading.loaded is not None else 0.0
            self._step(CommandGiven(command, position_s))
        finished = self._player.finished
        if finished is not None:
            self._step(SentenceFinished(finished))
        if self._due is not None and (speech := self._engine.get(self._due)) is not None:
            self._step(AudioReady(self._due), speech)

    def _step(self, event: Event, speech: Speech | None = None) -> None:
        self.reading, actions = step(self.reading, event)
        self._carry_out(actions, speech)

    def _carry_out(self, actions: tuple[Action, ...], speech: Speech | None = None) -> None:
        for action in actions:
            match action:
                case Play(rendition):
                    # The session plays only the audio it was just told is ready.
                    assert speech is not None
                    self._player.play(rendition, speech)
                case Stop():
                    self._player.stop()
                case Pause():
                    self._player.pause()
                case Resume():
                    self._player.resume()
                case Synthesize(due):
                    self._due = due
                    self._engine.request(action)
                case End():
                    self._end(Ended("finished"))

    def _end(self, ended: Ended) -> None:
        if self.ended is None:
            self.ended = ended
            self._player.stop()
```

- [x] **Step 6: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `157 passed, 3 warnings` (8 in `tests/app/test_reader.py`); `All checks passed!`; `41 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 6 files`

- [x] **Step 7: Commit (owner)** — `Add the reader: one reading moved on each tick, commands before the finished sentence before new audio`

## Task 3: Failures end the reading

A run-loop timer whose callback raises stops firing without a word (M2), so `tick` must never raise. The errors a reading expects (a malformed command, a synth failure, an audio failure) end it as `failed`, with the message and the cause the engine and player wrap. Anything else ends it the same way and is kept as `error`, for `read` to raise in Task 4.

- [x] **Step 1: Write the failing tests**, added to the end of `tests/app/test_reader.py` after two blank lines:

```python
class FailingSynth:
    def synthesize(self, text: str, voice: str, speed: float) -> Speech:
        raise ValueError("no such voice")


def test_a_malformed_command_ends_the_reading_with_its_message() -> None:
    page = FakePage()
    with reading(page) as (reader, _, _):
        page.press({"cmd": "fly"})
        reader.tick()
    assert reader.ended == Ended("failed", "not a command: {'cmd': 'fly'}")
    assert reader.error is None


def test_a_synth_failure_ends_the_reading_with_its_cause() -> None:
    with reading(FakePage(), FailingSynth()) as (reader, _, _):
        tick_until(reader, lambda: reader.ended is not None)
    message = "synthesizing sentence 0 in af_heart at 1.0× failed: no such voice"
    assert reader.ended == Ended("failed", message)


def test_an_audio_failure_ends_the_reading_with_its_cause() -> None:
    with reading(FakePage()) as (reader, player, _):
        tick_until(reader, lambda: reader.reading.loaded is not None)
        # A buffer of the wrong shape makes the callback fail, as a broken device might.
        player.callback(np.zeros(BLOCK_FRAMES, np.float32), BLOCK_FRAMES, None, None)
        reader.tick()
    message = (
        "the audio callback failed: too many indices for array:"
        " array is 1-dimensional, but 2 were indexed"
    )
    assert reader.ended == Ended("failed", message)


def test_an_unexpected_error_ends_the_reading_and_is_kept_for_the_caller() -> None:
    page = FakePage()
    page.failure = RuntimeError("the page broke")
    with reading(page) as (reader, _, _):
        reader.tick()
    assert reader.ended == Ended("failed", "the page broke")
    assert reader.error is page.failure
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app`
Expected: `4 failed, 8 passed`; each error escapes `tick`: `ContractError: not a command: {'cmd': 'fly'}`, `SynthesisError: synthesizing sentence 0 in af_heart at 1.0× failed`, `PlayerError: the audio callback failed`, `RuntimeError: the page broke`

- [x] **Step 3: Implement** in `src/lector/app/reader.py`, four separate regions, so one write of the whole file:

```diff
@@ -11,8 +11,8 @@ the next sentence starts in the tick the last one finishes.
 from dataclasses import dataclass
 from typing import Literal, Protocol
 
-from lector.core.engine import Engine, Speech
-from lector.core.player import Player
+from lector.core.engine import Engine, Speech, SynthesisError
+from lector.core.player import Player, PlayerError
 from lector.core.session import (
     Action,
     AudioReady,
@@ -31,7 +31,7 @@ from lector.core.session import (
     start,
     step,
 )
-from lector.safari.contract import GONE, TickState, parse_commands
+from lector.safari.contract import GONE, ContractError, TickState, parse_commands
 
 type Reason = Literal["finished", "gone", "interrupted", "failed"]
 
@@ -53,7 +53,11 @@ class Page(Protocol):
 
 class Reader:
     """Reads one page's sentences through an engine and a player. Call it from one thread
-    only, except `interrupt`."""
+    only, except `interrupt`.
+
+    An error ends the reading as failed. One the reading doesn't expect is also kept as
+    `error`, for the caller to raise once it has closed everything.
+    """
 
     def __init__(
         self,
@@ -69,6 +73,7 @@ class Reader:
         self._due: Rendition | None = None
         self._interrupted = False
         self.ended: Ended | None = None
+        self.error: Exception | None = None
         self.reading, actions = start(sentences, settings)
         self._carry_out(actions)
 
@@ -78,8 +83,17 @@ class Reader:
         self._interrupted = True
 
     def tick(self) -> None:
-        if self.ended is not None:
-            return
+        """Move the reading on. This never raises: an exception escaping a run-loop timer
+        stops the timer without a word, so an error ends the reading instead."""
+        if self.ended is None:
+            try:
+                self._tick()
+            except Exception as error:
+                if not isinstance(error, ContractError | SynthesisError | PlayerError):
+                    self.error = error
+                self._end(Ended("failed", _describe(error)))
+
+    def _tick(self) -> None:
         if self._interrupted:
             self._end(Ended("interrupted"))
             return
@@ -125,3 +139,10 @@ class Reader:
         if self.ended is None:
             self.ended = ended
             self._player.stop()
+
+
+def _describe(error: Exception) -> str:
+    """The error's message, followed by its cause's: the engine and the player each raise
+    their own error from the one that failed on their thread."""
+    cause = error.__cause__
+    return f"{error}: {cause}" if cause is not None else str(error)
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `161 passed, 3 warnings` (12 in `tests/app/test_reader.py`); `All checks passed!`; `41 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 6 files`

- [x] **Step 5: Commit (owner)** — `End a reading on a malformed command, a synth or audio failure, or any other error, instead of raising from the tick`

## Task 4: The host and `read`

`run` ticks a reader every 40 ms on AppKit's main run loop, in the common modes, until the reading ends, and turns Ctrl-C into an interrupt (M1). `read` is one whole reading: a player, an engine and the audio output around a reader, and on the way out the page script destroyed, the output closed, then the engine (B3). The bridge slice's `lector read` calls `read` with the real page and `KokoroSynth`.

- [x] **Step 1: Write the failing tests** in `tests/app/test_host.py` (new):

```python
# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
import os
import signal
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

import numpy as np
import pytest
from AppKit import NSEventTrackingRunLoopMode
from fakes import FakePage
from Foundation import NSDate, NSRunLoop

from lector.app.host import read, repeat
from lector.app.reader import Ended
from lector.core.engine import FakeSynth
from lector.core.player import BLOCK_FRAMES, Player
from lector.core.session import ReadingSettings
from lector.safari.contract import parse_init

INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
ARTICLE = parse_init(INIT_ANSWER.read_text(encoding="utf-8"))
SETTINGS = ReadingSettings("af_heart", 1.0)


@pytest.fixture(autouse=True)
def watchdog() -> Iterator[None]:
    """Interrupt a reading that never ends, so its test fails instead of hanging."""
    timer = threading.Timer(10, os.kill, (os.getpid(), signal.SIGINT))
    timer.start()
    yield
    timer.cancel()


def fake_output(log: list[str]) -> Callable[[Player], AbstractContextManager[None]]:
    """Stands in for `output`: calls the player's callback from its own thread, as the audio
    device does, about twenty times faster than real time."""

    @contextmanager
    def open_output(player: Player) -> Iterator[None]:
        stopped = threading.Event()

        def device() -> None:
            block = np.zeros((BLOCK_FRAMES, 1), np.float32)
            while not stopped.is_set():
                player.callback(block, BLOCK_FRAMES, None, None)
                time.sleep(0.001)

        thread = threading.Thread(target=device, daemon=True)
        thread.start()
        try:
            yield
        finally:
            stopped.set()
            thread.join()
            log.append("output closed")

    return open_output


def test_a_reading_runs_on_the_run_loop_to_its_end_and_leaves_the_page() -> None:
    log: list[str] = []
    page = FakePage(log)
    ended = read(page, FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log))
    assert ended == Ended("finished")
    assert list(dict.fromkeys(page.highlighted)) == list(range(len(ARTICLE)))
    assert log == ["destroy", "output closed"]


def test_ctrl_c_ends_the_reading_and_closes_everything() -> None:
    log: list[str] = []
    page = FakePage(log)
    page.press({"cmd": "toggle"})  # paused, so only Ctrl-C can end it
    threading.Timer(0.3, os.kill, (os.getpid(), signal.SIGINT)).start()
    ended = read(page, FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log))
    assert ended == Ended("interrupted")
    assert log == ["destroy", "output closed"]
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler


def test_a_page_that_has_gone_is_not_destroyed() -> None:
    log: list[str] = []
    page = FakePage(log)
    page.gone = True
    ended = read(page, FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log))
    assert ended == Ended("gone")
    assert log == ["output closed"]


def test_an_unexpected_error_is_raised_once_everything_is_closed() -> None:
    log: list[str] = []
    page = FakePage(log)
    page.failure = RuntimeError("the page broke")
    with pytest.raises(RuntimeError, match="the page broke"):
        read(page, FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log))
    assert log == ["destroy", "output closed"]


def test_a_repeating_timer_keeps_firing_while_a_menu_is_open() -> None:
    fired: list[float] = []
    timer = repeat(lambda: fired.append(time.monotonic()), 0.01)
    try:
        # While a menu is open, the main run loop runs in the event-tracking mode.
        until = time.monotonic() + 0.2
        while time.monotonic() < until:
            NSRunLoop.mainRunLoop().runMode_beforeDate_(
                NSEventTrackingRunLoopMode, NSDate.dateWithTimeIntervalSinceNow_(0.05)
            )
    finally:
        timer.invalidate()
    assert len(fired) >= 10
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_host.py`
Expected: collection error, `ModuleNotFoundError: No module named 'lector.app.host'`

- [x] **Step 3: Implement** in `src/lector/app/host.py` (new):

```python
# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
"""Runs a reading on AppKit's main run loop, a tick every 40 ms.

AppKit's usual way out, `terminate:`, ends the process with C `exit()`, which skips every
Python `finally` block, so the loop is stopped with `stop:` instead and `run` returns.
Ctrl-C reaches the reading through a Python signal handler, which runs inside the next
tick.
"""

import signal
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from typing import Any

from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSEvent,
    NSEventTypeApplicationDefined,
)
from Foundation import NSPoint, NSRunLoop, NSRunLoopCommonModes, NSTimer

from lector.app.reader import Ended, Page, Reader
from lector.core.engine import Engine, Synth
from lector.core.player import Player, output
from lector.core.session import ReadingSettings, Sentence

TICK_S = 0.040


def read(
    page: Page,
    synth: Synth,
    sentences: Sequence[Sentence],
    settings: ReadingSettings,
    *,
    open_output: Callable[[Player], AbstractContextManager[None]] = output,
) -> Ended:
    """Read the sentences aloud until the reading ends, then leave the page as it was. An
    error the reading didn't expect is raised once the page, the audio output and the
    engine are closed."""
    player = Player()
    with Engine(synth, [s.text for s in sentences]) as engine, open_output(player):
        reader = Reader(page, engine, player, tuple(sentences), settings)
        ended = run(reader)
        if ended.reason != "gone":
            page.destroy()
    if reader.error is not None:
        raise reader.error
    return ended


def run(reader: Reader) -> Ended:
    """Tick the reader on the main run loop until its reading ends. Ctrl-C ends it."""
    app = NSApplication.sharedApplication()
    # No Dock icon and no menu bar of its own.
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)

    def tick() -> None:
        reader.tick()
        if reader.ended is not None:
            timer.invalidate()
            _stop(app)

    timer = repeat(tick, TICK_S)
    interrupt = signal.signal(signal.SIGINT, lambda *_: reader.interrupt())
    try:
        app.run()
    finally:
        timer.invalidate()
        signal.signal(signal.SIGINT, interrupt)
    assert reader.ended is not None
    return reader.ended


def repeat(call: Callable[[], None], interval_s: float) -> Any:
    """Call every `interval_s` on the main run loop until the timer returned is invalidated.
    The timer is in the common modes, so it keeps firing while a menu is open."""
    timer = NSTimer.timerWithTimeInterval_repeats_block_(interval_s, True, lambda _: call())
    NSRunLoop.mainRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)
    return timer


def _stop(app: Any) -> None:
    """Make `app.run()` return. `stop:` takes effect only once the app handles another
    event, so post one."""
    app.stop_(None)
    event = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(  # noqa: E501
        NSEventTypeApplicationDefined, NSPoint(0, 0), 0, 0.0, 0, None, 0, 0, 0
    )
    app.postEvent_atStart_(event, True)
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `166 passed, 3 warnings` (5 in `tests/app/test_host.py`, the whole of `tests/app` in about 1.8 s); `All checks passed!`; `43 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 6 files`

- [x] **Step 5: Commit (owner)** — `Run a reading on AppKit's run loop every 40 ms, stopping without terminate so Ctrl-C and every ending close the page, output and engine`

## Task 5: Close out the slice

- [x] Review the slice's diffs end to end, and walk the index's Slice 6 scope line by line against what landed (agent)
- [x] Amend the spec (agent): §4.1, the tick and the host as built (`Reader`, `Page`, `GONE`, `Ended`, `read`, `run`, `repeat`, the event order and why, position 0 while unloaded, the ending order); §9's tick-shell entry, settled, with the order changed from the session-only reproduction and the status line moved to the bridge slice
- [x] Amend the index (agent): Slice 6's event-order line, then its Result note; Slice 7's lines for what this slice re-homes there (the status line from `Reader.reading`, Ctrl-C and `PortAudioError` outside `read`, `destroy` after the page has gone, the `Page` it implements)
- [x] Add AGENTS.md stack notes (agent): `AppHelper` stops through `terminate:`, which skips `finally`, so stop with `stop:` plus a posted event; an exception in a timer block silently stops the timer; PyObjC modules carry the file-level `reportAttributeAccessIssue` comment; mutation runs need `PYTHONDONTWRITEBYTECODE=1`
- [x] Tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase1-slice6-tick-shell`

## Done when

`tests/app/test_host.py::test_a_reading_runs_on_the_run_loop_to_its_end_and_leaves_the_page` reads the 16 sentences of `init-answer.json` through the fake page, `FakeSynth` and the player on the real run loop to `Ended("finished")`; Ctrl-C, a page that has gone and an unexpected error each end a reading with the page, output and engine closed in that order; and all six gates are green at `166 passed`, `43 files already formatted`.

## Self-review

- **Index coverage.** The AppKit host with the accessory policy (Task 4); the common-modes tick, now tested (Task 4, D1); the wiring between the main thread, the synth worker and the player (Tasks 2 and 4); ending a reading (Tasks 2 to 4); Ctrl-C (Task 4); one `Engine` per reading around a synth made once, closed at the end (Task 4's `read` takes the synth); polling `engine.get(due)` and keeping that `Speech` for `Play` (Task 2); a `SynthesisError`, `PlayerError` or `ContractError` from either read ending the reading with its message (Task 3); one `Player` per reading with `output` open for its length (Task 4); `position_s` with each `CommandGiven` (Task 2, with B2); `SentenceFinished(player.finished)` (Task 2, second rather than first, per B1); `TickState(reading.current)` and `parse_commands` (Task 2); a `"gone"` answer (Tasks 2 and 4); the event-order test (Task 2's three order tests). The done-when run is Task 4's first test.
- **Spec invariants.** 2 (only the main thread touches the session): `Reader` is called only from the timer, and `interrupt` only sets a flag. 5 (common modes): tested by D1. 1 (the import boundary) is untouched: nothing here is in `lector.core`.
- **Names across tasks.** `GONE`, `FakePage`, `Ended`, `Reader.ended`, `Reader.error`, `Reader.interrupt` and `read`'s `open_output` are spelled the same in every task that uses them; Task 3's diff is against Task 2's file exactly.
- **Deferred, with homes.** The status line, Ctrl-C outside `read`, a device that won't open, and `destroy` after the page has gone: the bridge slice (Task 5 writes them into its index entry). The highlight's one-tick lag and the wait for the engine to close: the exit walk.
