# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
import os
import signal
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from AppKit import NSEventTrackingRunLoopMode
from fakes import FakePage, fake_output
from Foundation import NSDate, NSRunLoop

from lector.app.host import OpenReading, read, repeat
from lector.app.reader import Ended
from lector.core.engine import FakeSynth
from lector.core.session import NextSentence, ReadingSettings, StopReading
from lector.safari.contract import parse_init

INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
ARTICLE = parse_init(INIT_ANSWER.read_text(encoding="utf-8")).sentences
SETTINGS = ReadingSettings("af_heart", 1.0)


@pytest.fixture(autouse=True)
def watchdog() -> Iterator[None]:
    """Interrupt a reading that never ends, so its test fails instead of hanging."""
    timer = threading.Timer(10, os.kill, (os.getpid(), signal.SIGINT))
    timer.start()
    yield
    timer.cancel()


def tick_to_its_end(reading: OpenReading) -> Ended:
    deadline = time.monotonic() + 5
    while reading.ended is None:
        assert time.monotonic() < deadline, "the reading never ended"
        reading.tick()
        time.sleep(0.002)
    return reading.ended


def test_a_reading_closes_what_it_opened_in_the_tick_it_ends() -> None:
    log: list[str] = []
    reading = OpenReading(
        FakePage(log), FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log)
    )
    reading.give(StopReading())
    assert log == []
    reading.tick()
    assert reading.ended == Ended("stopped")
    assert log == ["destroy", "output closed"]


def test_the_reading_is_where_its_last_tick_left_it() -> None:
    log: list[str] = []
    reading = OpenReading(
        FakePage(log), FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log)
    )
    assert reading.reading.current == 0
    reading.give(NextSentence())
    reading.tick()
    assert reading.reading.current == 1
    reading.give(StopReading())
    reading.tick()
    assert reading.ended == Ended("stopped")


def test_one_synth_reads_one_reading_after_another() -> None:
    log: list[str] = []
    synth = FakeSynth()
    for _ in range(2):
        reading = OpenReading(FakePage(log), synth, ARTICLE, SETTINGS, open_output=fake_output(log))
        assert tick_to_its_end(reading) == Ended("finished")
    assert log == ["destroy", "output closed"] * 2
    assert len(synth.calls) == 2 * len(ARTICLE)


def test_a_page_that_cannot_be_left_is_kept_as_the_error_and_the_rest_still_closes() -> None:
    log: list[str] = []
    page = FakePage(log)
    page.destroy_failure = RuntimeError("Safari stopped answering")
    reading = OpenReading(page, FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log))
    reading.give(StopReading())
    # An exception out of a tick would stop the run loop's timer for good, without a word.
    reading.tick()
    assert reading.ended == Ended("stopped")
    assert str(reading.error) == "Safari stopped answering"
    assert log == ["destroy", "output closed"]


def test_a_reading_runs_on_the_run_loop_to_its_end_and_leaves_the_page() -> None:
    log: list[str] = []
    page = FakePage(log)
    ended = read(page, FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log))
    assert ended == Ended("finished")
    assert list(dict.fromkeys(page.highlighted)) == list(range(len(ARTICLE)))
    assert log == ["destroy", "output closed"]


def test_kokoro_is_given_each_sentence_as_it_is_spoken() -> None:
    """The contract example's footnote marker isn't spoken, and its two boxes meet at a pause."""
    log: list[str] = []
    synth = FakeSynth()
    read(FakePage(log), synth, ARTICLE, SETTINGS, open_output=fake_output(log))
    said = [text for text, _, _ in synth.calls]
    assert said[-2:] == [
        "The first harvest filled a single crate. The second filled nine.",
        "40, trees still bear fruit.",
    ]
    assert said[:-2] == [sentence.text for sentence in ARTICLE[:-2]]


def test_ctrl_c_ends_the_reading_and_closes_everything() -> None:
    log: list[str] = []
    page = FakePage(log)
    page.press({"cmd": "toggle"})  # paused, so only Ctrl-C can end it
    threading.Timer(0.3, os.kill, (os.getpid(), signal.SIGINT)).start()
    ended = read(page, FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log))
    assert ended == Ended("interrupted")
    assert log == ["destroy", "output closed"]
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler


def test_a_page_that_has_gone_is_not_destroyed() -> None:
    log: list[str] = []
    page = FakePage(log)
    page.gone = True
    ended = read(page, FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log))
    assert ended == Ended("gone")
    assert log == ["output closed"]


def test_an_unexpected_error_is_raised_once_everything_is_closed() -> None:
    log: list[str] = []
    page = FakePage(log)
    page.failure = RuntimeError("the page broke")
    with pytest.raises(RuntimeError, match="the page broke"):
        read(page, FakeSynth(), ARTICLE, SETTINGS, open_output=fake_output(log))
    assert log == ["destroy", "output closed"]


def test_a_repeating_timer_keeps_firing_while_a_menu_is_open() -> None:
    fired: list[float] = []
    timer = repeat(lambda: fired.append(time.monotonic()), 0.01)
    try:
        # While a menu is open, the main run loop runs in the event-tracking mode.
        until = time.monotonic() + 0.2
        while time.monotonic() < until:
            NSRunLoop.mainRunLoop().runMode_beforeDate_(
                NSEventTrackingRunLoopMode, NSDate.dateWithTimeIntervalSinceNow_(0.05)
            )
    finally:
        timer.invalidate()
    assert len(fired) >= 10


def test_the_caller_sees_every_sentence_after_a_tick() -> None:
    log: list[str] = []
    seen: list[int] = []
    read(
        FakePage(log),
        FakeSynth(),
        ARTICLE,
        SETTINGS,
        open_output=fake_output(log),
        after_tick=lambda reading: seen.append(reading.current),
    )
    assert list(dict.fromkeys(seen)) == list(range(len(ARTICLE)))
