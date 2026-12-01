# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
"""Runs a reading on AppKit's main run loop, a tick every 40 ms.

AppKit's usual way out, `terminate:`, ends the process with C `exit()`, which skips every
Python `finally` block, so the loop is stopped with `stop:` instead and `run` returns.
Ctrl-C reaches the reading through a Python signal handler, which runs inside the next
tick.
"""

import signal
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from typing import Any

from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSEvent,
    NSEventTypeApplicationDefined,
)
from Foundation import NSPoint, NSRunLoop, NSRunLoopCommonModes, NSTimer

from lector.app.reader import Ended, Page, Reader
from lector.core.engine import Engine, Synth
from lector.core.player import Player, output
from lector.core.session import Reading, ReadingSettings, Sentence
from lector.core.spoken import spoken

TICK_S = 0.040


def read(
    page: Page,
    synth: Synth,
    sentences: Sequence[Sentence],
    settings: ReadingSettings,
    *,
    open_output: Callable[[Player], AbstractContextManager[None]] = output,
    after_tick: Callable[[Reading], None] | None = None,
) -> Ended:
    """Read the sentences aloud until the reading ends, then leave the page as it was. An
    error the reading didn't expect is raised once the page, the audio output and the
    engine are closed. `after_tick` is given the reading after every tick."""
    player = Player()
    # Kokoro is given each sentence as it is spoken; the page keeps highlighting its own text.
    with Engine(synth, [spoken(s).text for s in sentences]) as engine, open_output(player):
        reader = Reader(page, engine, player, tuple(sentences), settings, after_tick)
        ended = run(reader)
        if ended.reason != "gone":
            page.destroy()
    if reader.error is not None:
        raise reader.error
    return ended


def run(reader: Reader) -> Ended:
    """Tick the reader on the main run loop until its reading ends. Ctrl-C ends it."""
    app = NSApplication.sharedApplication()
    # No Dock icon and no menu bar of its own.
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)

    def tick() -> None:
        reader.tick()
        if reader.ended is not None:
            timer.invalidate()
            _stop(app)

    timer = repeat(tick, TICK_S)
    interrupt = signal.signal(signal.SIGINT, lambda *_: reader.interrupt())
    try:
        app.run()
    finally:
        timer.invalidate()
        signal.signal(signal.SIGINT, interrupt)
    assert reader.ended is not None
    return reader.ended


def repeat(call: Callable[[], None], interval_s: float) -> Any:
    """Call every `interval_s` on the main run loop until the timer returned is invalidated.
    The timer is in the common modes, so it keeps firing while a menu is open."""
    timer = NSTimer.timerWithTimeInterval_repeats_block_(interval_s, True, lambda _: call())
    NSRunLoop.mainRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)
    return timer


def _stop(app: Any) -> None:
    """Make `app.run()` return. `stop:` takes effect only once the app handles another
    event, so post one."""
    app.stop_(None)
    event = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(  # noqa: E501
        NSEventTypeApplicationDefined, NSPoint(0, 0), 0, 0.0, 0, None, 0, 0, 0
    )
    app.postEvent_atStart_(event, True)
