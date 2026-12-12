"""Can Lector catch ⌃⌥L and ⌃⌥⇧L system-wide, with no Accessibility or Input Monitoring
permission? Run by the owner:

    uv run python prototypes/hotkey/spike.py

It registers both shortcuts with Carbon's `RegisterEventHotKey`, called through ctypes
(PyObjC has no wrapper for it), puts a "Lector spike" item in the menu bar, and prints a
line for every press: which shortcut, which app was in front, and whether a menu was open.
Quit from its menu or with Ctrl-C. `--check` registers, reports and quits after 2 s with
no menu bar item, for the agent's own run.

Also reports what Carbon answers for a shortcut already taken (the same one twice) and for
⌥L alone, which macOS 15 is reported to refuse.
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
    NSEvent,
    NSEventTypeApplicationDefined,
    NSMenu,
    NSMenuItem,
    NSStatusBar,
    NSVariableStatusItemLength,
    NSWorkspace,
)
from Foundation import NSObject, NSPoint, NSRunLoop, NSRunLoopCommonModes, NSTimer

carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")


def fourcc(text: str) -> int:
    return int.from_bytes(text.encode("ascii"), "big")


# From Carbon's headers (Events.h for the key and modifiers; CarbonEvents.h for the rest).
KVK_ANSI_L = 0x25
SHIFT, OPTION, CONTROL = 1 << 9, 1 << 11, 1 << 12
EVENT_CLASS_KEYBOARD = fourcc("keyb")
EVENT_HOTKEY_PRESSED = 5
PARAM_DIRECT_OBJECT = fourcc("----")
TYPE_HOTKEY_ID = fourcc("hkid")
SIGNATURE = fourcc("LcTr")


class EventTypeSpec(Structure):
    _fields_ = [("eventClass", c_uint32), ("eventKind", c_uint32)]


class EventHotKeyID(Structure):
    _fields_ = [("signature", c_uint32), ("id", c_uint32)]


HANDLER = CFUNCTYPE(c_int32, c_void_p, c_void_p, c_void_p)
carbon.GetEventDispatcherTarget.restype = c_void_p
carbon.InstallEventHandler.argtypes = [c_void_p, HANDLER, c_ulong, POINTER(EventTypeSpec), c_void_p, POINTER(c_void_p)]
carbon.InstallEventHandler.restype = c_int32
carbon.RegisterEventHotKey.argtypes = [c_uint32, c_uint32, EventHotKeyID, c_void_p, c_uint32, POINTER(c_void_p)]
carbon.RegisterEventHotKey.restype = c_int32
carbon.UnregisterEventHotKey.argtypes = [c_void_p]
carbon.UnregisterEventHotKey.restype = c_int32
carbon.GetEventParameter.argtypes = [
    c_void_p, c_uint32, c_uint32, POINTER(c_uint32), c_ulong, POINTER(c_ulong), c_void_p,
]
carbon.GetEventParameter.restype = c_int32

LOG = __import__("pathlib").Path(__file__).parent / "presses.log"
NAMES = {1:"⌃⌥L  (Listen)", 2: "⌃⌥⇧L (Read this tab instead)"}
started = time.monotonic()
presses = 0


def on_hotkey(_call: Any, event: Any, _data: Any) -> int:
    global presses
    hotkey = EventHotKeyID()
    status = carbon.GetEventParameter(
        event, PARAM_DIRECT_OBJECT, TYPE_HOTKEY_ID, None, ctypes.sizeof(hotkey), None, byref(hotkey)
    )
    front = NSWorkspace.sharedWorkspace().frontmostApplication()
    mode = NSRunLoop.currentRunLoop().currentMode()
    presses += 1
    line = (
        f"{time.monotonic() - started:7.1f} s  {NAMES.get(hotkey.id, f'id {hotkey.id}')}"
        f"  front: {front.localizedName() if front else '?'}"
        f"  menu open: {'yes' if mode == 'NSEventTrackingRunLoopMode' else 'no'}"
        f"{'' if status == 0 else f'  (GetEventParameter {status})'}"
    )
    print(line, flush=True)
    with LOG.open("a") as log:
        log.write(line + "\n")
    if counter is not None:
        counter.setTitle_(f"Presses: {presses}")
    return 0


handler = HANDLER(on_hotkey)  # kept alive for the process's life
counter: Any = None


def register(key: int, modifiers: int, number: int) -> tuple[int, c_void_p]:
    ref = c_void_p()
    status = carbon.RegisterEventHotKey(
        key, modifiers, EventHotKeyID(SIGNATURE, number), carbon.GetEventDispatcherTarget(), 0, byref(ref)
    )
    return status, ref


class Quitter(NSObject):
    def quit_(self, _sender: Any) -> None:
        stop()


def stop() -> None:
    app = NSApplication.sharedApplication()
    app.stop_(None)
    event = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(  # noqa: E501
        NSEventTypeApplicationDefined, NSPoint(0, 0), 0, 0.0, 0, None, 0, 0, 0
    )
    app.postEvent_atStart_(event, True)


def main() -> int:
    global counter
    check = "--check" in sys.argv
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)

    spec = EventTypeSpec(EVENT_CLASS_KEYBOARD, EVENT_HOTKEY_PRESSED)
    handler_ref = c_void_p()
    status = carbon.InstallEventHandler(
        carbon.GetEventDispatcherTarget(), handler, 1, byref(spec), None, byref(handler_ref)
    )
    print(f"InstallEventHandler: {status}")
    listen = register(KVK_ANSI_L, CONTROL | OPTION, 1)
    instead = register(KVK_ANSI_L, CONTROL | OPTION | SHIFT, 2)
    print(f"Register ⌃⌥L: {listen[0]}   Register ⌃⌥⇧L: {instead[0]}   (0 means registered)")
    again = register(KVK_ANSI_L, CONTROL | OPTION, 3)
    print(f"Register ⌃⌥L a second time: {again[0]}   (expected: taken, -9878)")
    option_only = register(KVK_ANSI_L, OPTION, 4)
    print(f"Register ⌥L alone: {option_only[0]}   (macOS 15 is reported to refuse Option-only)")
    for status, ref in (again, option_only):
        if status == 0:
            carbon.UnregisterEventHotKey(ref)

    quitter = Quitter.alloc().init()
    if not check:
        item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        item.button().setTitle_("Lector spike")
        menu = NSMenu.alloc().init()
        counter = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Presses: 0", None, "")
        menu.addItem_(counter)
        quit_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Quit spike", "quit:", "")
        quit_item.setTarget_(quitter)
        menu.addItem_(quit_item)
        item.setMenu_(menu)
        print("Press ⌃⌥L and ⌃⌥⇧L with different apps in front, and with this spike's menu open.")
        print("Quit from the 'Lector spike' menu or with Ctrl-C.", flush=True)
    else:
        timer = NSTimer.timerWithTimeInterval_repeats_block_(2.0, False, lambda _: stop())
        NSRunLoop.mainRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)

    # Ctrl-C is seen by a timer, since a Python signal handler only runs between bytecodes.
    signal.signal(signal.SIGINT, lambda *_: stop())
    wake = NSTimer.timerWithTimeInterval_repeats_block_(0.2, True, lambda _: None)
    NSRunLoop.mainRunLoop().addTimer_forMode_(wake, NSRunLoopCommonModes)
    app.run()
    for status, ref in (listen, instead):
        if status == 0:
            print(f"UnregisterEventHotKey: {carbon.UnregisterEventHotKey(ref)}")
    print(f"{presses} presses seen.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
