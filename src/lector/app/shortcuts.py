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
# A key code is the key's place on a US keyboard, whatever the layout types there.
KEY_CODES = {"l": 0x25, "p": 0x23, "s": 0x01, "]": 0x1E, "[": 0x21}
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
                KEY_CODES[chord.key],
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
