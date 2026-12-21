"""Which ⌃⌥ chords does an open menu take as key equivalents? Run by the owner:

    uv run python prototypes/hotkey/menu_keys.py

It puts "Probe" in the menu bar. Its menu has one item per chord, each a key equivalent
of ⌃⌥ and a letter: L (which works in Lector's menu), P (which doesn't), and N, K, J, R and
U to see which other letters behave like P. Open the menu, press a chord, and see whether
the line printed here says the item was chosen, and whether the highlight in the menu moved
instead. No hot keys are registered, so only the menu's own key handling is at work, as in
Lector's menu with its hot keys let go. `--check` builds the menu and quits after 2 s with
no menu bar item.
"""

import signal
import sys
import time
from typing import Any

from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSEventModifierFlagControl,
    NSEventModifierFlagOption,
    NSMenu,
    NSMenuItem,
    NSStatusBar,
    NSVariableStatusItemLength,
)
from Foundation import NSObject, NSRunLoop, NSRunLoopCommonModes, NSTimer
from PyObjCTools import MachSignals

from lector.app.host import stop_app

LETTERS = "lpnkjru"
started = time.monotonic()


class Target(NSObject):
    def chosen_(self, item: Any) -> None:
        letter = item.representedObject().upper()
        print(f"{time.monotonic() - started:7.1f} s  chosen: ⌃⌥{letter}", flush=True)

    def quit_(self, _sender: Any) -> None:
        stop_app(app)

    def menuWillOpen_(self, _menu: Any) -> None:
        print(f"{time.monotonic() - started:7.1f} s  menu opened", flush=True)

    def menuDidClose_(self, _menu: Any) -> None:
        print(f"{time.monotonic() - started:7.1f} s  menu closed", flush=True)


app = NSApplication.sharedApplication()


def main() -> int:
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    target = Target.alloc().init()
    menu = NSMenu.alloc().init()
    menu.setDelegate_(target)
    for letter in LETTERS:
        title = f"Item {letter.upper()}"
        item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, "chosen:", letter)
        item.setKeyEquivalentModifierMask_(NSEventModifierFlagControl | NSEventModifierFlagOption)
        item.setRepresentedObject_(letter)
        item.setTarget_(target)
        menu.addItem_(item)
    menu.addItem_(NSMenuItem.separatorItem())
    quit_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Quit probe", "quit:", "")
    quit_item.setTarget_(target)
    menu.addItem_(quit_item)
    if "--check" in sys.argv:
        timer = NSTimer.timerWithTimeInterval_repeats_block_(2.0, False, lambda _: stop_app(app))
        NSRunLoop.mainRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)
    else:
        status = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        status.button().setTitle_("Probe")
        status.setMenu_(menu)
        print("Probe is in the menu bar. Quit from its menu or with Ctrl-C.", flush=True)
    MachSignals.signal(signal.SIGINT, lambda _: stop_app(app))
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
