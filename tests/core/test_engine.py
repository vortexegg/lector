import threading
import time

import numpy as np
import pytest

from lector.core.engine import SAMPLE_RATE, Engine, FakeSynth, Speech, SynthesisError
from lector.core.session import Rendition, Synthesize

TEXTS = tuple(f"Sentence number {i}." for i in range(10))


def rendition(index: int, speed: float = 1.0, voice: str = "af_heart") -> Rendition:
    return Rendition(index, voice, speed)


def made(engine: Engine, wanted: Rendition) -> Speech:
    """Wait for the engine to have made a rendition."""
    deadline = time.monotonic() + 5
    while (speech := engine.get(wanted)) is None:
        assert time.monotonic() < deadline, f"{wanted} was never made"
        time.sleep(0.002)
    return speech


def spoken(synth: FakeSynth) -> list[str]:
    return [text for text, _, _ in synth.calls]


class GatedSynth(FakeSynth):
    """Holds each sentence until the test lets it through, so a test can act mid-sentence."""

    def __init__(self) -> None:
        super().__init__()
        self.started = threading.Semaphore(0)
        self.go = threading.Semaphore(0)

    def synthesize(self, text: str, voice: str, speed: float) -> Speech:
        self.started.release()
        assert self.go.acquire(timeout=5), "the test never let the sentence through"
        return super().synthesize(text, voice, speed)

    def wait_until_started(self) -> None:
        assert self.started.acquire(timeout=5), "no sentence was started"

    def let_through(self, count: int) -> None:
        self.go.release(count)


class FailingSynth:
    def synthesize(self, text: str, voice: str, speed: float) -> Speech:
        raise ValueError("no such voice")


def test_the_fake_synth_speaks_a_tenth_of_a_second_per_word() -> None:
    speech = FakeSynth().synthesize("One two three.", "af_heart", 1.0)
    assert speech.audio.dtype == np.float32
    assert len(speech.audio) == round(0.3 * SAMPLE_RATE)
    assert [(t.text, t.start_s, t.end_s) for t in speech.tokens] == [
        ("One", 0.0, 0.1),
        ("two", 0.1, 0.2),
        ("three.", 0.2, 0.3),
    ]


def test_the_fake_synth_speaks_faster_at_a_higher_speed() -> None:
    speech = FakeSynth().synthesize("One two three four.", "af_heart", 2.0)
    assert speech.duration_s == 0.2


def test_nothing_is_made_until_it_is_asked_for() -> None:
    synth = FakeSynth()
    with Engine(synth, TEXTS) as engine:
        assert engine.get(rendition(0)) is None
    assert synth.calls == []


def test_the_due_sentence_is_made_first_then_the_ones_ahead_in_order() -> None:
    synth = FakeSynth()
    with Engine(synth, TEXTS) as engine:
        engine.request(Synthesize(rendition(4), (rendition(5), rendition(6), rendition(7))))
        made(engine, rendition(7))
    assert spoken(synth) == [TEXTS[4], TEXTS[5], TEXTS[6], TEXTS[7]]


def test_speech_is_made_in_the_voice_and_speed_asked_for() -> None:
    synth = FakeSynth()
    with Engine(synth, TEXTS) as engine:
        engine.request(Synthesize(rendition(0, 1.25, "bf_emma"), ()))
        made(engine, rendition(0, 1.25, "bf_emma"))
    assert synth.calls == [(TEXTS[0], "bf_emma", 1.25)]


def test_the_same_sentence_at_another_speed_is_made_again() -> None:
    synth = FakeSynth()
    with Engine(synth, TEXTS) as engine:
        engine.request(Synthesize(rendition(0), ()))
        slow = made(engine, rendition(0))
        engine.request(Synthesize(rendition(0, 1.5), ()))
        fast = made(engine, rendition(0, 1.5))
        assert fast.duration_s < slow.duration_s
        assert engine.get(rendition(0)) is slow


def test_a_new_request_drops_what_the_old_one_still_wanted() -> None:
    synth = GatedSynth()
    with Engine(synth, TEXTS) as engine:
        engine.request(Synthesize(rendition(0), (rendition(1), rendition(2))))
        synth.wait_until_started()
        engine.request(Synthesize(rendition(5), (rendition(6),)))
        synth.let_through(3)
        made(engine, rendition(6))
        # The sentence already being made when the request changed is finished and kept.
        assert engine.get(rendition(0)) is not None
    assert spoken(synth) == [TEXTS[0], TEXTS[5], TEXTS[6]]


def test_a_sentence_already_made_is_not_made_again() -> None:
    synth = FakeSynth()
    with Engine(synth, TEXTS) as engine:
        engine.request(Synthesize(rendition(0), (rendition(1), rendition(2))))
        made(engine, rendition(2))
        engine.request(Synthesize(rendition(1), (rendition(2), rendition(3))))
        made(engine, rendition(3))
    assert spoken(synth) == [TEXTS[0], TEXTS[1], TEXTS[2], TEXTS[3]]


def test_a_sentence_still_wanted_when_the_request_changes_is_made_once() -> None:
    synth = GatedSynth()
    with Engine(synth, TEXTS) as engine:
        engine.request(Synthesize(rendition(1), (rendition(2),)))
        synth.wait_until_started()
        engine.request(Synthesize(rendition(1), (rendition(2), rendition(3))))
        synth.let_through(3)
        made(engine, rendition(3))
    assert spoken(synth) == [TEXTS[1], TEXTS[2], TEXTS[3]]


def test_closing_waits_for_the_sentence_being_made_and_starts_no_more() -> None:
    synth = GatedSynth()
    engine = Engine(synth, TEXTS)
    engine.request(Synthesize(rendition(0), (rendition(1),)))
    synth.wait_until_started()
    closing = threading.Thread(target=engine.close)
    closing.start()
    closing.join(0.1)
    assert closing.is_alive()
    synth.let_through(1)
    closing.join(5)
    assert not closing.is_alive()
    assert spoken(synth) == [TEXTS[0]]


def test_an_abandoned_engine_does_not_wait_for_the_sentence_being_made() -> None:
    synth = GatedSynth()
    engine = Engine(synth, TEXTS)
    engine.request(Synthesize(rendition(0), (rendition(1),)))
    synth.wait_until_started()
    abandoning = threading.Thread(target=lambda: (engine.abandon(), engine.close()))
    abandoning.start()
    abandoning.join(1)
    assert not abandoning.is_alive()
    synth.let_through(1)
    time.sleep(0.05)
    # The sentence in hand is finished, and no other is started.
    assert spoken(synth) == [TEXTS[0]]


def test_the_least_recently_used_speech_is_dropped_past_the_cache_size() -> None:
    with Engine(FakeSynth(), TEXTS, cache_size=2) as engine:
        engine.request(Synthesize(rendition(0), (rendition(1),)))
        made(engine, rendition(1))
        engine.get(rendition(0))  # now used more recently than sentence 1
        engine.request(Synthesize(rendition(2), ()))
        made(engine, rendition(2))
        assert engine.get(rendition(1)) is None
        assert engine.get(rendition(0)) is not None


def test_a_synth_failure_is_raised_on_the_callers_thread_from_then_on() -> None:
    with Engine(FailingSynth(), TEXTS) as engine:
        engine.request(Synthesize(rendition(3), ()))
        with pytest.raises(SynthesisError, match="sentence 3 in af_heart at 1.0×") as raised:
            made(engine, rendition(3))
        assert isinstance(raised.value.__cause__, ValueError)
        with pytest.raises(SynthesisError):
            engine.request(Synthesize(rendition(4), ()))
