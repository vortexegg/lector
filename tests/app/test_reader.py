import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import numpy as np
import pytest
from fakes import FakePage

from lector.app.reader import Ended, Reader, ending
from lector.core.engine import Engine, FakeSynth, Speech, Synth
from lector.core.player import BLOCK_FRAMES, Player
from lector.core.session import (
    PauseReading,
    Reading,
    ReadingSettings,
    Rendition,
    Sentence,
    StopReading,
)

# 21 words each, so 2.1 s of fake speech: past the 1.5 s after which going back restarts.
SENTENCES = tuple(Sentence(f"Sentence {i} {'word ' * 19}end.", i // 2) for i in range(6))


def rendition(index: int) -> Rendition:
    return Rendition(index, "af_heart", 1.0)


@contextmanager
def reading(
    page: FakePage,
    synth: Synth | None = None,
    after_tick: Callable[[Reading], None] | None = None,
) -> Iterator[tuple[Reader, Player, Engine]]:
    player = Player()
    with Engine(synth or FakeSynth(), [s.text for s in SENTENCES]) as engine:
        settings = ReadingSettings("af_heart", 1.0)
        reader = Reader(page, engine, player, SENTENCES, settings, after_tick)
        yield reader, player, engine


def block(player: Player) -> None:
    """One block of the audio device's callback."""
    player.callback(np.zeros((BLOCK_FRAMES, 1), np.float32), BLOCK_FRAMES, None, None)


def play_out(player: Player) -> None:
    """Hand the device all of the sentence loaded."""
    while player.finished is None:
        block(player)


def tick_until(reader: Reader, done: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5
    while not done():
        assert time.monotonic() < deadline, "the reader never got there"
        reader.tick()
        time.sleep(0.002)


def made(engine: Engine, wanted: Rendition) -> Speech:
    deadline = time.monotonic() + 5
    while (speech := engine.get(wanted)) is None:
        assert time.monotonic() < deadline, f"{wanted} was never made"
        time.sleep(0.002)
    return speech


class HeldSynth(FakeSynth):
    """Makes every sentence at once except one, which waits until the test releases it."""

    def __init__(self, held: str) -> None:
        super().__init__()
        self.held = held
        self.release = threading.Event()

    def synthesize(self, text: str, voice: str, speed: float) -> Speech:
        if text == self.held:
            self.release.wait(timeout=5)
        return super().synthesize(text, voice, speed)


def test_a_reading_plays_every_sentence_to_the_end() -> None:
    page = FakePage()
    with reading(page) as (reader, player, _):
        deadline = time.monotonic() + 10
        while reader.ended is None:
            assert time.monotonic() < deadline, "the reading never ended"
            reader.tick()
            if reader.reading.loaded is not None:
                play_out(player)
            time.sleep(0.002)
    assert reader.ended == Ended("finished")
    assert list(dict.fromkeys(page.highlighted)) == list(range(len(SENTENCES)))


def test_a_key_reaches_the_session_and_the_player() -> None:
    page = FakePage()
    with reading(page) as (reader, player, _):
        tick_until(reader, lambda: reader.reading.loaded is not None)
        page.press({"cmd": "toggle"})
        reader.tick()
        assert reader.reading.status == "paused"
        block(player)
        assert player.position_s == 0.0


def test_a_command_the_app_gives_is_taken_at_the_next_tick() -> None:
    with reading(FakePage()) as (reader, _, _):
        tick_until(reader, lambda: reader.reading.loaded is not None)
        reader.give(PauseReading())
        assert reader.reading.status == "playing"
        reader.tick()
        assert reader.reading.status == "paused"


def test_the_page_s_commands_are_taken_before_the_app_s() -> None:
    page = FakePage()
    with reading(page) as (reader, _, _):
        tick_until(reader, lambda: reader.reading.loaded is not None)
        page.press({"cmd": "toggle"})
        reader.give(PauseReading())
        reader.tick()
        # Toggle then pause leaves it paused; pause then toggle would have it playing.
        assert reader.reading.status == "paused"


def test_stop_reading_ends_the_reading_as_stopped_and_silences_it() -> None:
    with reading(FakePage()) as (reader, player, _):
        tick_until(reader, lambda: reader.reading.loaded is not None)
        block(player)
        reader.give(StopReading())
        reader.tick()
        assert reader.ended == Ended("stopped")
        assert player.position_s == 0.0


def test_the_next_sentence_starts_in_the_tick_the_last_one_finishes() -> None:
    with reading(FakePage()) as (reader, player, engine):
        tick_until(reader, lambda: reader.reading.loaded == rendition(0))
        made(engine, rendition(1))
        play_out(player)
        reader.tick()
        assert reader.reading.loaded == rendition(1)


def test_next_as_a_sentence_finishes_goes_to_the_sentence_after_it() -> None:
    # The sentence is still being heard when its last audio reaches the device, so the key
    # means the sentence after it, not the one after that.
    page = FakePage()
    with reading(page) as (reader, player, engine):
        tick_until(reader, lambda: reader.reading.loaded == rendition(0))
        made(engine, rendition(1))
        play_out(player)
        page.press({"cmd": "next"})
        reader.tick()
        assert reader.reading.current == 1


def test_previous_as_a_long_sentence_finishes_restarts_it() -> None:
    page = FakePage()
    with reading(page) as (reader, player, engine):
        tick_until(reader, lambda: reader.reading.loaded == rendition(0))
        play_out(player)
        tick_until(reader, lambda: reader.reading.loaded == rendition(1))
        made(engine, rendition(2))
        play_out(player)
        page.press({"cmd": "prev"})
        reader.tick()
        assert reader.reading.loaded == rendition(1)


def test_previous_while_the_next_sentence_is_made_goes_back_to_the_one_before() -> None:
    # The player still holds the finished sentence's audio, and its position is no guide to
    # where the reading is.
    synth = HeldSynth(SENTENCES[2].text)
    page = FakePage()
    with reading(page, synth) as (reader, player, _):
        tick_until(reader, lambda: reader.reading.loaded == rendition(0))
        play_out(player)
        tick_until(reader, lambda: reader.reading.loaded == rendition(1))
        play_out(player)
        reader.tick()
        assert (reader.reading.current, reader.reading.loaded) == (2, None)
        page.press({"cmd": "prev"})
        reader.tick()
        assert reader.reading.current == 1
        synth.release.set()


def test_a_page_that_has_gone_ends_the_reading_and_silences_it() -> None:
    page = FakePage()
    with reading(page) as (reader, player, _):
        tick_until(reader, lambda: reader.reading.loaded is not None)
        block(player)
        page.gone = True
        reader.tick()
        assert reader.ended == Ended("gone")
        assert player.position_s == 0.0


def test_an_interrupt_ends_the_reading_at_the_next_tick_and_ticks_stop() -> None:
    page = FakePage()
    with reading(page) as (reader, _, _):
        reader.tick()
        reader.interrupt()
        assert reader.ended is None
        reader.tick()
        assert reader.ended == Ended("interrupted")
        reader.tick()
        assert len(page.highlighted) == 1


class FailingSynth:
    def synthesize(self, text: str, voice: str, speed: float) -> Speech:
        raise ValueError("no such voice")


def test_a_malformed_command_ends_the_reading_with_its_message() -> None:
    page = FakePage()
    with reading(page) as (reader, _, _):
        page.press({"cmd": "fly"})
        reader.tick()
    assert reader.ended == Ended("failed", "not a command: {'cmd': 'fly'}")
    assert reader.error is None


def test_a_synth_failure_ends_the_reading_with_its_cause() -> None:
    with reading(FakePage(), FailingSynth()) as (reader, _, _):
        tick_until(reader, lambda: reader.ended is not None)
    message = "synthesizing sentence 0 in af_heart at 1.0× failed: no such voice"
    assert reader.ended == Ended("failed", message)


def test_an_audio_failure_ends_the_reading_with_its_cause() -> None:
    with reading(FakePage()) as (reader, player, _):
        tick_until(reader, lambda: reader.reading.loaded is not None)
        # A buffer of the wrong shape makes the callback fail, as a broken device might.
        player.callback(np.zeros(BLOCK_FRAMES, np.float32), BLOCK_FRAMES, None, None)
        reader.tick()
    message = (
        "the audio callback failed: too many indices for array:"
        " array is 1-dimensional, but 2 were indexed"
    )
    assert reader.ended == Ended("failed", message)


def test_an_unexpected_error_ends_the_reading_and_is_kept_for_the_caller() -> None:
    page = FakePage()
    page.failure = RuntimeError("the page broke")
    with reading(page) as (reader, _, _):
        reader.tick()
    assert reader.ended == Ended("failed", "the page broke")
    assert reader.error is page.failure


def test_the_caller_sees_the_reading_after_each_tick() -> None:
    page = FakePage()
    seen: list[int] = []
    with reading(page, after_tick=lambda reading: seen.append(reading.current)) as (reader, _, _):
        page.press({"cmd": "next"})
        reader.tick()
        page.gone = True
        reader.tick()
    assert seen == [1, 1]


def test_an_error_after_a_tick_ends_the_reading_and_is_kept_for_the_caller() -> None:
    failure = BrokenPipeError("the terminal has gone")

    def broken(_: Reading) -> None:
        raise failure

    with reading(FakePage(), after_tick=broken) as (reader, _, _):
        reader.tick()
    assert reader.ended == Ended("failed", "the terminal has gone")
    assert reader.error is failure


@pytest.mark.parametrize(
    ("ended", "said"),
    [
        (Ended("finished"), "Finished."),
        (Ended("stopped"), "Stopped."),
        (Ended("gone"), "The page went away."),
        (Ended("interrupted"), "Stopped."),
        (Ended("failed", "the engine broke"), "Reading failed: the engine broke"),
    ],
)
def test_each_ending_is_a_sentence(ended: Ended, said: str) -> None:
    assert ending(ended) == said
