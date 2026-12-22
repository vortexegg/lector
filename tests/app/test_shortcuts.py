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
    KEY_CODES,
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
    assert pressed == ["pause", "read"]


def test_every_shortcut_s_key_has_its_key_code() -> None:
    # Carbon's codes for the keys' places on a US keyboard, from Events.h.
    keys = {chord.key: KEY_CODES[chord.key] for chord in SHORTCUTS.values()}
    assert keys == {"l": 0x25, "r": 0x0F, "s": 0x01, "]": 0x1E, "[": 0x21}


def test_a_press_of_a_hot_key_that_is_not_lector_s_is_left_alone() -> None:
    pressed: list[Choice] = []
    with Shortcuts(SHORTCUTS, pressed.append):
        assert press(1, signature=fourcc("Othr")) == EVENT_NOT_HANDLED
        assert press(len(SHORTCUTS) + 1) == EVENT_NOT_HANDLED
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
    with Shortcuts({"read": UNUSED}, lambda _: None) as first:
        assert first.hold() == ()
        # Holding again what is held already registers nothing more.
        assert first.hold() == ()
        with Shortcuts({"read": UNUSED}, lambda _: None) as second:
            assert second.hold() == ("Couldn't set up the shortcut ⌃⌥⇧⌘L (error -9878).",)


def test_a_chord_let_go_can_be_held_again() -> None:
    with Shortcuts({"read": UNUSED}, lambda _: None) as first:
        assert first.hold() == ()
        first.let_go()
        with Shortcuts({"read": UNUSED}, lambda _: None) as second:
            assert second.hold() == ()
        assert first.hold() == ()
