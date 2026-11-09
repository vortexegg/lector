# Lector Phase 1 · Slice 2 — Session: Implementation Plan

This slice builds `lector.core.session`, the reading state machine. It is a pure function from where a reading stands plus one event, to where it stands now plus the actions the caller must carry out. It implements every rule of design §5.3–5.4: play and pause, sentence and paragraph skips at both ends, the 1.5 s rule going back, jump, and speed and voice changes in `"next"` and `"now"` mode. It also asks for synthesis, the current sentence first and then read-ahead. Nothing here runs it: the engine, player and tick that act on its actions are the engine, player and tick-shell slices.

Source of truth for the design is [the spec](../specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md) §4.1–4.2; the slice's scope is the Slice 2 entry in [the index](2026-11-07-lector-phase1-slices.md).

Branch: `phase1-slice2-session`, off `main` at `880b11f`.

## Global constraints

- **Files touched, and only these:** `tests/test_import_boundary.py`, `src/lector/core/session.py` (new), `tests/core/test_session.py` (new). The agent edits the docs: this plan, the slice index, the spec.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`). Each task is its own commit, and the commit is the owner's.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in plan order. Where a task changes several separate regions of a file, the agent applies them as one write of the whole file. The plan shows the hunks so they can be reviewed.
- **No dependencies are added.** The session is standard library only.

## Decisions made before planning

All agreed with the owner on 2026-11-08, on the agent's recommendations. M is mechanism, B is behaviour.

1. **M1. One action asks for synthesis: `Synthesize(due, ahead)`.** It replaces the spec's `Request` plus `Cancel`, so the session doesn't track what it has asked for. Each `Synthesize` replaces everything asked for before. `due` is the current sentence's audio, needed at once (`None` once it's loaded). `ahead` is up to `READ_AHEAD = 3` sentences after it, in the latest settings. The session sends it only when it changes. **Refined in scratch, after the owner agreed to a single ordered list:** with one list, a sentence boundary on a short document leaves the list unchanged (sentence 0 finishing in a three-sentence reading wants (1, 2) both before and after), so nothing told the shell that sentence 1 was now needed at once. Splitting out `due` makes every boundary a change. `test_the_next_sentence_is_asked_for_even_when_read_ahead_is_unchanged` pins it.
2. **M2. The player's position travels with each command:** `CommandGiven(command, position_s)`. The spec's separate `Position` event is dropped.
3. **M3. The engine owns the cache; the session doesn't mirror it.** The session waits for `AudioReady` for the due rendition before it sends `Play`. On a cache hit, the tick shell answers `AudioReady` in the same tick, so sentence boundaries gain no gap.
4. **M4. A `Stop` action** silences the old audio at once on a skip or a restart.
5. **M5. The session ends only by finishing the last sentence.** Ctrl-C and a `"gone"` page are the shell's to handle. `End` carries no reason until Stop reading arrives in the any-article phase.
6. **M6. A pending change is computed, not stored.** `Reading.settings` holds the latest voice and speed; `Reading.loaded` is the rendition actually in the player. A change is pending while the two differ.
7. **B1.** ⌥→ on the last sentence and ⌥↓ in the last paragraph do nothing.
8. **B2.** ⌥↑ on a paragraph's first sentence follows ⌥←'s 1.5 s rule: more than 1.5 s in restarts the paragraph, otherwise it goes to the previous one. Mid-paragraph it goes to the paragraph's start.
9. **B3.** Skips while paused stay paused; `Jump` resumes.
10. **The import-boundary test walks every module under `lector.core`** (agent finding, owner agreed). Today it imports only the package, and the package imports none of its submodules, so it would pass with `session.py` importing AppKit.

Names introduced here that the spec doesn't use: `Rendition` (one sentence in one voice at one speed, the unit of synthesized audio and the cache's key), `Reading` (the state; design §5.1 calls one page being read "a reading"), `CommandGiven`, `loaded`, `due` and `ahead`. The commands get Python names (`NextSentence` for the contract's `next`, `ChangeSpeed` for `speed{delta}`, `SetVoice` for `voice{voice}`); the page-script slice maps the contract's strings onto them.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `880b11f` (an archive of `HEAD`, `npm ci`, then `uv sync` with `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`) and run there, one commit per task. Each task's **Expected:** line was observed in that copy. **One translation:** `ruff format --check` counts Markdown files, and this plan file post-dates the scratch base, so the real tree reads one higher than scratch (scratch 23 → real 24 for Task 1; scratch 25 → real 26 from Task 2 on). Adding a Markdown file to scratch confirmed it.

Specifically checked, rather than assumed:

- **The strengthened boundary test catches a leak the old one misses:** with a planted `src/lector/core/_leak.py` containing `import lector.app`, the old test passed (`1 passed`) and the new one failed (`AssertionError: assert 'lector.app' == ''`). The leak was planted in scratch only. Planting it in the real tree through the shell would be an ungated write to `src/`, so Task 1 has no real-tree red step.
- **Each task's red is the import of a name it introduces**, observed by running its tests against the previous task's `session.py`: `ModuleNotFoundError: No module named 'lector.core.session'` (Task 2), `cannot import name 'CommandGiven'` (Task 3), `cannot import name 'ChangeSpeed'` (Task 4).
- **Speed steps stay exact floats:** ten `ChangeSpeed(0.05)` from 1.0 give exactly `1.5`, because `_snap_speed` rounds with `round(speed * 20) / 20`. Multiplying by 0.05 instead is inexact at twelve of the 31 steps, for example `23 * 0.05 == 1.1500000000000001`.
- **The `due`/`ahead` split** (decision 1): the first draft emitted a single list and `test_a_reading_plays_front_to_back` stalled (`StopIteration`: no `Synthesize` after sentence 0 finished). It passes with the split.
- **`match` over the `Event` and `Command` unions type-checks** under basedpyright's standard mode with no fall-through case: 0 errors, 0 warnings, 0 notes.
- **Test file placement:** `tests/core/test_session.py` with no `__init__.py`, like `tests/page/`; its basename is unique, so pytest's default import mode collects it.

## Review focus

Inputs the session's tests don't exercise, and where each is handled:

- **A finish from the old play of a sentence just restarted.** If ⌥← restarts sentence *i* past 1.5 s, and the player reports the earlier play of *i* finished in the same tick, `SentenceFinished(rendition i)` matches the newly loaded rendition and skips it (reproduced against the session at close-out: restart sentence 1, `AudioReady`, then the old finish lands on sentence 2). The tick-shell slice orders each tick: the player's finished flag first, then the page's commands, then cache answers, and tests it.
- **A `SetSpeed` value that isn't a number** (`NaN` from a malformed message) raises in `round`. The page-script slice's Python contract types validate values before they become commands.
- **Paragraph indexes that aren't contiguous** (0, 1, 0). The session assumes each paragraph's sentences are adjacent, which the page script's extraction guarantees. The page-script slice's fixtures pin that.

---

## Task 1: Make the import-boundary test see every core module

The boundary test (spec §4.2 invariant 1) imports only `lector.core`, which imports none of its submodules, so `session.py` could import AppKit unnoticed. This task makes the test import every module under `lector.core` first, before the session exists.

- [x] **Step 1: Strengthen the test** in `tests/test_import_boundary.py` (whole file):

```python
import subprocess
import sys

FORBIDDEN = ("AppKit", "Foundation", "objc", "PyObjCTools", "lector.safari", "lector.app")


def test_core_imports_no_safari_or_appkit_code() -> None:
    # A fresh interpreter, so modules other tests imported can't hide a leak. Every
    # module under lector.core is imported, since the package itself imports none of them.
    probe = (
        "import importlib, pkgutil, sys, lector.core\n"
        "for m in pkgutil.walk_packages(lector.core.__path__, 'lector.core.'):\n"
        "    importlib.import_module(m.name)\n"
        f"forbidden = {FORBIDDEN!r}\n"
        "print('\\n'.join(sorted(m for m in sys.modules"
        " if any(m == f or m.startswith(f + '.') for f in forbidden))))"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == ""
```

- [x] **Step 2: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `2 passed`; `All checks passed!`; `24 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 5 files`. (There is no real-tree red: see *What was verified*.)

- [x] **Step 3: Commit (owner)** — `Make the import-boundary test import every module under lector.core`

## Task 2: Start a reading and play it to the end

The types, `start`, and the playback loop: ask for the first sentence and read ahead, play audio when it arrives for the current sentence, move on when it finishes, and end after the last. Stale audio and finishes are ignored. Commands arrive in Task 3, so nothing can pause or skip yet.

- [x] **Step 1: Write the failing tests** in `tests/core/test_session.py` (new file):

```python
from dataclasses import replace

import pytest

from lector.core.session import (
    Action,
    AudioReady,
    End,
    Play,
    Reading,
    ReadingSettings,
    Rendition,
    Sentence,
    SentenceFinished,
    Synthesize,
    start,
    step,
)

SETTINGS = ReadingSettings(voice="af_heart", speed=1.0)


def sentences(*paragraphs: int) -> tuple[Sentence, ...]:
    """One sentence per argument, in the paragraph given."""
    return tuple(Sentence(f"Sentence {i}.", p) for i, p in enumerate(paragraphs))


def rendition(index: int, speed: float = 1.0, voice: str = "af_heart") -> Rendition:
    return Rendition(index, voice, speed)


def renditions(first: int, last: int, speed: float = 1.0) -> tuple[Rendition, ...]:
    return tuple(rendition(i, speed) for i in range(first, last + 1))


def playing_at(index: int, *paragraphs: int) -> Reading:
    """A reading of one sentence per paragraph index given, playing sentence `index`."""
    return Reading(sentences(*paragraphs), SETTINGS, current=index, loaded=rendition(index))


def test_start_asks_for_the_first_sentence_then_reads_ahead() -> None:
    reading, actions = start(sentences(0, 0, 1, 1, 2), SETTINGS)
    assert (reading.current, reading.status, reading.loaded) == (0, "playing", None)
    assert actions == (Synthesize(rendition(0), renditions(1, 3)),)


def test_start_refuses_an_empty_document() -> None:
    with pytest.raises(ValueError):
        start((), SETTINGS)


def test_read_ahead_stops_at_the_last_sentence() -> None:
    _, actions = start(sentences(0, 0), SETTINGS)
    assert actions == (Synthesize(rendition(0), (rendition(1),)),)


def test_audio_for_the_current_sentence_plays_it() -> None:
    reading, _ = start(sentences(0, 0, 0, 0, 0), SETTINGS)
    reading, actions = step(reading, AudioReady(rendition(0)))
    assert reading.loaded == rendition(0)
    assert actions == (Play(rendition(0)), Synthesize(None, renditions(1, 3)))


def test_audio_for_another_sentence_is_ignored() -> None:
    reading, _ = start(sentences(0, 0, 0), SETTINGS)
    assert step(reading, AudioReady(rendition(1))) == (reading, ())


def test_audio_in_outdated_settings_is_ignored() -> None:
    reading, _ = start(sentences(0, 0, 0), SETTINGS)
    assert step(reading, AudioReady(rendition(0, speed=1.5))) == (reading, ())


def test_audio_arriving_twice_plays_once() -> None:
    reading = playing_at(0, 0, 0, 0)
    assert step(reading, AudioReady(rendition(0))) == (reading, ())


def test_a_finished_sentence_moves_on_and_asks_for_the_next() -> None:
    reading, actions = step(playing_at(1, 0, 0, 0, 0, 0, 0), SentenceFinished(rendition(1)))
    assert (reading.current, reading.loaded) == (2, None)
    assert actions == (Synthesize(rendition(2), renditions(3, 5)),)


def test_the_next_sentence_is_asked_for_even_when_read_ahead_is_unchanged() -> None:
    _, actions = step(playing_at(0, 0, 0, 0), SentenceFinished(rendition(0)))
    assert actions == (Synthesize(rendition(1), (rendition(2),)),)


def test_finishing_the_last_sentence_ends_the_reading() -> None:
    reading, actions = step(playing_at(2, 0, 0, 0), SentenceFinished(rendition(2)))
    assert reading.status == "ended"
    assert actions == (End(),)


def test_a_finish_for_audio_no_longer_loaded_is_ignored() -> None:
    reading = playing_at(2, 0, 0, 0, 0)
    assert step(reading, SentenceFinished(rendition(1))) == (reading, ())


def test_an_ended_reading_ignores_everything() -> None:
    reading = replace(playing_at(0, 0), status="ended", loaded=None)
    assert step(reading, AudioReady(rendition(0))) == (reading, ())
    assert step(reading, SentenceFinished(rendition(0))) == (reading, ())


def test_a_reading_plays_front_to_back() -> None:
    # Stands in for the shell, with an engine that always has the audio ready.
    reading, actions = start(sentences(0, 0, 1, 1, 2), SETTINGS)
    played: list[int] = []
    while reading.status != "ended":
        reading, actions = step(reading, _reply(actions))
        played += [a.rendition.index for a in actions if isinstance(a, Play)]
    assert played == [0, 1, 2, 3, 4]


def _reply(actions: tuple[Action, ...]) -> AudioReady | SentenceFinished:
    for action in actions:
        match action:
            case Synthesize(due=Rendition() as due):
                return AudioReady(due)
            case Play(rendition):
                return SentenceFinished(rendition)
            case _:
                pass
    raise AssertionError(f"nothing to answer in {actions}")
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/core`
Expected: collection error, `ModuleNotFoundError: No module named 'lector.core.session'`

- [x] **Step 3: Implement** `src/lector/core/session.py` (new file):

```python
"""One reading of one document, as a pure state machine.

`step` takes where a reading stands and one thing that happened, and returns where it
stands now plus the actions the caller must carry out. Threads, audio, Safari and the
clock all live in the caller.
"""

from dataclasses import dataclass, replace
from typing import Literal

type Changes = Literal["next", "now"]
type Status = Literal["playing", "paused", "ended"]

# How many sentences past the current one to have synthesized in advance.
READ_AHEAD = 3


@dataclass(frozen=True, slots=True)
class Sentence:
    text: str
    paragraph: int


@dataclass(frozen=True, slots=True)
class ReadingSettings:
    voice: str
    speed: float
    # Whether a speed or voice change waits for the next sentence or restarts this one.
    changes: Changes = "next"


@dataclass(frozen=True, slots=True)
class Rendition:
    """One sentence as spoken in one voice at one speed: the unit of synthesized audio."""

    index: int
    voice: str
    speed: float


@dataclass(frozen=True, slots=True)
class Reading:
    sentences: tuple[Sentence, ...]
    # The latest settings. They differ from `loaded`'s voice or speed while a change waits
    # for the next sentence.
    settings: ReadingSettings
    current: int = 0
    status: Status = "playing"
    # The audio in the player for the current sentence; None while it is being synthesized.
    loaded: Rendition | None = None


# Events


@dataclass(frozen=True, slots=True)
class AudioReady:
    rendition: Rendition


@dataclass(frozen=True, slots=True)
class SentenceFinished:
    rendition: Rendition


type Event = AudioReady | SentenceFinished


# Actions


@dataclass(frozen=True, slots=True)
class Play:
    """Load this audio into the player from its start. A paused player stays paused."""

    rendition: Rendition


@dataclass(frozen=True, slots=True)
class Synthesize:
    """Replace everything asked for before. `due` is the current sentence's audio, needed
    at once (None when it is already loaded); `ahead` is the next few, in order."""

    due: Rendition | None
    ahead: tuple[Rendition, ...]


@dataclass(frozen=True, slots=True)
class End:
    """The reading is over."""


type Action = Play | Synthesize | End


def start(
    sentences: tuple[Sentence, ...], settings: ReadingSettings
) -> tuple[Reading, tuple[Action, ...]]:
    if not sentences:
        raise ValueError("a reading needs at least one sentence")
    reading = Reading(sentences=sentences, settings=settings)
    return reading, (_wanted(reading),)


def step(reading: Reading, event: Event) -> tuple[Reading, tuple[Action, ...]]:
    if reading.status == "ended":
        return reading, ()
    match event:
        case AudioReady(rendition):
            after, actions = _audio_ready(reading, rendition)
        case SentenceFinished(rendition):
            after, actions = _sentence_finished(reading, rendition)
    if _wanted(after) != _wanted(reading):
        actions = (*actions, _wanted(after))
    return after, actions


def _wanted(reading: Reading) -> Synthesize:
    """What the reading needs synthesized, all in the latest settings."""
    if reading.status == "ended":
        return Synthesize(None, ())
    last = min(reading.current + READ_AHEAD, len(reading.sentences) - 1)
    voice, speed = reading.settings.voice, reading.settings.speed
    ahead = tuple(Rendition(i, voice, speed) for i in range(reading.current + 1, last + 1))
    return Synthesize(_due(reading) if reading.loaded is None else None, ahead)


def _audio_ready(reading: Reading, rendition: Rendition) -> tuple[Reading, tuple[Action, ...]]:
    if reading.loaded is not None or rendition != _due(reading):
        return reading, ()
    return replace(reading, loaded=rendition), (Play(rendition),)


def _sentence_finished(
    reading: Reading, rendition: Rendition
) -> tuple[Reading, tuple[Action, ...]]:
    if rendition != reading.loaded:
        return reading, ()
    if reading.current == len(reading.sentences) - 1:
        return replace(reading, status="ended", loaded=None), (End(),)
    return replace(reading, current=reading.current + 1, loaded=None), ()


def _due(reading: Reading) -> Rendition:
    """The rendition the current sentence should be played in."""
    return Rendition(reading.current, reading.settings.voice, reading.settings.speed)
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `15 passed`; `All checks passed!`; `26 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 5 files`.

- [x] **Step 5: Commit (owner)** — `Add the reading state machine: start, ask for audio, play each sentence to the end`

## Task 3: Toggle, skips, the 1.5 s rule and jump

The "where it reads" commands, which act at once: play/pause, next and previous sentence, next and previous paragraph, and jump. Each move drops the playing audio (`Stop`) and asks for the new sentence. Previous sentence and previous paragraph use the player's position for the 1.5 s rule (decision B2). Skips at the ends do nothing (B1), and a skip while paused stays paused (B3).

- [x] **Step 1: Write the failing tests** in `tests/core/test_session.py`: extend the import list, add a `Toggle` line to the ended-reading test, and append the new tests:

```diff
@@ -5,14 +5,24 @@ import pytest
 from lector.core.session import (
     Action,
     AudioReady,
+    CommandGiven,
     End,
+    Jump,
+    NextParagraph,
+    NextSentence,
+    Pause,
     Play,
+    PreviousParagraph,
+    PreviousSentence,
     Reading,
     ReadingSettings,
     Rendition,
+    Resume,
     Sentence,
     SentenceFinished,
+    Stop,
     Synthesize,
+    Toggle,
     start,
     step,
 )
@@ -102,6 +112,7 @@ def test_an_ended_reading_ignores_everything() -> None:
     reading = replace(playing_at(0, 0), status="ended", loaded=None)
     assert step(reading, AudioReady(rendition(0))) == (reading, ())
     assert step(reading, SentenceFinished(rendition(0))) == (reading, ())
+    assert step(reading, CommandGiven(Toggle())) == (reading, ())
 
 
 def test_a_reading_plays_front_to_back() -> None:
@@ -124,3 +135,102 @@ def _reply(actions: tuple[Action, ...]) -> AudioReady | SentenceFinished:
             case _:
                 pass
     raise AssertionError(f"nothing to answer in {actions}")
+
+
+def test_toggle_pauses_a_playing_reading() -> None:
+    reading, actions = step(playing_at(0, 0, 0), CommandGiven(Toggle()))
+    assert (reading.status, actions) == ("paused", (Pause(),))
+
+
+def test_toggle_resumes_a_paused_reading() -> None:
+    reading, actions = step(replace(playing_at(0, 0, 0), status="paused"), CommandGiven(Toggle()))
+    assert (reading.status, actions) == ("playing", (Resume(),))
+
+
+def test_audio_arriving_while_paused_is_loaded_and_stays_paused() -> None:
+    reading, _ = start(sentences(0, 0), SETTINGS)
+    reading, _ = step(reading, CommandGiven(Toggle()))
+    reading, actions = step(reading, AudioReady(rendition(0)))
+    assert (reading.status, reading.loaded) == ("paused", rendition(0))
+    assert actions[0] == Play(rendition(0))
+
+
+def test_next_sentence_drops_the_audio_and_asks_for_the_next() -> None:
+    reading, actions = step(playing_at(1, 0, 0, 0, 0, 0, 0), CommandGiven(NextSentence()))
+    assert (reading.current, reading.loaded) == (2, None)
+    assert actions == (Stop(), Synthesize(rendition(2), renditions(3, 5)))
+
+
+def test_next_sentence_on_the_last_does_nothing() -> None:
+    reading = playing_at(2, 0, 0, 0)
+    assert step(reading, CommandGiven(NextSentence())) == (reading, ())
+
+
+def test_a_skip_while_paused_stays_paused() -> None:
+    paused = replace(playing_at(0, 0, 0, 0), status="paused")
+    reading, _ = step(paused, CommandGiven(NextSentence()))
+    assert (reading.current, reading.status) == (1, "paused")
+
+
+@pytest.mark.parametrize(
+    ("current", "position_s", "expected"),
+    [
+        (2, 0.4, 1),  # early in a sentence: the one before
+        (2, 1.5, 1),  # exactly 1.5 s is not "more than"
+        (2, 1.6, 2),  # past 1.5 s: restart this one
+        (0, 0.4, 0),  # nothing before the first: restart it
+    ],
+)
+def test_previous_sentence_follows_the_restart_rule(
+    current: int, position_s: float, expected: int
+) -> None:
+    command = CommandGiven(PreviousSentence(), position_s)
+    reading, actions = step(playing_at(current, 0, 0, 0, 0), command)
+    assert (reading.current, reading.loaded) == (expected, None)
+    assert actions[0] == Stop()
+
+
+def test_restarting_a_sentence_asks_for_it_again() -> None:
+    _, actions = step(playing_at(1, 0, 0, 0), CommandGiven(PreviousSentence(), 3.0))
+    assert actions == (Stop(), Synthesize(rendition(1), (rendition(2),)))
+
+
+def test_next_paragraph_goes_to_the_start_of_the_next() -> None:
+    reading, _ = step(playing_at(0, 0, 0, 1, 1, 2), CommandGiven(NextParagraph()))
+    assert reading.current == 2
+
+
+def test_next_paragraph_in_the_last_paragraph_does_nothing() -> None:
+    reading = playing_at(2, 0, 0, 1, 1)
+    assert step(reading, CommandGiven(NextParagraph())) == (reading, ())
+
+
+@pytest.mark.parametrize(
+    ("current", "position_s", "expected"),
+    [
+        (4, 0.2, 2),  # mid-paragraph: this paragraph's start
+        (2, 0.4, 0),  # early in a paragraph's first sentence: the paragraph before
+        (2, 2.0, 2),  # past 1.5 s into a paragraph's first sentence: restart the paragraph
+        (0, 0.4, 0),  # nothing before the first paragraph: restart it
+    ],
+)
+def test_previous_paragraph_follows_the_restart_rule(
+    current: int, position_s: float, expected: int
+) -> None:
+    command = CommandGiven(PreviousParagraph(), position_s)
+    reading, actions = step(playing_at(current, 0, 0, 1, 1, 1), command)
+    assert (reading.current, reading.loaded) == (expected, None)
+    assert actions[0] == Stop()
+
+
+def test_jump_reads_from_there_and_resumes_a_paused_reading() -> None:
+    paused = replace(playing_at(0, 0, 0, 0, 0, 0, 0), status="paused")
+    reading, actions = step(paused, CommandGiven(Jump(3)))
+    assert (reading.current, reading.status) == (3, "playing")
+    assert actions == (Stop(), Resume(), Synthesize(rendition(3), renditions(4, 5)))
+
+
+@pytest.mark.parametrize(("index", "expected"), [(99, 2), (-5, 0)])
+def test_jump_out_of_range_goes_to_the_nearest_end(index: int, expected: int) -> None:
+    reading, _ = step(playing_at(1, 0, 0, 0), CommandGiven(Jump(index)))
+    assert reading.current == expected
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/core`
Expected: collection error, `ImportError: cannot import name 'CommandGiven' from 'lector.core.session'`

- [x] **Step 3: Implement** in `src/lector/core/session.py`, applied as one write of the whole file:

```diff
@@ -13,6 +13,8 @@ type Status = Literal["playing", "paused", "ended"]
 
 # How many sentences past the current one to have synthesized in advance.
 READ_AHEAD = 3
+# Going back from further into a sentence than this restarts it instead.
+RESTART_AFTER_S = 1.5
 
 
 @dataclass(frozen=True, slots=True)
@@ -50,9 +52,54 @@ class Reading:
     loaded: Rendition | None = None
 
 
+# Commands, from the page or any later control
+
+
+@dataclass(frozen=True, slots=True)
+class Toggle:
+    """Pause if playing, play if paused."""
+
+
+@dataclass(frozen=True, slots=True)
+class NextSentence:
+    pass
+
+
+@dataclass(frozen=True, slots=True)
+class PreviousSentence:
+    pass
+
+
+@dataclass(frozen=True, slots=True)
+class NextParagraph:
+    pass
+
+
+@dataclass(frozen=True, slots=True)
+class PreviousParagraph:
+    pass
+
+
+@dataclass(frozen=True, slots=True)
+class Jump:
+    """Read from this sentence on, resuming if paused."""
+
+    index: int
+
+
+type Command = Toggle | NextSentence | PreviousSentence | NextParagraph | PreviousParagraph | Jump
+
+
 # Events
 
 
+@dataclass(frozen=True, slots=True)
+class CommandGiven:
+    command: Command
+    # How far into the current sentence the player was, for going back.
+    position_s: float = 0.0
+
+
 @dataclass(frozen=True, slots=True)
 class AudioReady:
     rendition: Rendition
@@ -63,7 +110,7 @@ class SentenceFinished:
     rendition: Rendition
 
 
-type Event = AudioReady | SentenceFinished
+type Event = CommandGiven | AudioReady | SentenceFinished
 
 
 # Actions
@@ -76,6 +123,21 @@ class Play:
     rendition: Rendition
 
 
+@dataclass(frozen=True, slots=True)
+class Stop:
+    """Silence the player and drop its audio."""
+
+
+@dataclass(frozen=True, slots=True)
+class Pause:
+    pass
+
+
+@dataclass(frozen=True, slots=True)
+class Resume:
+    pass
+
+
 @dataclass(frozen=True, slots=True)
 class Synthesize:
     """Replace everything asked for before. `due` is the current sentence's audio, needed
@@ -90,7 +152,7 @@ class End:
     """The reading is over."""
 
 
-type Action = Play | Synthesize | End
+type Action = Play | Stop | Pause | Resume | Synthesize | End
 
 
 def start(
@@ -106,6 +168,8 @@ def step(reading: Reading, event: Event) -> tuple[Reading, tuple[Action, ...]]:
     if reading.status == "ended":
         return reading, ()
     match event:
+        case CommandGiven(command, position_s):
+            after, actions = _command(reading, command, position_s)
         case AudioReady(rendition):
             after, actions = _audio_ready(reading, rendition)
         case SentenceFinished(rendition):
@@ -125,6 +189,56 @@ def _wanted(reading: Reading) -> Synthesize:
     return Synthesize(_due(reading) if reading.loaded is None else None, ahead)
 
 
+def _command(
+    reading: Reading, command: Command, position_s: float
+) -> tuple[Reading, tuple[Action, ...]]:
+    current, last = reading.current, len(reading.sentences) - 1
+    match command:
+        case Toggle():
+            if reading.status == "playing":
+                return replace(reading, status="paused"), (Pause(),)
+            return replace(reading, status="playing"), (Resume(),)
+        case NextSentence():
+            return (reading, ()) if current == last else _go(reading, current + 1)
+        case PreviousSentence():
+            if position_s > RESTART_AFTER_S or current == 0:
+                return _go(reading, current)
+            return _go(reading, current - 1)
+        case NextParagraph():
+            following = _paragraph_end(reading, current) + 1
+            return (reading, ()) if following > last else _go(reading, following)
+        case PreviousParagraph():
+            first = _paragraph_start(reading, current)
+            if current != first or position_s > RESTART_AFTER_S or first == 0:
+                return _go(reading, first)
+            return _go(reading, _paragraph_start(reading, first - 1))
+        case Jump(index):
+            after, actions = _go(reading, min(max(index, 0), last))
+            if after.status == "paused":
+                return replace(after, status="playing"), (*actions, Resume())
+            return after, actions
+
+
+def _go(reading: Reading, index: int) -> tuple[Reading, tuple[Action, ...]]:
+    """Move to a sentence, or restart this one, dropping the audio that was playing."""
+    return replace(reading, current=index, loaded=None), (Stop(),)
+
+
+def _paragraph_start(reading: Reading, index: int) -> int:
+    paragraph = reading.sentences[index].paragraph
+    while index > 0 and reading.sentences[index - 1].paragraph == paragraph:
+        index -= 1
+    return index
+
+
+def _paragraph_end(reading: Reading, index: int) -> int:
+    paragraph = reading.sentences[index].paragraph
+    last = len(reading.sentences) - 1
+    while index < last and reading.sentences[index + 1].paragraph == paragraph:
+        index += 1
+    return index
+
+
 def _audio_ready(reading: Reading, rendition: Rendition) -> tuple[Reading, tuple[Action, ...]]:
     if reading.loaded is not None or rendition != _due(reading):
         return reading, ()
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `35 passed`; `All checks passed!`; `26 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 5 files`.

- [x] **Step 5: Commit (owner)** — `Add play/pause, sentence and paragraph skips with the 1.5 s rule, and jump to the session`

## Task 4: Speed and voice changes

The "how it reads" commands: `ChangeSpeed(delta)` (the ⌥− / ⌥= keys), `SetSpeed(value)` and `SetVoice(voice)`. Speeds snap to 0.05 steps within 0.5–2.0, including the one `start` is given. In `"next"` mode the sentence playing finishes and read-ahead switches to the new value at once. In `"now"` mode the sentence restarts with it. A sentence still waiting for its audio takes the new value straight away in either mode.

- [x] **Step 1: Write the failing tests** in `tests/core/test_session.py`: extend the import list, give `renditions` a `voice` parameter, and append the new tests:

```diff
@@ -5,6 +5,7 @@ import pytest
 from lector.core.session import (
     Action,
     AudioReady,
+    ChangeSpeed,
     CommandGiven,
     End,
     Jump,
@@ -20,6 +21,8 @@ from lector.core.session import (
     Resume,
     Sentence,
     SentenceFinished,
+    SetSpeed,
+    SetVoice,
     Stop,
     Synthesize,
     Toggle,
@@ -39,8 +42,10 @@ def rendition(index: int, speed: float = 1.0, voice: str = "af_heart") -> Rendit
     return Rendition(index, voice, speed)
 
 
-def renditions(first: int, last: int, speed: float = 1.0) -> tuple[Rendition, ...]:
-    return tuple(rendition(i, speed) for i in range(first, last + 1))
+def renditions(
+    first: int, last: int, speed: float = 1.0, voice: str = "af_heart"
+) -> tuple[Rendition, ...]:
+    return tuple(rendition(i, speed, voice) for i in range(first, last + 1))
 
 
 def playing_at(index: int, *paragraphs: int) -> Reading:
@@ -234,3 +239,92 @@ def test_jump_reads_from_there_and_resumes_a_paused_reading() -> None:
 def test_jump_out_of_range_goes_to_the_nearest_end(index: int, expected: int) -> None:
     reading, _ = step(playing_at(1, 0, 0, 0), CommandGiven(Jump(index)))
     assert reading.current == expected
+
+
+def now_mode(reading: Reading) -> Reading:
+    return replace(reading, settings=replace(reading.settings, changes="now"))
+
+
+@pytest.mark.parametrize(("given", "snapped"), [(1.03, 1.05), (3.0, 2.0), (0.1, 0.5)])
+def test_start_snaps_the_speed_to_a_step_within_the_limits(given: float, snapped: float) -> None:
+    reading, _ = start(sentences(0), ReadingSettings(voice="af_heart", speed=given))
+    assert reading.settings.speed == snapped
+
+
+def test_a_speed_change_lets_the_current_sentence_finish() -> None:
+    reading, actions = step(playing_at(0, 0, 0, 0, 0, 0), CommandGiven(ChangeSpeed(0.05)))
+    assert (reading.loaded, reading.settings.speed) == (rendition(0), 1.05)
+    assert actions == (Synthesize(None, renditions(1, 3, speed=1.05)),)
+
+
+def test_the_next_sentence_plays_at_the_pending_speed() -> None:
+    reading, _ = step(playing_at(0, 0, 0, 0), CommandGiven(ChangeSpeed(0.05)))
+    reading, actions = step(reading, SentenceFinished(rendition(0)))
+    assert actions == (Synthesize(rendition(1, speed=1.05), (rendition(2, speed=1.05),)),)
+    reading, actions = step(reading, AudioReady(rendition(1, speed=1.05)))
+    assert actions[0] == Play(rendition(1, speed=1.05))
+
+
+def test_changing_back_to_the_playing_speed_clears_the_pending_change() -> None:
+    reading, _ = step(playing_at(0, 0, 0, 0, 0, 0), CommandGiven(ChangeSpeed(0.05)))
+    reading, actions = step(reading, CommandGiven(ChangeSpeed(-0.05)))
+    assert reading.settings == SETTINGS
+    assert actions == (Synthesize(None, renditions(1, 3)),)
+
+
+def test_repeated_speed_steps_land_exactly_on_the_step() -> None:
+    reading = playing_at(0, 0)
+    for _ in range(10):
+        reading, _ = step(reading, CommandGiven(ChangeSpeed(0.05)))
+    assert reading.settings.speed == 1.5
+
+
+def test_a_speed_change_past_the_limit_does_nothing() -> None:
+    reading = replace(playing_at(0, 0, 0), settings=replace(SETTINGS, speed=2.0))
+    assert step(reading, CommandGiven(ChangeSpeed(0.05))) == (reading, ())
+
+
+def test_set_speed_snaps_to_a_step() -> None:
+    reading, _ = step(playing_at(0, 0), CommandGiven(SetSpeed(1.23)))
+    assert reading.settings.speed == 1.25
+
+
+def test_a_voice_change_lets_the_current_sentence_finish() -> None:
+    reading, actions = step(playing_at(0, 0, 0, 0, 0, 0), CommandGiven(SetVoice("bf_emma")))
+    assert (reading.loaded, reading.settings.voice) == (rendition(0), "bf_emma")
+    assert actions == (Synthesize(None, renditions(1, 3, voice="bf_emma")),)
+
+
+def test_a_skip_with_a_change_pending_uses_the_new_value() -> None:
+    reading, _ = step(playing_at(0, 0, 0, 0), CommandGiven(ChangeSpeed(0.05)))
+    _, actions = step(reading, CommandGiven(NextSentence()))
+    assert actions == (Stop(), Synthesize(rendition(1, speed=1.05), (rendition(2, speed=1.05),)))
+
+
+def test_a_change_while_the_sentence_waits_for_audio_applies_to_it() -> None:
+    reading, _ = start(sentences(0, 0, 0, 0, 0), SETTINGS)
+    _, actions = step(reading, CommandGiven(ChangeSpeed(0.05)))
+    assert actions == (Synthesize(rendition(0, speed=1.05), renditions(1, 3, speed=1.05)),)
+
+
+def test_now_mode_restarts_the_sentence_at_the_new_speed() -> None:
+    reading = now_mode(playing_at(0, 0, 0, 0, 0, 0))
+    reading, actions = step(reading, CommandGiven(ChangeSpeed(0.05)))
+    assert (reading.current, reading.loaded) == (0, None)
+    assert actions == (Stop(), Synthesize(rendition(0, speed=1.05), renditions(1, 3, speed=1.05)))
+
+
+def test_now_mode_restarts_the_sentence_in_the_new_voice() -> None:
+    reading = now_mode(playing_at(0, 0, 0))
+    _, actions = step(reading, CommandGiven(SetVoice("bf_emma")))
+    assert actions == (
+        Stop(),
+        Synthesize(rendition(0, voice="bf_emma"), (rendition(1, voice="bf_emma"),)),
+    )
+
+
+def test_now_mode_while_paused_restarts_and_stays_paused() -> None:
+    reading = replace(now_mode(playing_at(0, 0, 0)), status="paused")
+    reading, actions = step(reading, CommandGiven(ChangeSpeed(0.05)))
+    assert (reading.status, reading.loaded) == ("paused", None)
+    assert actions[0] == Stop()
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/core`
Expected: collection error, `ImportError: cannot import name 'ChangeSpeed' from 'lector.core.session'`

- [x] **Step 3: Implement** in `src/lector/core/session.py`, applied as one write of the whole file:

```diff
@@ -15,6 +15,8 @@ type Status = Literal["playing", "paused", "ended"]
 READ_AHEAD = 3
 # Going back from further into a sentence than this restarts it instead.
 RESTART_AFTER_S = 1.5
+MIN_SPEED = 0.5
+MAX_SPEED = 2.0
 
 
 @dataclass(frozen=True, slots=True)
@@ -87,7 +89,32 @@ class Jump:
     index: int
 
 
-type Command = Toggle | NextSentence | PreviousSentence | NextParagraph | PreviousParagraph | Jump
+@dataclass(frozen=True, slots=True)
+class ChangeSpeed:
+    delta: float
+
+
+@dataclass(frozen=True, slots=True)
+class SetSpeed:
+    value: float
+
+
+@dataclass(frozen=True, slots=True)
+class SetVoice:
+    voice: str
+
+
+type Command = (
+    Toggle
+    | NextSentence
+    | PreviousSentence
+    | NextParagraph
+    | PreviousParagraph
+    | Jump
+    | ChangeSpeed
+    | SetSpeed
+    | SetVoice
+)
 
 
 # Events
@@ -160,7 +187,8 @@ def start(
 ) -> tuple[Reading, tuple[Action, ...]]:
     if not sentences:
         raise ValueError("a reading needs at least one sentence")
-    reading = Reading(sentences=sentences, settings=settings)
+    snapped = replace(settings, speed=_snap_speed(settings.speed))
+    reading = Reading(sentences=sentences, settings=snapped)
     return reading, (_wanted(reading),)
 
 
@@ -217,6 +245,30 @@ def _command(
             if after.status == "paused":
                 return replace(after, status="playing"), (*actions, Resume())
             return after, actions
+        case ChangeSpeed(delta):
+            speed = _snap_speed(reading.settings.speed + delta)
+            return _change(reading, replace(reading.settings, speed=speed))
+        case SetSpeed(value):
+            return _change(reading, replace(reading.settings, speed=_snap_speed(value)))
+        case SetVoice(voice):
+            return _change(reading, replace(reading.settings, voice=voice))
+
+
+def _change(reading: Reading, settings: ReadingSettings) -> tuple[Reading, tuple[Action, ...]]:
+    """Take new settings: from the next sentence, or in "now" mode by restarting this one.
+    A sentence still waiting for its audio takes them at once either way."""
+    if settings == reading.settings:
+        return reading, ()
+    after = replace(reading, settings=settings)
+    if settings.changes == "now" and reading.loaded is not None:
+        return _go(after, after.current)
+    return after, ()
+
+
+def _snap_speed(speed: float) -> float:
+    """Round to the nearest 0.05 and clamp to the speed limits. Dividing by 20 keeps each
+    step exact, where multiplying by 0.05 gives 23 * 0.05 == 1.1500000000000001."""
+    return min(MAX_SPEED, max(MIN_SPEED, round(speed * 20) / 20))
 
 
 def _go(reading: Reading, index: int) -> tuple[Reading, tuple[Action, ...]]:
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `50 passed`; `All checks passed!`; `26 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 5 files`.

- [x] **Step 5: Commit (owner)** — `Add speed and voice changes to the session, waiting for the next sentence or restarting in now mode`

## Task 5: Close out the slice

- [x] Review the slice's diffs end to end (agent)
- [x] Amend the spec where the plan deviated from its letter (agent): §4.1's session bullets (state as `Reading` with `settings`, `current`, `status` and `loaded`; `Rendition`; the events `CommandGiven(command, position_s)`, `AudioReady(rendition)` and `SentenceFinished(rendition)`; the actions `Play`, `Stop`, `Pause`, `Resume`, `Synthesize(due, ahead)` and `End`); §4.1's engine paragraph (it serves `Synthesize` by replacing its queue, caches by `Rendition`, and answers a cached `due` at once); §9's engine bullet (the read-ahead depth now lives in the session as `READ_AHEAD = 3`, which the engine slice may retune); §9's tick-shell bullet (each tick's event order, from *Review focus*)
- [x] Write the slice index's Result note and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase1-slice2-session`

## Done when

Every rule in spec §4.2 items 3–4 has a test, and so do skips at both ends, paragraph skips, pending values, `"now"` mode and the end of the reading. `uv run pytest` passes 50 tests: 48 in `tests/core/test_session.py`, the import boundary, and the page script in WebKit. `ruff check` is clean, `ruff format --check` reports 26 files, `basedpyright` reports 0 errors, and `npm run check` and `npm run lint` are clean.

## Self-review

- **Spec coverage:** §4.2 invariant 3 (`"next"` waits: `test_a_speed_change_lets_the_current_sentence_finish`, `test_a_voice_change_lets_the_current_sentence_finish`; read-ahead uses the new value: the same two tests' `ahead`; `"now"` restarts: the three `now_mode` tests; skips act at once in both modes: `Stop` first in every skip test). Invariant 4 (`test_previous_sentence_follows_the_restart_rule`, including exactly 1.5 s). Design §5.3's keys all map to a command: ⌥Space `Toggle`, ⌥← / ⌥→ `PreviousSentence` / `NextSentence`, ⌥↑ / ⌥↓ `PreviousParagraph` / `NextParagraph`, ⌥− / ⌥= `ChangeSpeed(∓0.05)`. Spec §4.1's commands not sent this phase (`jump`, `setSpeed`, `voice`) are in the types and tested. Invariant 1 is strengthened in Task 1.
- **Placeholders:** none. Every hunk above was generated from the scratch commits.
- **Consistency:** `Rendition(index, voice, speed)` is the one key across `Play`, `AudioReady`, `SentenceFinished` and `Synthesize`; the test helpers `rendition` and `renditions` take `(index, speed, voice)` in that order throughout.
- **Deferred, with homes:** the event order within a tick, and answering a cached `due` in the same tick (the tick-shell slice); validating command values from the page (the page-script slice's contract types); Stop reading and an `End` reason (the any-article phase); retuning `READ_AHEAD` and cache eviction (the engine slice).
