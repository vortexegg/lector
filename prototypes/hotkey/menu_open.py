"""Can a shortcut pressed while Lector's own menu is open close the menu and act at once?
Run by the owner:

    uv run python prototypes/hotkey/menu_open.py          # the shortcuts let go while the menu is open
    uv run python prototypes/hotkey/menu_open.py --keep   # held while it is open, as the first spike did

It puts "Spike 2" in the menu bar. Its menu shows ⌃⌥L beside "Listen" and ⌃⌥⌘L beside
"Read front tab instead", as key equivalents. With the menu closed, the two chords are
Carbon hot keys, as in `spike.py`. While the menu is open they are unregistered, so a press
reaches the open menu as an ordinary key press, which AppKit matches to the item showing
that chord, closing the menu as a click would. Every action prints a line saying how it
arrived (shortcut or menu) and whether the menu was open. `--keep` leaves the hot keys
registered while the menu is open, to compare with the first spike's held-back presses.
`--check` registers, builds the menu and quits after 2 s with no menu bar item.
"""

import ctypes
import signal
import sys
import time
from ctypes import CFUNCTYPE, POINTER, Structure, byref, c_int32, c_uint32, c_ulong, c_void_p
from typing import Any

from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSEventModifierFlagCommand,
    NSEventModifierFlagControl,
    NSEventModifierFlagOption,
    NSMenu,
    NSMenuItem,
    NSStatusBar,
    NSVariableStatusItemLength,
    NSWorkspace,
)
from Foundation import NSObject, NSRunLoop, NSRunLoopCommonModes, NSTimer
from PyObjCTools import MachSignals

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from spike import (  # noqa: E402
    CONTROL,
    EVENT_CLASS_KEYBOARD,
    EVENT_HOTKEY_PRESSED,
    KVK_ANSI_L,
    OPTION,
    PARAM_DIRECT_OBJECT,
    SIGNATURE,
    TYPE_HOTKEY_ID,
    EventHotKeyID,
    EventTypeSpec,
    carbon,
    stop,
)

COMMAND = 1 << 8
CHORDS = {
    1: ("listen", KVK_ANSI_L, CONTROL | OPTION, NSEventModifierFlagControl | NSEventModifierFlagOption),
    2: (
        "instead",
        KVK_ANSI_L,
        CONTROL | OPTION | COMMAND,
        NSEventModifierFlagControl | NSEventModifierFlagOption | NSEventModifierFlagCommand,
    ),
}
started = time.monotonic()
menu_open = False
refs: dict[int, c_void_p] = {}


def say(what: str, how: str) -> None:
    front = NSWorkspace.sharedWorkspace().frontmostApplication()
    print(
        f"{time.monotonic() - started:7.1f} s  {what:8}  by {how:8}"
        f"  menu open: {'yes' if menu_open else 'no '}"
        f"  front: {front.localizedName() if front else '?'}",
        flush=True,
    )


def on_hotkey(_call: Any, event: Any, _data: Any) -> int:
    hotkey = EventHotKeyID()
    carbon.GetEventParameter(
        event, PARAM_DIRECT_OBJECT, TYPE_HOTKEY_ID, None, ctypes.sizeof(hotkey), None, byref(hotkey)
    )
    say(CHORDS[hotkey.id][0] if hotkey.id in CHORDS else f"id {hotkey.id}", "shortcut")
    return 0


handler = CFUNCTYPE(c_int32, c_void_p, c_void_p, c_void_p)(on_hotkey)


def register_all() -> None:
    for number, (name, key, modifiers, _) in CHORDS.items():
        if number in refs:
            continue
        ref = c_void_p()
        status = carbon.RegisterEventHotKey(
            key, modifiers, EventHotKeyID(SIGNATURE, number), carbon.GetEventDispatcherTarget(), 0, byref(ref)
        )
        if status == 0:
            refs[number] = ref
        else:
            print(f"Register {name}: {status}", flush=True)


def unregister_all() -> None:
    for number in list(refs):
        carbon.UnregisterEventHotKey(refs.pop(number))


class Target(NSObject):
    def chosen_(self, item: Any) -> None:
        say(item.representedObject(), "menu")

    def quit_(self, _sender: Any) -> None:
        stop()

    def menuWillOpen_(self, _menu: Any) -> None:
        global menu_open
        menu_open = True
        if not self.keep:
            unregister_all()

    def menuDidClose_(self, _menu: Any) -> None:
        global menu_open
        menu_open = False
        register_all()


def main() -> int:
    check = "--check" in sys.argv
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    spec = EventTypeSpec(EVENT_CLASS_KEYBOARD, EVENT_HOTKEY_PRESSED)
    carbon.InstallEventHandler(carbon.GetEventDispatcherTarget(), handler, 1, byref(spec), None, byref(c_void_p()))
    register_all()
    print(f"Registered: {sorted(CHORDS[n][0] for n in refs)}", flush=True)

    target = Target.alloc().init()
    target.keep = "--keep" in sys.argv
    menu = NSMenu.alloc().init()
    menu.setDelegate_(target)
    for title, number in (("Listen", 1), ("Read front tab instead", 2)):
        name, _, _, mask = CHORDS[number]
        item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, "chosen:", "l")
        item.setKeyEquivalentModifierMask_(mask)
        item.setRepresentedObject_(name)
        item.setTarget_(target)
        menu.addItem_(item)
    menu.addItem_(NSMenuItem.separatorItem())
    quit_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Quit spike", "quit:", "")
    quit_item.setTarget_(target)
    menu.addItem_(quit_item)

    if check:
        timer = NSTimer.timerWithTimeInterval_repeats_block_(2.0, False, lambda _: stop())
        NSRunLoop.mainRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)
    else:
        item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        item.button().setTitle_("Spike 2")
        item.setMenu_(menu)
        mode = "held while the menu is open (--keep)" if target.keep else "let go while the menu is open"
        print(f"Shortcuts {mode}. Quit from the 'Spike 2' menu or with Ctrl-C.", flush=True)
    MachSignals.signal(signal.SIGINT, lambda _: stop())
    app.run()
    unregister_all()
    return 0


if __name__ == "__main__":
    sys.exit(main())
