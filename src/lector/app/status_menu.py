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
    NSEventModifierFlagCommand,
    NSEventModifierFlagControl,
    NSEventModifierFlagOption,
    NSEventModifierFlagShift,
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
from lector.app.menu import Choice, Chord, Entry, Item, Line, Modifier, Separator, menu

# The status item's icon, an SF Symbol, until Lector has an icon of its own.
ICON = "speaker.wave.2"
QUIT_SIGNALS = (signal.SIGINT, signal.SIGTERM)
_MODIFIER_FLAGS: dict[Modifier, int] = {
    "control": NSEventModifierFlagControl,
    "option": NSEventModifierFlagOption,
    "shift": NSEventModifierFlagShift,
    "command": NSEventModifierFlagCommand,
}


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
            case Item(title, choice, enabled, chord):
                _set_title(item, title)
                item.setRepresentedObject_(choice)
                item.setEnabled_(enabled)
                _set_chord(item, chord)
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


def _set_chord(item: Any, chord: Chord | None) -> None:
    """Show the chord beside the item, as its key equivalent: an open menu given the chord
    chooses the item, as a click would."""
    key = chord.key if chord is not None else ""
    flags = sum(_MODIFIER_FLAGS[modifier] for modifier in chord.modifiers) if chord else 0
    if item.keyEquivalent() != key:
        item.setKeyEquivalent_(key)
    if item.keyEquivalentModifierMask() != flags:
        item.setKeyEquivalentModifierMask_(flags)
