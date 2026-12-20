# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
"""The menu drawn from its model, and the app on the main run loop. No test here shows a
status item in the menu bar: the app's tests draw into a stand-in."""

import os
import signal
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path

import pytest
from AppKit import (
    NSApplication,
    NSEvent,
    NSEventModifierFlagCommand,
    NSEventModifierFlagControl,
    NSEventModifierFlagOption,
    NSEventTypeKeyDown,
    NSMenu,
)
from fakes import FakeTab, fake_output
from Foundation import NSPoint

from lector.app.control import Control
from lector.app.host import repeat
from lector.app.menu import SHORTCUTS, Choice, Chord, Entry, Item, Line, Separator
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


CHORDS = (
    Item("Listen to front Safari tab", "listen", chord=SHORTCUTS["listen"]),
    Item("Read front tab instead", "instead", chord=SHORTCUTS["instead"]),
    Item("Quit Lector", "quit"),
)
CONTROL_OPTION = NSEventModifierFlagControl | NSEventModifierFlagOption


def key_down(modifiers: int) -> object:
    """L pressed with the modifiers, as AppKit reports it."""
    return NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(  # noqa: E501
        NSEventTypeKeyDown, NSPoint(0, 0), modifiers, 0, 0, None, "¬", "l", False, 0x25
    )


def test_an_item_shows_its_chord_beside_it() -> None:
    nsmenu = NSMenu.alloc().init()
    draw(nsmenu, CHORDS, chooser(lambda _: None))
    assert [
        (item.keyEquivalent(), item.keyEquivalentModifierMask()) for item in nsmenu.itemArray()
    ] == [
        ("l", CONTROL_OPTION),
        ("l", CONTROL_OPTION | NSEventModifierFlagCommand),
        ("", 0),
    ]


def test_a_chord_the_open_menu_is_given_chooses_the_item_showing_it() -> None:
    NSApplication.sharedApplication()
    chosen: list[Choice] = []
    nsmenu = NSMenu.alloc().init()
    target = chooser(chosen.append)
    draw(nsmenu, CHORDS, target)
    assert nsmenu.performKeyEquivalent_(key_down(CONTROL_OPTION | NSEventModifierFlagCommand))
    assert nsmenu.performKeyEquivalent_(key_down(CONTROL_OPTION))
    assert not nsmenu.performKeyEquivalent_(key_down(NSEventModifierFlagControl))
    assert chosen == ["instead", "listen"]


class StandIn:
    """Stands in for the status item: keeps what it is asked to draw, and lets a test
    choose from it and open and close it."""

    made: StandIn | None = None

    def __init__(self, choose: Callable[[Choice], None], menu_open: Callable[[bool], None]) -> None:
        self.choose = choose
        self.menu_open = menu_open
        self.drawn: list[tuple[Entry, ...]] = []
        StandIn.made = self

    def draw(self, entries: Sequence[Entry]) -> None:
        self.drawn.append(tuple(entries))


class FakeShortcuts:
    """Stands in for the global shortcuts: keeps what the app asks of them, refuses to hold
    the chords in `refused`, and lets a test press one."""

    made: FakeShortcuts | None = None
    refused: tuple[str, ...] = ()

    def __init__(self, chords: Mapping[Choice, Chord], press: Callable[[Choice], None]) -> None:
        self.chords = dict(chords)
        self.press = press
        self.asked: list[str] = []
        FakeShortcuts.made = self

    def hold(self) -> tuple[str, ...]:
        self.asked.append("hold")
        return tuple(
            f"Couldn't set up the shortcut {self.chords[choice].label} (error -9878)."
            for choice in self.chords
            if choice in self.refused
        )

    def let_go(self) -> None:
        self.asked.append("let go")

    def close(self) -> None:
        self.asked.append("close")


@pytest.fixture(autouse=True)
def nothing_refused() -> None:
    FakeShortcuts.refused = ()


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


def stand_in() -> StandIn:
    assert StandIn.made is not None
    return StandIn.made


def shortcuts() -> FakeShortcuts:
    assert FakeShortcuts.made is not None
    return FakeShortcuts.made


def test_quit_closes_the_reading_and_stops_the_app(tmp_path: Path) -> None:
    log: list[str] = []
    control = paused_reading(tmp_path, log)
    choose_later("listen", 0.1)
    choose_later("quit", 0.3)
    started = time.monotonic()
    run_app(control, StandIn, FakeShortcuts)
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
    run_app(control, StandIn, FakeShortcuts)
    assert log == ["start", "destroy", "output closed"]
    # Ctrl-C reaches Python again, as it did before the app ran.
    with pytest.raises(KeyboardInterrupt):
        os.kill(os.getpid(), signal.SIGINT)
        time.sleep(1)


def test_the_app_holds_the_global_shortcuts_until_it_quits(tmp_path: Path) -> None:
    control = paused_reading(tmp_path, [])
    choose_later("quit", 0.1)
    run_app(control, StandIn, FakeShortcuts)
    assert shortcuts().chords == SHORTCUTS
    assert shortcuts().asked == ["hold", "close"]


def test_a_shortcut_pressed_acts_as_its_item_chosen_does(tmp_path: Path) -> None:
    log: list[str] = []
    control = paused_reading(tmp_path, log)
    later(lambda: shortcuts().press("listen"), 0.1)
    later(lambda: stand_in().choose("quit"), 0.3)
    run_app(control, StandIn, FakeShortcuts)
    assert log == ["start", "destroy", "output closed"]
    # The menu was drawn again after the press, with the reading in it.
    assert any(entries[0] == Line("The Quiet Orchard") for entries in stand_in().drawn)


def test_the_shortcuts_let_go_while_the_menu_is_open(tmp_path: Path) -> None:
    control = paused_reading(tmp_path, [])
    later(lambda: stand_in().menu_open(True), 0.1)
    later(lambda: stand_in().menu_open(False), 0.2)
    choose_later("quit", 0.3)
    run_app(control, StandIn, FakeShortcuts)
    assert shortcuts().asked == ["hold", "let go", "hold", "close"]


def test_a_shortcut_that_cannot_be_held_is_the_menu_s_message(tmp_path: Path) -> None:
    FakeShortcuts.refused = ("listen",)
    control = paused_reading(tmp_path, [])
    choose_later("quit", 0.1)
    run_app(control, StandIn, FakeShortcuts)
    assert Line("Couldn't set up the shortcut ⌃⌥L (error -9878).") in stand_in().drawn[0]
