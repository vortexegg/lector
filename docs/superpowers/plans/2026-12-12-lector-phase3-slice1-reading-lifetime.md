# Lector Phase 3 · Slice 1 — A reading started and ended inside the run loop: Implementation Plan

Today `lector read` runs AppKit's main loop for one reading and returns when it ends. The menu bar app needs the loop to keep running across readings, so this slice makes a reading something a caller opens and that closes itself in the tick it ends, gives the session the two commands the app will send (Stop reading, and a Pause that never resumes), lets the app hand the reader a command as the page does, and adds the lock that keeps to one reading at a time. Nothing sends Stop reading or Pause yet, and `lector read` reads as before, apart from refusing to start while another reading holds the lock. The app itself is slice 3.

Source of truth for the design is [the spec](../specs/2026-12-12-lector-phase-3-menu-bar-app-design.md) §4.1 (*A reading started and ended from inside the run loop*, *The session's two new commands*, *One reading at a time*) and §4.2; the slice's scope is the Slice 1 entry in [the index](2026-12-12-lector-phase3-slices.md).

Branch: `phase3-slice1-reading-lifetime`, off `main` at `5ce3962`.

## Global constraints

- **Files touched, and only these:** `src/lector/core/session.py`, `tests/core/test_session.py`, `src/lector/app/reader.py`, `tests/app/test_reader.py`, `src/lector/app/host.py`, `tests/app/fakes.py`, `tests/app/test_host.py`, `src/lector/app/lock.py` (new), `tests/app/test_lock.py` (new), `src/lector/cli.py`, `tests/test_cli.py`. Then the agent's docs: this plan, the spec, the slice index.
- **Every task ends green on every gate** (`uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in the order each task lists them (tests first). Each change is shown as a diff against the file as the task before left it. A file changed in more than one place is one whole-file Write, checked with `cmp` against the scratch-verified copy first.
- **The owner's Safari is the owner's.** The smoke script and the `lector read` run in Task 5 are the owner's, each step listed in the chat turn.

## Decisions made before planning

1. **The names** (agent): the host's `OpenReading` (a reading with its engine and audio output open), the session's commands `StopReading` and `PauseReading` (the actions `Stop` and `Pause` already exist, for the player), `End(reason)` with `EndReason` `"finished"` or `"stopped"`, and `Reader.give(command)`. The spec says "Stop reading" and "Pause"; Task 5 records the names there.
2. **A tick takes the page's commands before the app's** (agent). Both arrive between two ticks and either order is defensible; fixing one makes a pause from the menu and a toggle on the page in the same tick mean the same thing every time. A test pins it.
3. **Stop reading also cancels what the engine was asked to make** (agent): the session's usual rule (it emits `Synthesize` whenever what it wants changes) gives `End("stopped")` then `Synthesize(None, ())`, so the engine stops reading ahead at once. Finishing the last sentence wants nothing more either way, so it still gives `End("finished")` alone.
4. **A reading closes in the tick that ends it** (spec §4.1), so a timer in the app's loop does the closing. It waits for the sentence the engine is making (up to about half a second with Kokoro) before the tick returns. The alternative, letting the engine's worker finish on its own, would let two readings use Kokoro from two threads at once when Read front tab instead replaces a reading; a brief wait at a reading's end is the cheaper cost.
5. **An error while leaving the page is kept, not raised out of the tick** (agent). An exception out of a run-loop timer stops it for good, without a word (AGENTS.md's stack note), so `OpenReading.tick` never raises, like `Reader.tick`. `read` raises the kept error once everything is closed, as before; and as before, an error leaving the page wins over one the reading kept.
6. **`lector read` takes the lock for its whole run, before Safari is asked** (agent), so a second run leaves the page alone and says "Lector is already reading a page." with exit status 1. The app takes the same lock per reading in slice 3. The lock is `~/Library/Application Support/Lector/reading.lock` (spec §4.1), an `fcntl.flock` the system lets go of when the holder dies; tests point it at a temporary folder.
7. **`lector read` reports a stopped reading as "Stopped." with status 0** (agent), unlike Ctrl-C's 130: Stop reading is an ordinary way to end. Nothing in `lector read` sends it yet; the message is there because `Ended`'s reasons grow.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `5ce3962` (a `git worktree` in the scratch directory, with `data/`, `wheels/` and `node_modules/` linked in, and `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`), task by task, each task's tests run red before its code. Each **Expected:** line was observed in that copy. The copy lacks this plan file, which `ruff format --check` counts, so the real tree's "files already formatted" is the scratch figure plus one, as the Expected lines below already give it.

Specifically checked, rather than assumed:

- **The gates at `5ce3962`:** 627 passed and 16 expected failures (the verdict test's known list), ruff clean, 76 files formatted in the copy, basedpyright 0 errors, tsc clean, Biome 17 files.
- **Two mutations of `OpenReading.tick`**, each run against Task 3's tests with `PYTHONDONTWRITEBYTECODE=1 -p no:cacheprovider`: closing the audio output and engine before leaving the page fails six tests, the new ones and the existing `read` tests that check the close order; dropping the guard around leaving the page fails `test_a_page_that_cannot_be_left_is_kept_as_the_error_and_the_rest_still_closes`. **Under that second mutation the tests that go through `read` hang rather than fail:** the exception stops the run loop's timer, so the loop never stops and the watchdog's Ctrl-C reaches a reading nothing ticks. That is why the guard's test drives `OpenReading.tick` directly; a first version that went through `read` was replaced for it.
- **`flock` within one process:** a second `one_reading` on the same file, through a second `open`, is refused while the first is held (macOS locks per open file, not per process), so the in-process test means what it says.
- **A dead holder's lock is free:** a child process holding the lock was killed and the lock was taken at once (`test_a_lock_whose_holder_died_is_free`).
- **No test touches the real home folder:** after the whole suite, `~/Library/Application Support/Lector` did not exist.
- **The scripts outside the gates are unaffected:** `scripts/smoke_safari.py` calls `read(page, synth, sentences, settings)`, whose signature is unchanged, and `scripts/check_offline.py` goes through `cli.main`, which now takes the real lock, as a real reading should.

---

## Task 1: Stop reading and Pause in the session

The session gains the two commands the app will send: Stop reading ends the reading where it is, and Pause pauses a playing reading but, unlike the ⌥Space toggle, never resumes one (the reader gives it when the audio output changes, in slice 11). `End` gains its reason so the two ways a reading ends in the session can be told apart. Nothing sends either command yet.

- [x] **Step 1: Write the failing tests** in `tests/core/test_session.py`

```diff
diff --git a/tests/core/test_session.py b/tests/core/test_session.py
index 3bc64ee..38a4bb4 100644
--- a/tests/core/test_session.py
+++ b/tests/core/test_session.py
@@ -12,6 +12,7 @@ from lector.core.session import (
     NextParagraph,
     NextSentence,
     Pause,
+    PauseReading,
     Play,
     PreviousParagraph,
     PreviousSentence,
@@ -24,6 +25,7 @@ from lector.core.session import (
     SetSpeed,
     SetVoice,
     Stop,
+    StopReading,
     Synthesize,
     Toggle,
     start,
@@ -105,7 +107,31 @@ def test_the_next_sentence_is_asked_for_even_when_read_ahead_is_unchanged() -> N
 def test_finishing_the_last_sentence_ends_the_reading() -> None:
     reading, actions = step(playing_at(2, 0, 0, 0), SentenceFinished(rendition(2)))
     assert reading.status == "ended"
-    assert actions == (End(),)
+    assert actions == (End("finished"),)
+
+
+def test_stop_reading_ends_the_reading_and_cancels_what_was_asked_for() -> None:
+    reading, actions = step(playing_at(1, 0, 0, 0, 0), CommandGiven(StopReading()))
+    assert (reading.status, reading.loaded) == ("ended", None)
+    assert actions == (End("stopped"), Synthesize(None, ()))
+
+
+def test_stop_reading_ends_a_paused_reading() -> None:
+    paused = replace(playing_at(1, 0, 0, 0), status="paused")
+    reading, actions = step(paused, CommandGiven(StopReading()))
+    assert reading.status == "ended"
+    assert actions == (End("stopped"), Synthesize(None, ()))
+
+
+def test_pause_pauses_a_playing_reading() -> None:
+    reading, actions = step(playing_at(0, 0, 0), CommandGiven(PauseReading()))
+    assert reading.status == "paused"
+    assert actions == (Pause(),)
+
+
+def test_pause_leaves_a_paused_reading_as_it_is() -> None:
+    paused = replace(playing_at(0, 0, 0), status="paused")
+    assert step(paused, CommandGiven(PauseReading())) == (paused, ())
 
 
 def test_a_finish_for_audio_no_longer_loaded_is_ignored() -> None:
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/core/test_session.py -q`
Expected: collection error, `ImportError: cannot import name 'PauseReading' from 'lector.core.session'`.

- [x] **Step 3: Implement** in `src/lector/core/session.py`

```diff
diff --git a/src/lector/core/session.py b/src/lector/core/session.py
index 3a4c773..764ecd3 100644
--- a/src/lector/core/session.py
+++ b/src/lector/core/session.py
@@ -10,6 +10,8 @@ from typing import Literal
 
 type Changes = Literal["next", "now"]
 type Status = Literal["playing", "paused", "ended"]
+# Why a reading ended: it read its last sentence, or it was stopped where it was.
+type EndReason = Literal["finished", "stopped"]
 
 # How many sentences past the current one to have synthesized in advance.
 READ_AHEAD = 3
@@ -109,6 +111,16 @@ class SetVoice:
     voice: str
 
 
+@dataclass(frozen=True, slots=True)
+class StopReading:
+    """End the reading where it is."""
+
+
+@dataclass(frozen=True, slots=True)
+class PauseReading:
+    """Pause if playing. Unlike Toggle, a paused reading stays paused."""
+
+
 type Command = (
     Toggle
     | NextSentence
@@ -119,6 +131,8 @@ type Command = (
     | ChangeSpeed
     | SetSpeed
     | SetVoice
+    | StopReading
+    | PauseReading
 )
 
 
@@ -183,6 +197,8 @@ class Synthesize:
 class End:
     """The reading is over."""
 
+    reason: EndReason
+
 
 type Action = Play | Stop | Pause | Resume | Synthesize | End
 
@@ -257,6 +273,12 @@ def _command(
             return _change(reading, replace(reading.settings, speed=_snap_speed(value)))
         case SetVoice(voice):
             return _change(reading, replace(reading.settings, voice=voice))
+        case StopReading():
+            return replace(reading, status="ended", loaded=None), (End("stopped"),)
+        case PauseReading():
+            if reading.status == "playing":
+                return replace(reading, status="paused"), (Pause(),)
+            return reading, ()
 
 
 def _change(reading: Reading, settings: ReadingSettings) -> tuple[Reading, tuple[Action, ...]]:
@@ -308,7 +330,7 @@ def _sentence_finished(
     if rendition != reading.loaded:
         return reading, ()
     if reading.current == len(reading.sentences) - 1:
-        return replace(reading, status="ended", loaded=None), (End(),)
+        return replace(reading, status="ended", loaded=None), (End("finished"),)
     return replace(reading, current=reading.current + 1, loaded=None), ()
 
 
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 631 passed and 16 expected failures (3 warnings, torch's own); ruff clean; 77 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files, no fixes. The reader still reports any `End` as finished; Task 2 reads its reason, and nothing sends Stop reading before then.

- [x] **Step 5: Commit (owner)** — `Add Stop reading and a Pause that never resumes to the session, and say why a reading ended`

## Task 2: The reader takes the app's commands and reports a stopped reading

The app's menu and shortcuts need to reach a reading the way the page's keys do, in the tick's command step (spec §4.2, invariant 2). The reader gains `give`, which queues a command for the next tick after the page's own, and reports a reading the session stopped as `Ended("stopped")`.

- [x] **Step 1: Write the failing tests** in `tests/app/test_reader.py`

```diff
diff --git a/tests/app/test_reader.py b/tests/app/test_reader.py
index 1456eac..2588030 100644
--- a/tests/app/test_reader.py
+++ b/tests/app/test_reader.py
@@ -9,7 +9,14 @@ from fakes import FakePage
 from lector.app.reader import Ended, Reader
 from lector.core.engine import Engine, FakeSynth, Speech, Synth
 from lector.core.player import BLOCK_FRAMES, Player
-from lector.core.session import Reading, ReadingSettings, Rendition, Sentence
+from lector.core.session import (
+    PauseReading,
+    Reading,
+    ReadingSettings,
+    Rendition,
+    Sentence,
+    StopReading,
+)
 
 # 21 words each, so 2.1 s of fake speech: past the 1.5 s after which going back restarts.
 SENTENCES = tuple(Sentence(f"Sentence {i} {'word ' * 19}end.", i // 2) for i in range(6))
@@ -98,6 +105,36 @@ def test_a_key_reaches_the_session_and_the_player() -> None:
         assert player.position_s == 0.0
 
 
+def test_a_command_the_app_gives_is_taken_at_the_next_tick() -> None:
+    with reading(FakePage()) as (reader, _, _):
+        tick_until(reader, lambda: reader.reading.loaded is not None)
+        reader.give(PauseReading())
+        assert reader.reading.status == "playing"
+        reader.tick()
+        assert reader.reading.status == "paused"
+
+
+def test_the_page_s_commands_are_taken_before_the_app_s() -> None:
+    page = FakePage()
+    with reading(page) as (reader, _, _):
+        tick_until(reader, lambda: reader.reading.loaded is not None)
+        page.press({"cmd": "toggle"})
+        reader.give(PauseReading())
+        reader.tick()
+        # Toggle then pause leaves it paused; pause then toggle would have it playing.
+        assert reader.reading.status == "paused"
+
+
+def test_stop_reading_ends_the_reading_as_stopped_and_silences_it() -> None:
+    with reading(FakePage()) as (reader, player, _):
+        tick_until(reader, lambda: reader.reading.loaded is not None)
+        block(player)
+        reader.give(StopReading())
+        reader.tick()
+        assert reader.ended == Ended("stopped")
+        assert player.position_s == 0.0
+
+
 def test_the_next_sentence_starts_in_the_tick_the_last_one_finishes() -> None:
     with reading(FakePage()) as (reader, player, engine):
         tick_until(reader, lambda: reader.reading.loaded == rendition(0))
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_reader.py -q`
Expected: 3 failed, 14 passed, each `AttributeError: 'Reader' object has no attribute 'give'`.

- [x] **Step 3: Implement** in `src/lector/app/reader.py`

```diff
diff --git a/src/lector/app/reader.py b/src/lector/app/reader.py
index 27f38de..7ae92a6 100644
--- a/src/lector/app/reader.py
+++ b/src/lector/app/reader.py
@@ -1,11 +1,12 @@
 """One reading, moved on a tick at a time from the app's main thread.
 
 Each tick gives the page the sentence to highlight and takes the commands pressed since
-the last tick, then tells the session what the player and the engine report, in that
-order: commands, then a finished sentence, then audio that has arrived. Commands go first
-because the player finishes a sentence as its last audio reaches the device, while it can
-still be heard, so a key pressed then means what the listener hears. Audio goes last, so
-the next sentence starts in the tick the last one finishes.
+the last tick, then those the app gave, then tells the session what the player and the
+engine report, in that order: commands, then a finished sentence, then audio that has
+arrived. Commands go first because the player finishes a sentence as its last audio
+reaches the device, while it can still be heard, so a key pressed then means what the
+listener hears. Audio goes last, so the next sentence starts in the tick the last one
+finishes.
 """
 
 from collections.abc import Callable
@@ -17,6 +18,7 @@ from lector.core.player import Player, PlayerError
 from lector.core.session import (
     Action,
     AudioReady,
+    Command,
     CommandGiven,
     End,
     Event,
@@ -35,7 +37,7 @@ from lector.core.session import (
 )
 from lector.safari.contract import GONE, ContractError, TickState, parse_commands
 
-type Reason = Literal["finished", "gone", "interrupted", "failed"]
+type Reason = Literal["finished", "stopped", "gone", "interrupted", "failed"]
 
 
 @dataclass(frozen=True, slots=True)
@@ -77,11 +79,17 @@ class Reader:
         self._after_tick = after_tick
         self._due: Rendition | None = None
         self._interrupted = False
+        self._given: list[Command] = []
         self.ended: Ended | None = None
         self.error: Exception | None = None
         self.reading, actions = start(sentences, settings)
         self._carry_out(actions)
 
+    def give(self, command: Command) -> None:
+        """Take a command from the app, such as its menu's or a shortcut's, at the next
+        tick, after the page's own."""
+        self._given.append(command)
+
     def interrupt(self) -> None:
         """End the reading at the next tick. Safe to call from a signal handler, which can
         run in the middle of a tick."""
@@ -108,7 +116,8 @@ class Reader:
         if answer == GONE:
             self._end(Ended("gone"))
             return
-        for command in parse_commands(answer):
+        given, self._given = self._given, []
+        for command in (*parse_commands(answer), *given):
             # Until the current sentence's audio is loaded, the player still holds the
             # sentence before it, so its position says nothing about this one.
             position_s = self._player.position_s if self.reading.loaded is not None else 0.0
@@ -139,8 +148,8 @@ class Reader:
                 case Synthesize(due):
                     self._due = due
                     self._engine.request(action)
-                case End():
-                    self._end(Ended("finished"))
+                case End(reason):
+                    self._end(Ended(reason))
 
     def _end(self, ended: Ended) -> None:
         if self.ended is None:
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 634 passed and 16 expected failures (3 warnings, torch's own); ruff clean; 77 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files, no fixes.

- [x] **Step 5: Commit (owner)** — `Let the app give the reader commands, taken after the page's, and report a stopped reading`

## Task 3: A reading that closes itself in the tick it ends

`OpenReading` holds what one reading opens (the engine, the audio output, the reader) and, in the tick that ends it, closes them in the first phase's order: the page, then the output, then the engine. Kokoro's synth is passed in and outlives it, which is what lets the app keep Kokoro loaded across readings. `read` becomes a run of the loop around one `OpenReading`, so `lector read` behaves as before.

- [x] **Step 1: Write the failing tests** in `tests/app/fakes.py`, then `tests/app/test_host.py`

```diff
diff --git a/tests/app/fakes.py b/tests/app/fakes.py
index 9ef258e..9d731c5 100644
--- a/tests/app/fakes.py
+++ b/tests/app/fakes.py
@@ -11,6 +11,7 @@ class FakePage:
         self.highlighted: list[int] = []
         self.gone = False
         self.failure: Exception | None = None
+        self.destroy_failure: Exception | None = None
         self._pressed: list[dict[str, object]] = []
         self._log = log if log is not None else []
 
@@ -28,3 +29,5 @@ class FakePage:
 
     def destroy(self) -> None:
         self._log.append("destroy")
+        if self.destroy_failure is not None:
+            raise self.destroy_failure
diff --git a/tests/app/test_host.py b/tests/app/test_host.py
index 4bddbab..f7b5d54 100644
--- a/tests/app/test_host.py
+++ b/tests/app/test_host.py
@@ -14,11 +14,11 @@ from AppKit import NSEventTrackingRunLoopMode
 from fakes import FakePage
 from Foundation import NSDate, NSRunLoop
 
-from lector.app.host import read, repeat
+from lector.app.host import OpenReading, read, repeat
 from lector.app.reader import Ended
 from lector.core.engine import FakeSynth
 from lector.core.player import BLOCK_FRAMES, Player
-from lector.core.session import ReadingSettings
+from lector.core.session import ReadingSettings, StopReading
 from lector.safari.contract import parse_init
 
 INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
@@ -61,6 +61,50 @@ def fake_output(log: list[str]) -> Callable[[Player], AbstractContextManager[Non
     return open_output
 
 
+def tick_to_its_end(reading: OpenReading) -> Ended:
+    deadline = time.monotonic() + 5
+    while reading.ended is None:
+        assert time.monotonic() < deadline, "the reading never ended"
+        reading.tick()
+        time.sleep(0.002)
+    return reading.ended
+
+
+def test_a_reading_closes_what_it_opened_in_the_tick_it_ends() -> None:
+    log: list[str] = []
+    reading = OpenReading(
+        FakePage(log), FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log)
+    )
+    reading.give(StopReading())
+    assert log == []
+    reading.tick()
+    assert reading.ended == Ended("stopped")
+    assert log == ["destroy", "output closed"]
+
+
+def test_one_synth_reads_one_reading_after_another() -> None:
+    log: list[str] = []
+    synth = FakeSynth()
+    for _ in range(2):
+        reading = OpenReading(FakePage(log), synth, ARTICLE, SETTINGS, open_output=fake_output(log))
+        assert tick_to_its_end(reading) == Ended("finished")
+    assert log == ["destroy", "output closed"] * 2
+    assert len(synth.calls) == 2 * len(ARTICLE)
+
+
+def test_a_page_that_cannot_be_left_is_kept_as_the_error_and_the_rest_still_closes() -> None:
+    log: list[str] = []
+    page = FakePage(log)
+    page.destroy_failure = RuntimeError("Safari stopped answering")
+    reading = OpenReading(page, FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log))
+    reading.give(StopReading())
+    # An exception out of a tick would stop the run loop's timer for good, without a word.
+    reading.tick()
+    assert reading.ended == Ended("stopped")
+    assert str(reading.error) == "Safari stopped answering"
+    assert log == ["destroy", "output closed"]
+
+
 def test_a_reading_runs_on_the_run_loop_to_its_end_and_leaves_the_page() -> None:
     log: list[str] = []
     page = FakePage(log)
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_host.py -q`
Expected: collection error, `ImportError: cannot import name 'OpenReading' from 'lector.app.host'`.

- [x] **Step 3: Implement** in `src/lector/app/host.py`

```diff
diff --git a/src/lector/app/host.py b/src/lector/app/host.py
index f109346..16bfd40 100644
--- a/src/lector/app/host.py
+++ b/src/lector/app/host.py
@@ -1,6 +1,9 @@
 # PyObjC makes its names at run time, so the type checker can't see them.
 # pyright: reportAttributeAccessIssue=false
-"""Runs a reading on AppKit's main run loop, a tick every 40 ms.
+"""Runs readings on AppKit's main run loop, a tick every 40 ms.
+
+A reading closes what it opened in the tick it ends, so the loop can go on running for
+the next one; `read` stops the loop after its one reading.
 
 AppKit's usual way out, `terminate:`, ends the process with C `exit()`, which skips every
 Python `finally` block, so the loop is stopped with `stop:` instead and `run` returns.
@@ -10,7 +13,7 @@ tick.
 
 import signal
 from collections.abc import Callable, Sequence
-from contextlib import AbstractContextManager
+from contextlib import AbstractContextManager, ExitStack
 from typing import Any
 
 from AppKit import (
@@ -24,7 +27,7 @@ from Foundation import NSPoint, NSRunLoop, NSRunLoopCommonModes, NSTimer
 from lector.app.reader import Ended, Page, Reader
 from lector.core.engine import Engine, Synth
 from lector.core.player import Player, output
-from lector.core.session import Reading, ReadingSettings, Sentence
+from lector.core.session import Command, Reading, ReadingSettings, Sentence
 from lector.core.spoken import spoken
 
 TICK_S = 0.040
@@ -42,39 +45,94 @@ def read(
     """Read the sentences aloud until the reading ends, then leave the page as it was. An
     error the reading didn't expect is raised once the page, the audio output and the
     engine are closed. `after_tick` is given the reading after every tick."""
-    player = Player()
-    # Kokoro is given each sentence as it is spoken; the page keeps highlighting its own text.
-    with Engine(synth, [spoken(s).text for s in sentences]) as engine, open_output(player):
-        reader = Reader(page, engine, player, tuple(sentences), settings, after_tick)
-        ended = run(reader)
-        if ended.reason != "gone":
-            page.destroy()
-    if reader.error is not None:
-        raise reader.error
+    reading = OpenReading(
+        page, synth, sentences, settings, open_output=open_output, after_tick=after_tick
+    )
+    ended = run(reading)
+    if reading.error is not None:
+        raise reading.error
     return ended
 
 
-def run(reader: Reader) -> Ended:
-    """Tick the reader on the main run loop until its reading ends. Ctrl-C ends it."""
+class OpenReading:
+    """One reading with its engine and audio output open, moved on by `tick` on the main
+    run loop. In the tick that ends it, it closes what it opened: the page (unless it has
+    gone), then the audio output, which drains, then the engine, which waits for the
+    sentence it is making. The synth isn't the reading's: it outlives the reading, so the
+    next one starts without loading Kokoro again."""
+
+    def __init__(
+        self,
+        page: Page,
+        synth: Synth,
+        sentences: Sequence[Sentence],
+        settings: ReadingSettings,
+        *,
+        open_output: Callable[[Player], AbstractContextManager[None]] = output,
+        after_tick: Callable[[Reading], None] | None = None,
+    ) -> None:
+        self._page = page
+        self.ended: Ended | None = None
+        self.error: Exception | None = None
+        player = Player()
+        # What opens is closed again if anything after it fails.
+        with ExitStack() as opened:
+            # Kokoro is given each sentence as it is spoken; the page highlights its own text.
+            texts = [spoken(s).text for s in sentences]
+            engine = opened.enter_context(Engine(synth, texts))
+            opened.enter_context(open_output(player))
+            self._reader = Reader(page, engine, player, tuple(sentences), settings, after_tick)
+            self._opened = opened.pop_all()
+
+    def give(self, command: Command) -> None:
+        """Take a command from the app at the next tick."""
+        self._reader.give(command)
+
+    def interrupt(self) -> None:
+        """End the reading at the next tick. Safe to call from a signal handler."""
+        self._reader.interrupt()
+
+    def tick(self) -> None:
+        """Move the reading on, and close it in the tick it ends. This never raises, as a
+        run-loop timer mustn't: an error from the reading, or from leaving the page, is kept
+        as `error` for the caller."""
+        if self.ended is not None:
+            return
+        self._reader.tick()
+        ended = self._reader.ended
+        if ended is None:
+            return
+        self.error = self._reader.error
+        try:
+            with self._opened:
+                if ended.reason != "gone":
+                    self._page.destroy()
+        except Exception as error:
+            self.error = error
+        self.ended = ended
+
+
+def run(reading: OpenReading) -> Ended:
+    """Tick the reading on the main run loop until it ends and has closed. Ctrl-C ends it."""
     app = NSApplication.sharedApplication()
     # No Dock icon and no menu bar of its own.
     app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
 
     def tick() -> None:
-        reader.tick()
-        if reader.ended is not None:
+        reading.tick()
+        if reading.ended is not None:
             timer.invalidate()
             _stop(app)
 
     timer = repeat(tick, TICK_S)
-    interrupt = signal.signal(signal.SIGINT, lambda *_: reader.interrupt())
+    interrupt = signal.signal(signal.SIGINT, lambda *_: reading.interrupt())
     try:
         app.run()
     finally:
         timer.invalidate()
         signal.signal(signal.SIGINT, interrupt)
-    assert reader.ended is not None
-    return reader.ended
+    assert reading.ended is not None
+    return reading.ended
 
 
 def repeat(call: Callable[[], None], interval_s: float) -> Any:
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 637 passed and 16 expected failures (3 warnings, torch's own); ruff clean; 77 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files, no fixes.

- [x] **Step 5: Commit (owner)** — `Make a reading close what it opened in the tick it ends, with the synth kept for the next`

## Task 4: One reading at a time

A reading holds an advisory lock on `~/Library/Application Support/Lector/reading.lock`, which the system lets go of when its holder ends, however it ends. `lector read` holds it for its whole run and refuses to start while another reading holds it, before Safari is asked. It also reports a stopped reading, now that `Ended` can say so.

- [x] **Step 1: Write the failing tests** in `tests/app/test_lock.py` (new), then `tests/test_cli.py`

```diff
diff --git a/tests/app/test_lock.py b/tests/app/test_lock.py
new file mode 100644
index 0000000..a471f32
--- /dev/null
+++ b/tests/app/test_lock.py
@@ -0,0 +1,58 @@
+import subprocess
+import sys
+from pathlib import Path
+
+import pytest
+
+from lector.app.lock import AlreadyReading, one_reading
+
+# Holds the lock at the path given until it is killed.
+HOLDER = (
+    "import sys, time\n"
+    "from pathlib import Path\n"
+    "from lector.app.lock import one_reading\n"
+    "with one_reading(Path(sys.argv[1])):\n"
+    "    print('held', flush=True)\n"
+    "    time.sleep(60)\n"
+)
+
+
+def test_a_second_reading_is_refused_while_the_first_holds_the_lock(tmp_path: Path) -> None:
+    lock = tmp_path / "reading.lock"
+    with (
+        one_reading(lock),
+        pytest.raises(AlreadyReading, match="already reading"),
+        one_reading(lock),
+    ):
+        pass
+
+
+def test_the_lock_is_free_once_its_reading_is_over(tmp_path: Path) -> None:
+    lock = tmp_path / "reading.lock"
+    with one_reading(lock):
+        pass
+    with one_reading(lock):
+        pass
+
+
+def test_the_lock_s_folder_is_made_when_it_is_missing(tmp_path: Path) -> None:
+    lock = tmp_path / "Lector" / "reading.lock"
+    with one_reading(lock):
+        assert lock.exists()
+
+
+def test_a_lock_whose_holder_died_is_free(tmp_path: Path) -> None:
+    lock = tmp_path / "reading.lock"
+    holder = subprocess.Popen(
+        [sys.executable, "-c", HOLDER, str(lock)], stdout=subprocess.PIPE, text=True
+    )
+    try:
+        assert holder.stdout is not None
+        assert holder.stdout.readline() == "held\n"
+        with pytest.raises(AlreadyReading), one_reading(lock):
+            pass
+    finally:
+        holder.kill()
+        holder.wait()
+    with one_reading(lock):
+        pass
diff --git a/tests/test_cli.py b/tests/test_cli.py
index d08a690..aee8c04 100644
--- a/tests/test_cli.py
+++ b/tests/test_cli.py
@@ -9,6 +9,7 @@ import pytest
 from sounddevice import PortAudioError
 
 from lector import cli
+from lector.app.lock import one_reading
 from lector.app.reader import Ended, Reason
 from lector.cli import StatusLine, main, parse_args, status_line
 from lector.core.engine import FakeSynth, KokoroNotDownloaded, Synth
@@ -159,8 +160,9 @@ class Lector:
 
 
 @pytest.fixture
-def lector(monkeypatch: pytest.MonkeyPatch) -> Lector:
+def lector(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Lector:
     stand_in = Lector()
+    monkeypatch.setattr(cli, "READING_LOCK", tmp_path / "reading.lock")
     monkeypatch.setattr(cli.SafariTab, "front", lambda: stand_in.front())
     monkeypatch.setattr(cli, "load_voice", stand_in.load_voice)
     monkeypatch.setattr(cli, "read", stand_in.read)
@@ -180,6 +182,7 @@ def test_read_reads_the_front_tab_with_the_settings_given(lector: Lector) -> Non
     ("reason", "status", "said"),
     [
         ("finished", 0, "Finished."),
+        ("stopped", 0, "Stopped."),
         ("gone", 0, "The page went away."),
         ("interrupted", 130, "Stopped."),
     ],
@@ -193,6 +196,15 @@ def test_each_ending_is_reported(
     assert out == f"Found {len(ARTICLE)} sentences. Loading the voice…\n{said}\n"
 
 
+def test_a_reading_while_another_holds_the_lock_is_refused_before_safari_is_asked(
+    lector: Lector, capsys: pytest.CaptureFixture[str]
+) -> None:
+    with one_reading(cli.READING_LOCK):
+        assert main(["read"]) == 1
+    assert capsys.readouterr().err == "Lector is already reading a page.\n"
+    assert lector.tab.log == []
+
+
 def test_a_failed_reading_says_why(lector: Lector, capsys: pytest.CaptureFixture[str]) -> None:
     lector.ended = Ended("failed", "the audio callback failed: no device")
     assert main(["read"]) == 1
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_lock.py tests/test_cli.py -q`
Expected: 2 errors during collection, each `ModuleNotFoundError: No module named 'lector.app.lock'`.

- [x] **Step 3: Implement** in `src/lector/app/lock.py` (new), then `src/lector/cli.py`

```diff
diff --git a/src/lector/app/lock.py b/src/lector/app/lock.py
new file mode 100644
index 0000000..09e7dee
--- /dev/null
+++ b/src/lector/app/lock.py
@@ -0,0 +1,29 @@
+"""One reading at a time, across Lector's app and `lector read`.
+
+A reading holds an advisory lock on a file. The system lets go of it when the process
+ends, however it ends, so a crash never leaves it held.
+"""
+
+import fcntl
+from collections.abc import Iterator
+from contextlib import contextmanager
+from pathlib import Path
+
+READING_LOCK = Path.home() / "Library" / "Application Support" / "Lector" / "reading.lock"
+
+
+class AlreadyReading(Exception):
+    """Another reading holds the lock."""
+
+
+@contextmanager
+def one_reading(path: Path) -> Iterator[None]:
+    """Hold the reading lock at `path` for the block, or raise `AlreadyReading` at once."""
+    path.parent.mkdir(parents=True, exist_ok=True)
+    with path.open("a") as file:
+        try:
+            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
+        except BlockingIOError:
+            raise AlreadyReading("Lector is already reading a page.") from None
+        # Closing the file lets go of the lock.
+        yield
diff --git a/src/lector/cli.py b/src/lector/cli.py
index 1bce3bc..a660183 100644
--- a/src/lector/cli.py
+++ b/src/lector/cli.py
@@ -11,6 +11,7 @@ from typing import TextIO
 from sounddevice import PortAudioError
 
 from lector.app.host import read
+from lector.app.lock import READING_LOCK, AlreadyReading, one_reading
 from lector.core.engine import KokoroNotDownloaded, KokoroSynth
 from lector.core.session import MAX_SPEED, MIN_SPEED, Reading, ReadingSettings
 from lector.safari.bridge import SafariError, SafariTab
@@ -27,7 +28,12 @@ _LOAD_WARNINGS = (
     "`torch.jit.script` is not supported in Python 3.14+",
 )
 _LOAD_LOGGER = "torch.distributed.elastic.multiprocessing.redirects"
-_ENDINGS = {"finished": "Finished.", "gone": "The page went away.", "interrupted": "Stopped."}
+_ENDINGS = {
+    "finished": "Finished.",
+    "stopped": "Stopped.",
+    "gone": "The page went away.",
+    "interrupted": "Stopped.",
+}
 # The exit status for Ctrl-C, by the shell's convention: 128 plus SIGINT's number.
 _INTERRUPTED = 130
 
@@ -35,6 +41,16 @@ _INTERRUPTED = 130
 def main(argv: Sequence[str] | None = None) -> int:
     """`lector read`: read the front Safari tab aloud. Answers the exit status."""
     settings = parse_args(argv)
+    try:
+        # One page is read at a time, by the app or here.
+        with one_reading(READING_LOCK):
+            return _read(settings)
+    except AlreadyReading as error:
+        return _failed(str(error))
+
+
+def _read(settings: ReadingSettings) -> int:
+    """Read the front Safari tab with these settings. Answers the exit status."""
     status = StatusLine(sys.stdout)
     tab: SafariTab | None = None
     try:
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 643 passed and 16 expected failures (3 warnings, torch's own); ruff clean; 79 files already formatted; basedpyright 0 errors; tsc clean; Biome 17 files, no fixes. After the run, `~/Library/Application Support/Lector` doesn't exist: every test points the lock at a temporary folder.

- [x] **Step 5: Commit (owner)** — `Keep to one reading at a time with a lock the system frees when its holder ends`

## Task 5: Close out the slice

- [x] Review the slice's diffs end to end (agent)
- [x] The owner's check in their Safari: the smoke script (`uv run scripts/smoke_safari.py`, which opens a window of its own and closes it at the end), then `uv run lector read` on an article read to its end and another stopped with Ctrl-C; and, with one `lector read` running, a second in another terminal refused with "Lector is already reading a page." (owner)
- [x] Amend the spec: the names of decision 1 in §4.1 (agent)
- [x] Write the slice index's Result note and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase3-slice1-reading-lifetime`

## Done when

`lector read` reads in the owner's Safari as before and the smoke script passes; a second `lector read` is refused while one runs; all gates green, at 643 passed and 16 expected failures, 79 files formatted.

## Self-review

- **Spec coverage:** §4.1's reading lifetime (Task 3), the session's two commands and `End`'s reason (Tasks 1 and 2), `"stopped"` and `lector read`'s "Stopped." (Tasks 2 and 4), the one-reading lock (Task 4); §4.2's invariants 1 (the session commands are plain, `lector.core` untouched otherwise), 2 (`give` takes the command step), 5 (⌃⌥L has no path to End yet) and 6 (the close order, Task 3's tests). The app's own lock (one copy) is slice 3's.
- **Placeholders:** none; every Expected line was observed.
- **Names across tasks:** `StopReading`, `PauseReading`, `End.reason`, `EndReason`, `Reader.give`, `OpenReading.give`/`interrupt`/`tick`/`ended`/`error`, `one_reading`, `AlreadyReading`, `READING_LOCK` are used the same way in every task.
- **Deferred:** who sends Stop reading and Pause (the menu in slice 3, the audio output change in slice 11); the app's lock against a second copy (slice 3); a Quit that closes a reading mid-way (slice 3 gives `StopReading` and ticks).
