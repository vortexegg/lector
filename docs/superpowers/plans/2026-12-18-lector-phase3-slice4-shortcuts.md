# Lector Phase 3 · Slice 4 — The global shortcuts: Implementation Plan

⌃⌥L and ⌃⌥⌘L, built in, drive `lector app` from whatever app is in front: ⌃⌥L starts reading the front Safari tab or pauses and resumes the reading, ⌃⌥⌘L reads the front tab instead. They are Carbon hot keys called through `ctypes`, as the spike showed, shown beside their items in the menu, and they work with Lector's own menu open, closing it and acting as a click would. A chord that won't register is the menu's message and a line on standard error until the messages slice (5) makes it a notification; changing the chords waits for the shortcut recorder in the roadmap.

Source of truth for the design is [the spec](../specs/2026-12-12-lector-phase-3-menu-bar-app-design.md) §3 (the hot-key spike), §4.1 (*The shortcut binding*), §5.3, §9 (the shortcuts slice's open question) and §4.2's invariant 2; the slice's scope is the Slice 4 entry in [the index](2026-12-12-lector-phase3-slices.md), plus "the shortcuts beside the menu's items", which slice 3 deferred here.

Branch: `phase3-slice4-shortcuts`, off `main` at `df769e0`. The prototype commit `e3be88b` (below) is on it.

## Global constraints

- **Files touched, and only these:** `src/lector/app/menu.py`, `src/lector/app/shortcuts.py` (new), `src/lector/app/status_menu.py`, `src/lector/app/control.py`, and their tests: `tests/app/test_menu.py`, `tests/app/test_shortcuts.py` (new), `tests/app/test_status_menu.py`, `tests/app/test_control.py`. Then the agent's docs: this plan, the spec, the slice index, the README, AGENTS.md's stack notes.
- **Every task ends green on every gate** (`uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in the order each task lists them (tests first). Each change is shown as a diff against the file as the task before left it; a new file is shown whole. A file changed in more than one place is one whole-file Write, checked with `cmp` against the scratch-verified copy first, and its escapes checked too (AGENTS.md's stack note on `\uXXXX`; these files hold `⌃⌥⇧⌘`, `¬` and `…` as literal characters, which is what the scratch copies hold).
- **No test registers a chord the owner uses, shows a status item, touches Safari, plays sound or writes outside a temporary folder.** The binding's tests register only ⌃⌥⇧⌘L, for a moment, and make a press by sending the handler the event Carbon sends; the app's run-loop tests use stand-ins for the status item and the shortcuts.
- **The owner's Safari is the owner's.** The walk in Task 5 is the owner's, each step listed in the chat turn.

## Decisions made before planning

All the agent's, for the owner to confirm or change at sign-off. Task 6 amends the spec for what was built.

1. **With Lector's menu open, the shortcuts are let go, and the menu's key equivalents take the press** (spec §9's open question, settled by the prototype below). The chords are shown beside their items as key equivalents. The menu's delegate unregisters the hot keys in `menuWillOpen:` and registers them again in `menuDidClose:`, which AppKit calls before the chosen item's action. With the hot keys let go, a press reaches the open menu as an ordinary key press, AppKit matches it to the item showing that chord, and the menu closes and chooses it, as a click would. **Two consequences worth knowing:** a press while the menu shows the item disabled (Listen while a reading waits for the voice) does nothing, which is what the same press does with the menu closed; and a press with the menu open goes through the item, so it does exactly what choosing the item does.
2. **Why let go, when `--keep` behaved the same in the owner's check:** with the hot keys held, an open menu still took the press and nothing was delivered afterwards, but nothing found says why the held hot key isn't also delivered, and the first spike (no key equivalents) showed Carbon holding presses until the menu closed. Letting go is the behaviour with a known mechanism (KeyboardShortcuts does the same), for about a dozen lines.
3. **The chords live in the menu's model.** `lector.app.menu` gains `Chord` (a key and its modifiers, with a `label` such as `⌃⌥⌘L` in macOS's modifier order) and `SHORTCUTS`, the two built-in chords and the choice each makes, beside `Choice`, which they map from. `Item` gains an optional `chord`, shown beside it. The binding takes `SHORTCUTS` from there, so the menu and the hot keys can't disagree.
4. **The binding is `lector.app.shortcuts.Shortcuts`, ctypes only, no PyObjC**: it installs one handler on `GetEventDispatcherTarget` when made, `hold()` registers each chord not held yet and answers a message for each refused, `let_go()` unregisters them, and closing does both and removes the handler. Hot keys are numbered from 1 in `SHORTCUTS`'s order under the signature `'LcTr'`; a press of another signature or number is left to other handlers. The ctypes callback is kept on the object, and an exception from a press is printed and the event still taken: without that guard, ctypes hands Carbon a garbage status (observed: 1515427504).
5. **A press is the same `choose` as a menu click**, on the main thread, where Carbon delivers it: Listen starts or toggles, Read front tab instead replaces (spec §5.3; invariant 2 holds as it does for the menu). So `Control` doesn't change apart from decision 6.
6. **A chord that won't register is the menu's message and a line on standard error**, through `Control.say`, which is `Control._say` made public (its eleven calls renamed). It is said at start, and again each time the menu closes and the chord is still refused. Carbon doesn't refuse a chord another app holds (both act, spec §5.3), so in practice only the process's own duplicate (-9878) is refused. The messages slice makes it a notification.
7. **`run_app` gains a `shortcuts` parameter**, defaulting to `Shortcuts`, and the status item's maker is given a `menu_open` callback as well as `choose`. The app's run-loop tests pass stand-ins for both, so `uv run pytest` never registers ⌃⌥L while the owner's app may be holding it; the two existing run-loop tests are changed to pass the stand-in.
8. **The test chord is ⌃⌥⇧⌘L** (all four modifiers), registered for milliseconds. Say so if you use it (a Hyper key, say), and the tests will take another.

**Research pass (2026-12-18), recorded in [prototypes/hotkey/README.md](../../../prototypes/hotkey/README.md):** sindresorhus/KeyboardShortcuts, shpakovski/MASShortcut, soffes/HotKey and Amethyst (which uses MASShortcut) all install on `GetEventDispatcherTarget`. None closes its menu on a press. MASShortcut, HotKey and Amethyst do nothing about an open menu; KeyboardShortcuts unregisters its hot keys while a menu tracks and matches raw key-downs itself in the event-tracking run-loop mode (a run-loop observer peeking at AppKit's queue), leaving the menu open, and documents that otherwise presses are "buffered up and triggered when the menu closes". Lector shows its chords as key equivalents, so AppKit's own menu does the matching and closes the menu; the run-loop observer isn't needed. **Prototype:** `prototypes/hotkey/menu_open.py` (commit `e3be88b`); the owner's run on 2026-12-18 showed both chords as hot keys with the menu closed, and with it open each closed the menu and chose its item once, with nothing delivered afterwards and the hot key back once the menu closed.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `e3be88b` (a `git worktree` in the scratch directory, with `data/`, `wheels/` and `node_modules/` linked in, and `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`), task by task, each task's tests run red before its code. Each **Expected:** line was observed in that copy, at that task's own commit there. The copy lacks this plan file, which `ruff format --check` counts, so the real tree's "files already formatted" is the scratch figure plus one, as the Expected lines below already give it.

Specifically checked, rather than assumed:

- **The gates at `df769e0`** (`main`, and `e3be88b` in scratch): 733 passed and 16 expected failures, ruff clean, 89 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.
- **Carbon without an app:** a synthetic hot-key event (`CreateEvent` for `'keyb'`/5 with an `'hkid'` parameter, `SendEventToEventTarget` to the dispatcher target) reaches the installed handler with no `NSApplication`; after `RemoveEventHandler` it answers -9874 (not handled); registering a chord the process already holds answers -9878.
- **Key equivalents:** an `NSMenu` given a key-down through `performKeyEquivalent:` chooses the item whose key equivalent has exactly those modifiers (⌃⌥L the Listen item, ⌃⌥⌘L the instead item, ⌃L neither). The tracking path, a press with the menu open in the menu bar, can't be driven headlessly: that was the owner's prototype run, and is step 6 of Task 5's walk.
- **Mutations**, run with `PYTHONDONTWRITEBYTECODE=1 -p no:cacheprovider`, each caught: `hold` registering a held chord again; `let_go` forgetting without unregistering; closing without removing the handler; no signature check; no guard around a press (Carbon gets a garbage status); a registration not recorded; the app never letting go while the menu is open; never closing the shortcuts; a press not wired to `choose`; a refused chord not said; a chord not drawn. **Not caught by a test:** the status item not setting its menu's delegate, since no test opens a real menu; Task 5's walk does (step 6).
- **The app's tests are steady:** `tests/app/test_menu.py`, `test_shortcuts.py`, `test_status_menu.py` and `test_control.py` passed three runs in a row (55 tests).
- **Not checked by the agent, and why:** `lector app` itself, which registers ⌃⌥L and ⌃⌥⌘L, shows a status item in the owner's menu bar and reads their Safari, is the owner's walk in Task 5.

---

## Task 1: The chords in the menu's model

The menu's model learns what a chord is and which two are built in, and the Listen and Read front tab instead items carry theirs. Nothing draws or registers them yet (Tasks 3 and 4), so the app looks the same after this task.

- [ ] **Step 1: Write the failing tests** in `tests/app/test_menu.py` (several regions: one whole-file Write)

```diff
@@ -2,7 +2,18 @@
 
 from dataclasses import replace
 
-from lector.app.menu import LONGEST, Choice, Entry, Item, Line, Separator, State, menu
+from lector.app.menu import (
+    LONGEST,
+    SHORTCUTS,
+    Choice,
+    Chord,
+    Entry,
+    Item,
+    Line,
+    Separator,
+    State,
+    menu,
+)
 from lector.core.session import Reading, ReadingSettings, Rendition, Sentence
 
 SENTENCES = tuple(Sentence(f"Sentence {i}.", i) for i in range(307))
@@ -32,11 +43,11 @@ def test_with_nothing_reading_the_menu_offers_to_listen_and_quit() -> None:
     assert menu(State("ready")) == (
         Line("Not reading"),
         Separator(),
-        Item("Listen to front Safari tab", "listen"),
+        Item("Listen to front Safari tab", "listen", chord=SHORTCUTS["listen"]),
         Item("Stop reading", "stop", enabled=False),
         Item("Next sentence", "next", enabled=False),
         Item("Previous sentence", "previous", enabled=False),
-        Item("Read front tab instead", "instead"),
+        Item("Read front tab instead", "instead", chord=SHORTCUTS["instead"]),
         Separator(),
         Item("Quit Lector", "quit"),
     )
@@ -57,14 +68,33 @@ def test_a_reading_waiting_for_the_voice_can_be_stopped_or_replaced() -> None:
 def test_a_reading_shows_its_title_and_where_it_is() -> None:
     entries = menu(State("ready", title=TITLE, reading=playing()))
     assert lines(entries) == [TITLE, "Sentence 12 of 307 · 1.10× · af_heart"]
-    assert item(entries, "listen") == Item("Pause", "listen")
+    assert item(entries, "listen") == Item("Pause", "listen", chord=SHORTCUTS["listen"])
     assert enabled(entries) == {"listen", "stop", "next", "previous", "instead", "quit"}
 
 
 def test_a_paused_reading_says_so_and_offers_to_resume() -> None:
     entries = menu(State("ready", title=TITLE, reading=replace(playing(), status="paused")))
     assert lines(entries)[1] == "Sentence 12 of 307 · 1.10× · af_heart · paused"
-    assert item(entries, "listen") == Item("Resume", "listen")
+    assert item(entries, "listen") == Item("Resume", "listen", chord=SHORTCUTS["listen"])
+
+
+def test_the_shortcuts_are_shown_beside_the_items_they_choose_whatever_their_titles() -> None:
+    for state in (
+        State("ready"),
+        State("ready", title=TITLE, reading=playing()),
+        State("ready", title=TITLE, reading=replace(playing(), status="paused")),
+    ):
+        entries = menu(state)
+        chords = {entry.choice: entry.chord for entry in entries if isinstance(entry, Item)}
+        assert {choice: chord.label for choice, chord in chords.items() if chord} == {
+            "listen": "⌃⌥L",
+            "instead": "⌃⌥⌘L",
+        }
+
+
+def test_a_chord_is_labelled_with_its_modifiers_in_apple_s_order() -> None:
+    chord = Chord("l", frozenset({"command", "shift", "option", "control"}))
+    assert chord.label == "⌃⌥⇧⌘L"
 
 
 def test_a_speed_waiting_for_the_next_sentence_is_marked() -> None:
```

- [ ] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_menu.py`
Expected: collection error, `ImportError: cannot import name 'SHORTCUTS' from 'lector.app.menu'`

- [ ] **Step 3: Implement** in `src/lector/app/menu.py` (several regions: one whole-file Write)

```diff
@@ -2,7 +2,8 @@
 
 Its first lines say what is being read and where the reading is, then the last message;
 below them are the reading's controls, then Quit. A control that doesn't apply now is
-disabled; nothing that isn't built yet is shown.
+disabled; nothing that isn't built yet is shown. The global shortcuts are shown beside the
+items they choose.
 """
 
 from dataclasses import dataclass
@@ -14,6 +15,10 @@ from lector.core.session import Reading
 type Choice = Literal["listen", "stop", "next", "previous", "instead", "quit"]
 # Whether Kokoro is still loading, loaded, or failed to load.
 type Voice = Literal["loading", "ready", "failed"]
+type Modifier = Literal["control", "option", "shift", "command"]
+
+# Each modifier's symbol, in the order macOS shows them.
+_SYMBOLS: dict[Modifier, str] = {"control": "⌃", "option": "⌥", "shift": "⇧", "command": "⌘"}
 
 # The longest line the menu shows; a longer one is cut short with an ellipsis, so a long
 # title or message doesn't stretch the menu across the screen.
@@ -31,6 +36,27 @@ class State:
     message: str | None = None
 
 
+@dataclass(frozen=True, slots=True)
+class Chord:
+    """A key pressed with modifiers, such as ⌃⌥L."""
+
+    # The key's character, in lower case.
+    key: str
+    modifiers: frozenset[Modifier]
+
+    @property
+    def label(self) -> str:
+        symbols = (symbol for modifier, symbol in _SYMBOLS.items() if modifier in self.modifiers)
+        return "".join(symbols) + self.key.upper()
+
+
+# The global shortcuts, built in until they can be changed, and what each chooses.
+SHORTCUTS: dict[Choice, Chord] = {
+    "listen": Chord("l", frozenset({"control", "option"})),
+    "instead": Chord("l", frozenset({"control", "option", "command"})),
+}
+
+
 @dataclass(frozen=True, slots=True)
 class Line:
     """A line that only shows something."""
@@ -45,6 +71,8 @@ class Item:
     title: str
     choice: Choice
     enabled: bool = True
+    # The shortcut shown beside it, which makes the same choice from any app.
+    chord: Chord | None = None
 
 
 @dataclass(frozen=True, slots=True)
@@ -66,12 +94,13 @@ def menu(state: State) -> tuple[Entry, ...]:
     if state.message is not None:
         lines.append(Line(_short(state.message)))
     can_start = state.voice != "failed"
+    chord = SHORTCUTS["listen"]
     if reading is None:
-        listen = Item("Listen to front Safari tab", "listen", can_start and not waiting)
+        listen = Item("Listen to front Safari tab", "listen", can_start and not waiting, chord)
     elif reading.status == "paused":
-        listen = Item("Resume", "listen")
+        listen = Item("Resume", "listen", chord=chord)
     else:
-        listen = Item("Pause", "listen")
+        listen = Item("Pause", "listen", chord=chord)
     return (
         *lines,
         Separator(),
@@ -79,7 +108,7 @@ def menu(state: State) -> tuple[Entry, ...]:
         Item("Stop reading", "stop", state.title is not None),
         Item("Next sentence", "next", reading is not None),
         Item("Previous sentence", "previous", reading is not None),
-        Item("Read front tab instead", "instead", can_start),
+        Item("Read front tab instead", "instead", can_start, SHORTCUTS["instead"]),
         Separator(),
         Item("Quit Lector", "quit"),
     )
```

- [ ] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 735 passed and 16 expected failures; ruff clean; 90 files already formatted; basedpyright 0 errors, 0 warnings, 0 notes; tsc clean; Biome 17 files, no fixes.

- [ ] **Step 5: Commit (owner)** — `Give the menu's model the two built-in chords, ⌃⌥L beside Listen and ⌃⌥⌘L beside Read front tab instead`

## Task 2: The Carbon binding

`lector.app.shortcuts.Shortcuts` registers chords as Carbon hot keys through `ctypes` and calls back with the choice a press makes. Its tests press a hot key by sending the handler the event Carbon sends, and register only ⌃⌥⇧⌘L, for a moment. Nothing in the app uses it until Task 4.

- [ ] **Step 1: Write the failing tests** in `tests/app/test_shortcuts.py` (new)

```python
"""The global shortcuts through Carbon's hot keys. A press is the event Carbon sends when a
hot key is pressed, sent here to the same place, so no key is pressed. The one chord the
tests register, ⌃⌥⇧⌘L, is one no one uses, and it is held only for a moment."""

import ctypes
from ctypes import POINTER, byref, c_double, c_int32, c_uint32, c_ulong, c_void_p

import pytest

from lector.app.menu import SHORTCUTS, Choice, Chord
from lector.app.shortcuts import (
    EVENT_CLASS_KEYBOARD,
    EVENT_HOTKEY_PRESSED,
    EVENT_NOT_HANDLED,
    PARAM_DIRECT_OBJECT,
    SIGNATURE,
    TYPE_HOTKEY_ID,
    EventHotKeyID,
    Shortcuts,
    fourcc,
)

UNUSED = Chord("l", frozenset({"control", "option", "shift", "command"}))

carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
carbon.GetEventDispatcherTarget.restype = c_void_p
carbon.CreateEvent.argtypes = [c_void_p, c_uint32, c_uint32, c_double, c_uint32, POINTER(c_void_p)]
carbon.CreateEvent.restype = c_int32
carbon.SetEventParameter.argtypes = [c_void_p, c_uint32, c_uint32, c_ulong, c_void_p]
carbon.SetEventParameter.restype = c_int32
carbon.SendEventToEventTarget.argtypes = [c_void_p, c_void_p]
carbon.SendEventToEventTarget.restype = c_int32
carbon.ReleaseEvent.argtypes = [c_void_p]


def press(number: int, signature: int = SIGNATURE) -> int:
    """Send the event Carbon sends when hot key `number` is pressed. Answers Carbon's
    status: 0 if a handler took it."""
    event = c_void_p()
    made = carbon.CreateEvent(None, EVENT_CLASS_KEYBOARD, EVENT_HOTKEY_PRESSED, 0, 0, byref(event))
    assert made == 0
    try:
        hotkey = EventHotKeyID(signature, number)
        size = ctypes.sizeof(hotkey)
        set_id = carbon.SetEventParameter(
            event, PARAM_DIRECT_OBJECT, TYPE_HOTKEY_ID, size, byref(hotkey)
        )
        assert set_id == 0
        return carbon.SendEventToEventTarget(event, carbon.GetEventDispatcherTarget())
    finally:
        carbon.ReleaseEvent(event)


def test_a_press_makes_the_choice_of_its_chord() -> None:
    pressed: list[Choice] = []
    # Hot keys are numbered from 1, in the order their chords are given.
    with Shortcuts(SHORTCUTS, pressed.append):
        assert press(2) == 0
        assert press(1) == 0
    assert pressed == ["instead", "listen"]


def test_a_press_of_a_hot_key_that_is_not_lector_s_is_left_alone() -> None:
    pressed: list[Choice] = []
    with Shortcuts(SHORTCUTS, pressed.append):
        assert press(1, signature=fourcc("Othr")) == EVENT_NOT_HANDLED
        assert press(3) == EVENT_NOT_HANDLED
    assert pressed == []


def test_once_closed_a_press_reaches_nothing() -> None:
    pressed: list[Choice] = []
    with Shortcuts(SHORTCUTS, pressed.append):
        pass
    assert press(1) == EVENT_NOT_HANDLED
    assert pressed == []


def test_a_press_that_fails_is_printed_and_still_taken(capsys: pytest.CaptureFixture[str]) -> None:
    def fail(_choice: Choice) -> None:
        raise RuntimeError("the press failed")

    with Shortcuts(SHORTCUTS, fail):
        assert press(1) == 0
    assert "RuntimeError: the press failed" in capsys.readouterr().err


def test_a_chord_held_is_refused_to_a_second_holder_in_the_same_process() -> None:
    with Shortcuts({"listen": UNUSED}, lambda _: None) as first:
        assert first.hold() == ()
        # Holding again what is held already registers nothing more.
        assert first.hold() == ()
        with Shortcuts({"listen": UNUSED}, lambda _: None) as second:
            assert second.hold() == ("Couldn't set up the shortcut ⌃⌥⇧⌘L (error -9878).",)


def test_a_chord_let_go_can_be_held_again() -> None:
    with Shortcuts({"listen": UNUSED}, lambda _: None) as first:
        assert first.hold() == ()
        first.let_go()
        with Shortcuts({"listen": UNUSED}, lambda _: None) as second:
            assert second.hold() == ()
        assert first.hold() == ()
```

- [ ] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_shortcuts.py`
Expected: collection error, `ModuleNotFoundError: No module named 'lector.app.shortcuts'`

- [ ] **Step 3: Implement** in `src/lector/app/shortcuts.py` (new)

```python
"""Lector's global shortcuts, as Carbon hot keys: a chord pressed in any app reaches Lector
before the app in front sees it, and needs no Accessibility or Input Monitoring permission.

PyObjC has no wrapper for Carbon's hot keys, so they are called through ctypes. Carbon
delivers a press on the main thread, through the main run loop, so everything here runs
there.
"""

import ctypes
import traceback
from collections.abc import Callable, Mapping
from ctypes import CFUNCTYPE, POINTER, Structure, byref, c_int32, c_uint32, c_ulong, c_void_p
from types import TracebackType
from typing import Self

from lector.app.menu import Choice, Chord, Modifier


def fourcc(text: str) -> int:
    """A four-character code, as Carbon's headers write them."""
    return int.from_bytes(text.encode("ascii"), "big")


# From Carbon's headers: Events.h for the keys and modifiers, CarbonEvents.h for the rest.
_KEY_CODES = {"l": 0x25}
_MODIFIERS: dict[Modifier, int] = {
    "command": 1 << 8,
    "shift": 1 << 9,
    "option": 1 << 11,
    "control": 1 << 12,
}
EVENT_CLASS_KEYBOARD = fourcc("keyb")
EVENT_HOTKEY_PRESSED = 5
PARAM_DIRECT_OBJECT = fourcc("----")
TYPE_HOTKEY_ID = fourcc("hkid")
# What a handler answers for an event it leaves to others.
EVENT_NOT_HANDLED = -9874
# Marks Lector's own hot keys.
SIGNATURE = fourcc("LcTr")


class EventTypeSpec(Structure):
    _fields_ = [("eventClass", c_uint32), ("eventKind", c_uint32)]


class EventHotKeyID(Structure):
    _fields_ = [("signature", c_uint32), ("id", c_uint32)]


_Handler = CFUNCTYPE(c_int32, c_void_p, c_void_p, c_void_p)

_carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
_carbon.GetEventDispatcherTarget.restype = c_void_p
_carbon.InstallEventHandler.argtypes = [
    c_void_p,
    _Handler,
    c_ulong,
    POINTER(EventTypeSpec),
    c_void_p,
    POINTER(c_void_p),
]
_carbon.InstallEventHandler.restype = c_int32
_carbon.RemoveEventHandler.argtypes = [c_void_p]
_carbon.RemoveEventHandler.restype = c_int32
_carbon.RegisterEventHotKey.argtypes = [
    c_uint32,
    c_uint32,
    EventHotKeyID,
    c_void_p,
    c_uint32,
    POINTER(c_void_p),
]
_carbon.RegisterEventHotKey.restype = c_int32
_carbon.UnregisterEventHotKey.argtypes = [c_void_p]
_carbon.UnregisterEventHotKey.restype = c_int32
_carbon.GetEventParameter.argtypes = [
    c_void_p,
    c_uint32,
    c_uint32,
    POINTER(c_uint32),
    c_ulong,
    POINTER(c_ulong),
    c_void_p,
]
_carbon.GetEventParameter.restype = c_int32


class Shortcuts:
    """The chords as global shortcuts: while they are held, pressing one calls `press`
    with the choice it makes. Closing lets go of them and stops listening."""

    def __init__(self, chords: Mapping[Choice, Chord], press: Callable[[Choice], None]) -> None:
        # Each chord's hot key is numbered from 1, in the order given.
        self._chords = dict(enumerate(chords.items(), start=1))
        self._press = press
        self._held: dict[int, c_void_p] = {}
        # Kept for as long as it is installed, since Carbon holds only a pointer to it.
        self._handler = _Handler(self._on_press)
        self._installed = c_void_p()
        spec = EventTypeSpec(EVENT_CLASS_KEYBOARD, EVENT_HOTKEY_PRESSED)
        target = _carbon.GetEventDispatcherTarget()
        status = _carbon.InstallEventHandler(
            target, self._handler, 1, byref(spec), None, byref(self._installed)
        )
        if status != 0:
            raise OSError(f"Couldn't listen for shortcuts (error {status}).")

    def hold(self) -> tuple[str, ...]:
        """Register each chord not held already. Answers a message for each that couldn't
        be, which another app holding the same chord doesn't cause: both then act."""
        problems: list[str] = []
        for number, (_, chord) in self._chords.items():
            if number in self._held:
                continue
            ref = c_void_p()
            status = _carbon.RegisterEventHotKey(
                _KEY_CODES[chord.key],
                sum(_MODIFIERS[modifier] for modifier in chord.modifiers),
                EventHotKeyID(SIGNATURE, number),
                _carbon.GetEventDispatcherTarget(),
                0,
                byref(ref),
            )
            if status == 0:
                self._held[number] = ref
            else:
                problems.append(f"Couldn't set up the shortcut {chord.label} (error {status}).")
        return tuple(problems)

    def let_go(self) -> None:
        """Unregister every chord held, so a press goes to the app in front."""
        for number in list(self._held):
            _carbon.UnregisterEventHotKey(self._held.pop(number))

    def close(self) -> None:
        self.let_go()
        _carbon.RemoveEventHandler(self._installed)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        _type: type[BaseException] | None,
        _error: BaseException | None,
        _traceback: TracebackType | None,
    ) -> None:
        self.close()

    def _on_press(self, _call: object, event: object, _data: object) -> int:
        hotkey = EventHotKeyID()
        size = ctypes.sizeof(hotkey)
        status = _carbon.GetEventParameter(
            event, PARAM_DIRECT_OBJECT, TYPE_HOTKEY_ID, None, size, None, byref(hotkey)
        )
        if status != 0 or hotkey.signature != SIGNATURE or hotkey.id not in self._chords:
            return EVENT_NOT_HANDLED
        # An exception can't go back through Carbon, so it is printed here.
        try:
            self._press(self._chords[hotkey.id][0])
        except Exception:
            traceback.print_exc()
        return 0
```

- [ ] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 741 passed and 16 expected failures; ruff clean; 92 files already formatted; basedpyright 0 errors, 0 warnings, 0 notes; tsc clean; Biome 17 files, no fixes.

- [ ] **Step 5: Commit (owner)** — `Register chords as Carbon hot keys through ctypes, held and let go, with a press calling back with its choice`

## Task 3: The chords beside the menu's items

The status item's menu shows each item's chord as its key equivalent, so ⌃⌥L appears beside Listen (or Pause, or Resume) and ⌃⌥⌘L beside Read front tab instead, and an open menu given the chord chooses the item. **The shortcuts don't work from other apps until Task 4**, and the app isn't run in this task.

- [ ] **Step 1: Write the failing tests** in `tests/app/test_status_menu.py` (two regions: one whole-file Write)

```diff
@@ -11,12 +11,21 @@ from collections.abc import Callable, Iterator, Sequence
 from pathlib import Path
 
 import pytest
-from AppKit import NSApplication, NSMenu
+from AppKit import (
+    NSApplication,
+    NSEvent,
+    NSEventModifierFlagCommand,
+    NSEventModifierFlagControl,
+    NSEventModifierFlagOption,
+    NSEventTypeKeyDown,
+    NSMenu,
+)
 from fakes import FakeTab, fake_output
+from Foundation import NSPoint
 
 from lector.app.control import Control
 from lector.app.host import repeat
-from lector.app.menu import Choice, Entry, Item, Line, Separator
+from lector.app.menu import SHORTCUTS, Choice, Entry, Item, Line, Separator
 from lector.app.status_menu import chooser, draw, run_app
 from lector.core.engine import FakeSynth
 
@@ -99,6 +108,45 @@ def test_a_menu_redrawn_with_another_shape_is_made_again() -> None:
     assert [title for title, _, _ in shown(nsmenu)][:3] == ["The Quiet Orchard", "Finished.", "-"]
 
 
+CHORDS = (
+    Item("Listen to front Safari tab", "listen", chord=SHORTCUTS["listen"]),
+    Item("Read front tab instead", "instead", chord=SHORTCUTS["instead"]),
+    Item("Quit Lector", "quit"),
+)
+CONTROL_OPTION = NSEventModifierFlagControl | NSEventModifierFlagOption
+
+
+def key_down(modifiers: int) -> object:
+    """L pressed with the modifiers, as AppKit reports it."""
+    return NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(  # noqa: E501
+        NSEventTypeKeyDown, NSPoint(0, 0), modifiers, 0, 0, None, "¬", "l", False, 0x25
+    )
+
+
+def test_an_item_shows_its_chord_beside_it() -> None:
+    nsmenu = NSMenu.alloc().init()
+    draw(nsmenu, CHORDS, chooser(lambda _: None))
+    assert [
+        (item.keyEquivalent(), item.keyEquivalentModifierMask()) for item in nsmenu.itemArray()
+    ] == [
+        ("l", CONTROL_OPTION),
+        ("l", CONTROL_OPTION | NSEventModifierFlagCommand),
+        ("", 0),
+    ]
+
+
+def test_a_chord_the_open_menu_is_given_chooses_the_item_showing_it() -> None:
+    NSApplication.sharedApplication()
+    chosen: list[Choice] = []
+    nsmenu = NSMenu.alloc().init()
+    target = chooser(chosen.append)
+    draw(nsmenu, CHORDS, target)
+    assert nsmenu.performKeyEquivalent_(key_down(CONTROL_OPTION | NSEventModifierFlagCommand))
+    assert nsmenu.performKeyEquivalent_(key_down(CONTROL_OPTION))
+    assert not nsmenu.performKeyEquivalent_(key_down(NSEventModifierFlagControl))
+    assert chosen == ["instead", "listen"]
+
+
 class StandIn:
     """Stands in for the status item: keeps what it is asked to draw, and lets a test
     choose from it."""
```

- [ ] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_status_menu.py`
Expected: 2 failed, 6 passed: `test_an_item_shows_its_chord_beside_it` (no item has a key equivalent) and `test_a_chord_the_open_menu_is_given_chooses_the_item_showing_it` (`assert False` from `performKeyEquivalent_`)

- [ ] **Step 3: Implement** in `src/lector/app/status_menu.py` (several regions: one whole-file Write)

```diff
@@ -19,6 +19,10 @@ from typing import Any, Protocol
 from AppKit import (
     NSApplication,
     NSApplicationActivationPolicyAccessory,
+    NSEventModifierFlagCommand,
+    NSEventModifierFlagControl,
+    NSEventModifierFlagOption,
+    NSEventModifierFlagShift,
     NSImage,
     NSMenu,
     NSMenuItem,
@@ -30,11 +34,17 @@ from PyObjCTools import MachSignals
 
 from lector.app.control import Control
 from lector.app.host import TICK_S, repeat, stop_app
-from lector.app.menu import Choice, Entry, Item, Line, Separator, menu
+from lector.app.menu import Choice, Chord, Entry, Item, Line, Modifier, Separator, menu
 
 # The status item's icon, an SF Symbol, until Lector has an icon of its own.
 ICON = "speaker.wave.2"
 QUIT_SIGNALS = (signal.SIGINT, signal.SIGTERM)
+_MODIFIER_FLAGS: dict[Modifier, int] = {
+    "control": NSEventModifierFlagControl,
+    "option": NSEventModifierFlagOption,
+    "shift": NSEventModifierFlagShift,
+    "command": NSEventModifierFlagCommand,
+}
 
 
 class StatusMenu(Protocol):
@@ -90,10 +100,11 @@ def draw(nsmenu: Any, entries: Sequence[Entry], target: Any) -> None:
         match entry:
             case Line(text):
                 _set_title(item, text)
-            case Item(title, choice, enabled):
+            case Item(title, choice, enabled, chord):
                 _set_title(item, title)
                 item.setRepresentedObject_(choice)
                 item.setEnabled_(enabled)
+                _set_chord(item, chord)
             case Separator():
                 pass
 
@@ -179,3 +190,14 @@ def _new_item(entry: Entry, target: Any) -> Any:
 def _set_title(item: Any, title: str) -> None:
     if item.title() != title:
         item.setTitle_(title)
+
+
+def _set_chord(item: Any, chord: Chord | None) -> None:
+    """Show the chord beside the item, as its key equivalent: an open menu given the chord
+    chooses the item, as a click would."""
+    key = chord.key if chord is not None else ""
+    flags = sum(_MODIFIER_FLAGS[modifier] for modifier in chord.modifiers) if chord else 0
+    if item.keyEquivalent() != key:
+        item.setKeyEquivalent_(key)
+    if item.keyEquivalentModifierMask() != flags:
+        item.setKeyEquivalentModifierMask_(flags)
```

- [ ] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 743 passed and 16 expected failures; ruff clean; 92 files already formatted; basedpyright 0 errors, 0 warnings, 0 notes; tsc clean; Biome 17 files, no fixes.

- [ ] **Step 5: Commit (owner)** — `Show each shortcut beside its menu item as a key equivalent, which an open menu chooses the item for`

## Task 4: The app holds the shortcuts

`lector app` holds ⌃⌥L and ⌃⌥⌘L from start to quit, a press acts as choosing its item does, the shortcuts are let go while the menu is open (decision 1), and a chord that won't register is the menu's message. `Control.say`, until now private, is how the app outside `Control` says something.

Files in this order: `tests/app/test_control.py`, `src/lector/app/control.py`, `tests/app/test_status_menu.py`, `src/lector/app/status_menu.py`.

- [ ] **Step 1: Write the failing tests** in `tests/app/test_control.py` (added at the end: one edit)

```diff
@@ -373,3 +373,20 @@ def test_the_last_message_stays_until_the_next_reading_starts(lector: Lector) ->
     lector.tab()
     control.choose("listen")
     assert control.state.message is None
+
+
+def test_a_message_from_elsewhere_in_the_app_is_the_menu_s_line_and_is_logged(
+    lector: Lector,
+) -> None:
+    control = lector.start()
+    control.say("Couldn't set up the shortcut ⌃⌥L (error -9878).")
+    assert control.state.message == "Couldn't set up the shortcut ⌃⌥L (error -9878)."
+    assert lector.said.getvalue().endswith("Couldn't set up the shortcut ⌃⌥L (error -9878).\n")
+
+
+def test_saying_nothing_leaves_the_last_message(lector: Lector) -> None:
+    control = lector.start()
+    lector.tab(InitAnswer("Empty", ()))
+    control.choose("listen")
+    control.say()
+    assert control.state.message == "Nothing to read on this page."
```

- [ ] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_control.py -k "elsewhere or saying"`
Expected: 2 failed, `AttributeError: 'Control' object has no attribute 'say'`

- [ ] **Step 3: Implement** in `src/lector/app/control.py` (eleven calls renamed: one whole-file Write)

```diff
@@ -91,7 +91,7 @@ class Control:
         self._instead: Tab | None = None
         self.message: str | None = None
         loaded = load(settings_file)
-        self._say(*loaded.problems)
+        self.say(*loaded.problems)
         # Set from the loading thread; read on the main thread, which notices it in a tick.
         self._voice: Future[Synth] = Future()
         self._voice_noticed = False
@@ -144,7 +144,7 @@ class Control:
         if not self._voice_noticed and self._voice.done():
             self._voice_noticed = True
             if (error := self._voice.exception()) is not None:
-                self._say(str(error))
+                self.say(str(error))
                 if self._current is not None:
                     self._close(self._current)
         current = self._current
@@ -190,7 +190,7 @@ class Control:
         try:
             return self._front_tab()
         except SafariError as error:
-            self._say(str(error))
+            self.say(str(error))
             return None
 
     def _start(self, tab: Tab) -> None:
@@ -202,10 +202,10 @@ class Control:
         try:
             held.enter_context(one_reading(self._reading_lock))
         except AlreadyReading as error:
-            self._say(str(error))
+            self.say(str(error))
             return
         loaded = load(self._settings_file)
-        self._say(*loaded.problems)
+        self.say(*loaded.problems)
         try:
             answer = tab.start()
         except Exception as error:
@@ -217,7 +217,7 @@ class Control:
         if not answer.sentences:
             self._leave(tab)
             held.close()
-            self._say("Nothing to read on this page.")
+            self.say("Nothing to read on this page.")
             return
         remember = Remember(self._settings_file, loaded.settings)
         self._current = _Reading(
@@ -257,7 +257,7 @@ class Control:
             self._leave(current.tab)
         current.held.close()
         self._current = None
-        self._say(*(text for text in (said, current.remember.problem) if text is not None))
+        self.say(*(text for text in (said, current.remember.problem) if text is not None))
         if self._instead is not None:
             tab, self._instead = self._instead, None
             self._start(tab)
@@ -270,14 +270,15 @@ class Control:
 
     def _fail(self, error: Exception) -> None:
         if isinstance(error, SafariError | ContractError):
-            self._say(str(error))
+            self.say(str(error))
         elif isinstance(error, PortAudioError):
-            self._say(f"No audio output: {error}")
+            self.say(f"No audio output: {error}")
         else:
             self._trace(error)
-            self._say(f"Reading failed: {error}")
+            self.say(f"Reading failed: {error}")
 
-    def _say(self, *texts: str) -> None:
+    def say(self, *texts: str) -> None:
+        """Make the texts the menu's message, and log each. Nothing said leaves the message."""
         if texts:
             self.message = " ".join(texts)
             for text in texts:
```

- [ ] **Step 4: Run them and watch them pass**

Run: `uv run pytest tests/app/test_control.py`
Expected: 25 passed

- [ ] **Step 5: Write the failing tests** in `tests/app/test_status_menu.py` (several regions: one whole-file Write)

```diff
@@ -7,7 +7,7 @@ import os
 import signal
 import threading
 import time
-from collections.abc import Callable, Iterator, Sequence
+from collections.abc import Callable, Iterator, Mapping, Sequence
 from pathlib import Path
 
 import pytest
@@ -25,7 +25,7 @@ from Foundation import NSPoint
 
 from lector.app.control import Control
 from lector.app.host import repeat
-from lector.app.menu import SHORTCUTS, Choice, Entry, Item, Line, Separator
+from lector.app.menu import SHORTCUTS, Choice, Chord, Entry, Item, Line, Separator
 from lector.app.status_menu import chooser, draw, run_app
 from lector.core.engine import FakeSynth
 
@@ -149,12 +149,13 @@ def test_a_chord_the_open_menu_is_given_chooses_the_item_showing_it() -> None:
 
 class StandIn:
     """Stands in for the status item: keeps what it is asked to draw, and lets a test
-    choose from it."""
+    choose from it and open and close it."""
 
     made: StandIn | None = None
 
-    def __init__(self, choose: Callable[[Choice], None]) -> None:
+    def __init__(self, choose: Callable[[Choice], None], menu_open: Callable[[bool], None]) -> None:
         self.choose = choose
+        self.menu_open = menu_open
         self.drawn: list[tuple[Entry, ...]] = []
         StandIn.made = self
 
@@ -162,6 +163,39 @@ class StandIn:
         self.drawn.append(tuple(entries))
 
 
+class FakeShortcuts:
+    """Stands in for the global shortcuts: keeps what the app asks of them, refuses to hold
+    the chords in `refused`, and lets a test press one."""
+
+    made: FakeShortcuts | None = None
+    refused: tuple[str, ...] = ()
+
+    def __init__(self, chords: Mapping[Choice, Chord], press: Callable[[Choice], None]) -> None:
+        self.chords = dict(chords)
+        self.press = press
+        self.asked: list[str] = []
+        FakeShortcuts.made = self
+
+    def hold(self) -> tuple[str, ...]:
+        self.asked.append("hold")
+        return tuple(
+            f"Couldn't set up the shortcut {self.chords[choice].label} (error -9878)."
+            for choice in self.chords
+            if choice in self.refused
+        )
+
+    def let_go(self) -> None:
+        self.asked.append("let go")
+
+    def close(self) -> None:
+        self.asked.append("close")
+
+
+@pytest.fixture(autouse=True)
+def nothing_refused() -> None:
+    FakeShortcuts.refused = ()
+
+
 def later(call: Callable[[], None], after_s: float) -> None:
     """Call once on the main run loop, after `after_s`."""
 
@@ -194,13 +228,23 @@ def choose_later(choice: Choice, after_s: float) -> None:
     later(call, after_s)
 
 
+def stand_in() -> StandIn:
+    assert StandIn.made is not None
+    return StandIn.made
+
+
+def shortcuts() -> FakeShortcuts:
+    assert FakeShortcuts.made is not None
+    return FakeShortcuts.made
+
+
 def test_quit_closes_the_reading_and_stops_the_app(tmp_path: Path) -> None:
     log: list[str] = []
     control = paused_reading(tmp_path, log)
     choose_later("listen", 0.1)
     choose_later("quit", 0.3)
     started = time.monotonic()
-    run_app(control, StandIn)
+    run_app(control, StandIn, FakeShortcuts)
     # Quit stopped it, not the watchdog.
     assert time.monotonic() - started < 2
     assert log == ["start", "destroy", "output closed"]
@@ -213,9 +257,45 @@ def test_a_kill_quits_as_quit_does_and_leaves_python_s_signal_handlers(tmp_path:
     control = paused_reading(tmp_path, log)
     choose_later("listen", 0.1)
     threading.Timer(0.3, os.kill, (os.getpid(), signal.SIGTERM)).start()
-    run_app(control, StandIn)
+    run_app(control, StandIn, FakeShortcuts)
     assert log == ["start", "destroy", "output closed"]
     # Ctrl-C reaches Python again, as it did before the app ran.
     with pytest.raises(KeyboardInterrupt):
         os.kill(os.getpid(), signal.SIGINT)
         time.sleep(1)
+
+
+def test_the_app_holds_the_global_shortcuts_until_it_quits(tmp_path: Path) -> None:
+    control = paused_reading(tmp_path, [])
+    choose_later("quit", 0.1)
+    run_app(control, StandIn, FakeShortcuts)
+    assert shortcuts().chords == SHORTCUTS
+    assert shortcuts().asked == ["hold", "close"]
+
+
+def test_a_shortcut_pressed_acts_as_its_item_chosen_does(tmp_path: Path) -> None:
+    log: list[str] = []
+    control = paused_reading(tmp_path, log)
+    later(lambda: shortcuts().press("listen"), 0.1)
+    later(lambda: stand_in().choose("quit"), 0.3)
+    run_app(control, StandIn, FakeShortcuts)
+    assert log == ["start", "destroy", "output closed"]
+    # The menu was drawn again after the press, with the reading in it.
+    assert any(entries[0] == Line("The Quiet Orchard") for entries in stand_in().drawn)
+
+
+def test_the_shortcuts_let_go_while_the_menu_is_open(tmp_path: Path) -> None:
+    control = paused_reading(tmp_path, [])
+    later(lambda: stand_in().menu_open(True), 0.1)
+    later(lambda: stand_in().menu_open(False), 0.2)
+    choose_later("quit", 0.3)
+    run_app(control, StandIn, FakeShortcuts)
+    assert shortcuts().asked == ["hold", "let go", "hold", "close"]
+
+
+def test_a_shortcut_that_cannot_be_held_is_the_menu_s_message(tmp_path: Path) -> None:
+    FakeShortcuts.refused = ("listen",)
+    control = paused_reading(tmp_path, [])
+    choose_later("quit", 0.1)
+    run_app(control, StandIn, FakeShortcuts)
+    assert Line("Couldn't set up the shortcut ⌃⌥L (error -9878).") in stand_in().drawn[0]
```

- [ ] **Step 6: Run them and watch them fail**

Run: `uv run pytest tests/app/test_status_menu.py`
Expected: 6 failed, 6 passed; every run-loop test fails with `TypeError: run_app() takes from 1 to 2 positional arguments but 3 were given`

- [ ] **Step 7: Implement** in `src/lector/app/status_menu.py` (several regions: one whole-file Write)

```diff
@@ -9,11 +9,16 @@ no timer, so an idle Lector doesn't wake the Mac. Ctrl-C and a kill, such as lau
 logout, quit as Quit does, closing any reading first. They reach the app through a Mach
 port on the run loop, which wakes it as a timer would; Python's own signal handler would
 wait for the next timer to run.
+
+The global shortcuts are held while the app runs, and act as their items do. While the
+menu is open they are let go: Carbon would keep a press until the menu closed, whereas the
+open menu takes the chord as a key press and chooses the item showing it, closing as it
+would for a click.
 """
 
 import signal
 import traceback
-from collections.abc import Callable, Sequence
+from collections.abc import Callable, Mapping, Sequence
 from typing import Any, Protocol
 
 from AppKit import (
@@ -34,7 +39,18 @@ from PyObjCTools import MachSignals
 
 from lector.app.control import Control
 from lector.app.host import TICK_S, repeat, stop_app
-from lector.app.menu import Choice, Chord, Entry, Item, Line, Modifier, Separator, menu
+from lector.app.menu import (
+    SHORTCUTS,
+    Choice,
+    Chord,
+    Entry,
+    Item,
+    Line,
+    Modifier,
+    Separator,
+    menu,
+)
+from lector.app.shortcuts import Shortcuts
 
 # The status item's icon, an SF Symbol, until Lector has an icon of its own.
 ICON = "speaker.wave.2"
@@ -51,6 +67,18 @@ class StatusMenu(Protocol):
     def draw(self, entries: Sequence[Entry]) -> None: ...
 
 
+class GlobalShortcuts(Protocol):
+    def hold(self) -> tuple[str, ...]: ...
+    def let_go(self) -> None: ...
+    def close(self) -> None: ...
+
+
+# Each is given what to do with a choice; the status menu also what to tell as it opens
+# and closes, and the shortcuts the chords to hold.
+type MakeStatusMenu = Callable[[Callable[[Choice], None], Callable[[bool], None]], StatusMenu]
+type MakeShortcuts = Callable[[Mapping[Choice, Chord], Callable[[Choice], None]], GlobalShortcuts]
+
+
 class Chooser(NSObject):
     """The target of the menu's items: hands each choice on to `choose`."""
 
@@ -64,13 +92,27 @@ def chooser(choose: Callable[[Choice], None]) -> Any:
     return target
 
 
+class Watcher(NSObject):
+    """The menu's delegate: says when the menu opens and once it has closed."""
+
+    def menuWillOpen_(self, _menu: Any) -> None:
+        self.menu_open(True)
+
+    def menuDidClose_(self, _menu: Any) -> None:
+        self.menu_open(False)
+
+
 class StatusItem:
-    """Lector's status item in the menu bar, with its menu."""
+    """Lector's status item in the menu bar, with its menu. `menu_open` is told when the
+    menu opens and once it has closed, before the action of an item chosen from it."""
 
-    def __init__(self, choose: Callable[[Choice], None]) -> None:
-        # Kept here, since a menu item doesn't keep its target alive.
+    def __init__(self, choose: Callable[[Choice], None], menu_open: Callable[[bool], None]) -> None:
+        # Kept here, since neither a menu item nor a menu keeps its target or delegate alive.
         self._chooser = chooser(choose)
+        self._watcher = Watcher.alloc().init()
+        self._watcher.menu_open = menu_open
         self._menu = NSMenu.alloc().init()
+        self._menu.setDelegate_(self._watcher)
         # Each item is enabled or not as the menu's model says.
         self._menu.setAutoenablesItems_(False)
         icon = NSImage.imageWithSystemSymbolName_accessibilityDescription_(ICON, "Lector")
@@ -110,9 +152,10 @@ def draw(nsmenu: Any, entries: Sequence[Entry], target: Any) -> None:
 
 
 def run_app(
-    control: Control, status_menu: Callable[[Callable[[Choice], None]], StatusMenu] = StatusItem
+    control: Control, status_menu: MakeStatusMenu = StatusItem, shortcuts: MakeShortcuts = Shortcuts
 ) -> None:
-    """Show Lector in the menu bar and run the main run loop until Quit, Ctrl-C or a kill."""
+    """Show Lector in the menu bar, hold the global shortcuts, and run the main run loop
+    until Quit, Ctrl-C or a kill."""
     app = NSApplication.sharedApplication()
     # No Dock icon and no menu bar of its own.
     app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
@@ -151,14 +194,27 @@ def run_app(
         control.quit()
         stop()
 
-    shown = status_menu(choose)
+    def hold() -> None:
+        control.say(*held.hold())
+
+    def menu_open(is_open: bool) -> None:
+        if is_open:
+            held.let_go()
+        else:
+            hold()
+            refresh()
+
+    held = shortcuts(SHORTCUTS, choose)
+    shown = status_menu(choose, menu_open)
     handlers = {number: signal.getsignal(number) for number in QUIT_SIGNALS}
     for number in QUIT_SIGNALS:
         MachSignals.signal(number, quit_on)
     try:
+        hold()
         refresh()
         app.run()
     finally:
+        held.close()
         # Python's own handlers, which the Mach port's replaced.
         for number, handler in handlers.items():
             if handler is not None:
```

- [ ] **Step 8: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 749 passed and 16 expected failures; ruff clean; 92 files already formatted; basedpyright 0 errors, 0 warnings, 0 notes; tsc clean; Biome 17 files, no fixes.

- [ ] **Step 9: Commit (owner)** — `Hold ⌃⌥L and ⌃⌥⌘L while lector app runs, letting go while its menu is open, and say a chord that won't register`

## Task 5: The README, and the owner's walk

The README says what the shortcuts do in `lector app`; then the owner checks them in their own Safari, which is the slice's done-when.

- [ ] **Step 1: Amend the README (agent, committed directly)**: in the `lector app` paragraph, after the sentence listing the menu's choices, add: "From any app, ⌃⌥L starts reading the front Safari tab, or pauses and resumes the reading, and ⌃⌥⌘L reads the front tab instead; both are shown beside their items in the menu and work with it open, and neither needs a permission." Commit: `Describe lector app's two shortcuts in the README`.

- [ ] **Step 2: The walk (owner)**, with an article open in Safari and a second article in another tab of the same window. Each step is in the chat turn when it is run; what to judge is marked.
  1. Run `uv run lector app` in a terminal. Open Lector's menu: ⌃⌥L shows beside "Listen to front Safari tab" and ⌃⌥⌘L beside "Read front tab instead". Close the menu.
  2. With the first article's tab in front in Safari, press ⌃⌥L. The reading starts (at once, or when "Loading the voice…" has gone).
  3. Bring the editor (VS Code) to the front and press ⌃⌥L: the reading pauses; press it again: it resumes. **Judge:** nothing is typed into the editor.
  4. Bring a terminal app to the front and do the same. **Judge:** the same, and nothing typed into the terminal.
  5. In Safari, switch to the second article's tab, bring the editor to the front, and press ⌃⌥⌘L: the first reading ends, its page is left clean, and the second article starts.
  6. Open Lector's menu and press ⌃⌥L. **Judge:** the menu closes at once and the reading pauses. Open it again (it now says "Resume") and press ⌃⌥L: it closes and the reading resumes. Open it again and press ⌃⌥⌘L: it closes and the front tab is read again from the start.
  7. Open the menu, close it with Escape, and press ⌃⌥L: the reading pauses (the shortcut is back after a menu closed without a choice). Press it again to resume.
  8. Choose Stop reading; then, with Safari in front, press ⌃⌥L: a fresh reading of the front tab starts.
  9. Choose Quit Lector: the terminal shows the prompt again with no traceback. Press ⌃⌥L in Safari: nothing reads.

  **The smoke script isn't needed**: nothing in the bridge, the page script or the contract changed.

## Task 6: Close out the slice

- [ ] Review the slice's diffs end to end, against the spec and the index's Slice 4 entry, and sweep for anything deferred with no home (agent)
- [ ] Amend the spec (agent): §4.1's *shortcut binding* and §5.3 as built (the chords beside the items, let go while the menu is open, a refused chord as the menu's message), and §9's shortcuts question as answered
- [ ] Add AGENTS.md stack notes (agent): a Carbon hot key pressed while the app's own menu is open is held until the menu closes, and an item showing the chord as its key equivalent takes the press instead; a synthetic hot-key event tests the binding without pressing keys; an exception out of a ctypes callback hands its C caller a garbage status
- [ ] Write the slice index's Result note and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase3-slice4-shortcuts`

## Done when

In the owner's Safari, ⌃⌥L and ⌃⌥⌘L start, pause and replace readings with Safari, a terminal and an editor in front, and with Lector's menu open, which closes and acts at once (Task 5's walk); all gates green: 749 passed and 16 expected failures, ruff clean, 92 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

## Self-review

- **Spec coverage:** §5.3's two shortcuts (Tasks 2 and 4), "taken before the front app sees it" (Carbon, walk steps 3 and 4), the menu-open behaviour (decision 1, Tasks 3 and 4, walk step 6); §4.1's binding on `GetEventDispatcherTarget` with the callback kept alive (Task 2) and a failure reported, not a crash (decision 6); §6's shortcut tests: registering and unregistering a chord no one uses, the id mapped to a choice, the process's own duplicate refused (Task 2); invariant 2, a press handled on the main thread through the same `choose` as a menu click (Task 4).
- **The index's tests line:** all three are in `test_shortcuts.py`.
- **Deferred, with homes:** a refused chord as a notification (slice 5, which already lists "a shortcut that didn't register" in spec §5.4); changing the chords, and their place in the settings file (the roadmap's shortcut recorder); global versions of the page's ⌥-keys (the roadmap's *Shortcut behaviour, revisit after use*); starting at the selection (the on-page controls phase, spec §5.3).
- **Consistency:** `Chord`, `SHORTCUTS`, `Shortcuts.hold`/`let_go`/`close`, `GlobalShortcuts`, `menu_open` and `Control.say` are named the same in every task; the message text "Couldn't set up the shortcut ⌃⌥L (error -9878)." is the same in the binding, its tests and the app's stand-in.
- **Risk:** the open-menu path rests on the owner's prototype run (two presses each way) and a walk step; no test can open a real menu.
