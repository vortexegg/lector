# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
"""Runs readings on AppKit's main run loop, a tick every 40 ms.

A reading closes what it opened in the tick it ends, so the loop can go on running for
the next one; `read` stops the loop after its one reading.

AppKit's usual way out, `terminate:`, ends the process with C `exit()`, which skips every
Python `finally` block, so the loop is stopped with `stop:` instead and `run` returns.
Ctrl-C reaches the reading through a Python signal handler, which runs inside the next
tick.
"""

import signal
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager, ExitStack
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
from lector.core.session import Command, Reading, ReadingSettings, Sentence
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
    reading = OpenReading(
        page, synth, sentences, settings, open_output=open_output, after_tick=after_tick
    )
    ended = run(reading)
    if reading.error is not None:
        raise reading.error
    return ended


class OpenReading:
    """One reading with its engine and audio output open, moved on by `tick` on the main
    run loop. In the tick that ends it, it closes what it opened: the page (unless it has
    gone), then the audio output, which drains, then the engine, which waits for the
    sentence it is making, unless the app is quitting. The synth isn't the reading's: it
    outlives the reading, so the next one starts without loading Kokoro again."""

    def __init__(
        self,
        page: Page,
        synth: Synth,
        sentences: Sequence[Sentence],
        settings: ReadingSettings,
        *,
        open_output: Callable[[Player], AbstractContextManager[None]] = output,
        after_tick: Callable[[Reading], None] | None = None,
    ) -> None:
        self._page = page
        self.ended: Ended | None = None
        self.error: Exception | None = None
        player = Player()
        # What opens is closed again if anything after it fails.
        with ExitStack() as opened:
            # Kokoro is given each sentence as it is spoken; the page highlights its own text.
            texts = [spoken(s).text for s in sentences]
            engine = opened.enter_context(Engine(synth, texts))
            opened.enter_context(open_output(player))
            self._engine = engine
            self._reader = Reader(page, engine, player, tuple(sentences), settings, after_tick)
            self._opened = opened.pop_all()

    @property
    def reading(self) -> Reading:
        """Where the reading stands, as its last tick left it."""
        return self._reader.reading

    def give(self, command: Command) -> None:
        """Take a command from the app at the next tick."""
        self._reader.give(command)

    def interrupt(self) -> None:
        """End the reading at the next tick. Safe to call from a signal handler."""
        self._reader.interrupt()

    def abandon(self) -> None:
        """Don't wait for the sentence being made when the reading closes, as the app quits."""
        self._engine.abandon()

    def tick(self) -> None:
        """Move the reading on, and close it in the tick it ends. This never raises, as a
        run-loop timer mustn't: an error from the reading, or from leaving the page, is kept
        as `error` for the caller."""
        if self.ended is not None:
            return
        self._reader.tick()
        ended = self._reader.ended
        if ended is None:
            return
        self.error = self._reader.error
        try:
            with self._opened:
                if ended.reason != "gone":
                    self._page.destroy()
        except Exception as error:
            self.error = error
        self.ended = ended


def run(reading: OpenReading) -> Ended:
    """Tick the reading on the main run loop until it ends and has closed. Ctrl-C ends it."""
    app = NSApplication.sharedApplication()
    # No Dock icon and no menu bar of its own.
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)

    def tick() -> None:
        reading.tick()
        if reading.ended is not None:
            timer.invalidate()
            stop_app(app)

    timer = repeat(tick, TICK_S)
    interrupt = signal.signal(signal.SIGINT, lambda *_: reading.interrupt())
    try:
        app.run()
    finally:
        timer.invalidate()
        signal.signal(signal.SIGINT, interrupt)
    assert reading.ended is not None
    return reading.ended


def repeat(call: Callable[[], None], interval_s: float) -> Any:
    """Call every `interval_s` on the main run loop until the timer returned is invalidated.
    The timer is in the common modes, so it keeps firing while a menu is open."""
    timer = NSTimer.timerWithTimeInterval_repeats_block_(interval_s, True, lambda _: call())
    NSRunLoop.mainRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)
    return timer


def stop_app(app: Any) -> None:
    """Make `app.run()` return. `stop:` takes effect only once the app handles another
    event, so post one."""
    app.stop_(None)
    event = NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(  # noqa: E501
        NSEventTypeApplicationDefined, NSPoint(0, 0), 0, 0.0, 0, None, 0, 0, 0
    )
    app.postEvent_atStart_(event, True)
