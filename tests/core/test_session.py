from dataclasses import replace

import pytest

from lector.core.session import (
    Action,
    AudioReady,
    End,
    Play,
    Reading,
    ReadingSettings,
    Rendition,
    Sentence,
    SentenceFinished,
    Synthesize,
    start,
    step,
)

SETTINGS = ReadingSettings(voice="af_heart", speed=1.0)


def sentences(*paragraphs: int) -> tuple[Sentence, ...]:
    """One sentence per argument, in the paragraph given."""
    return tuple(Sentence(f"Sentence {i}.", p) for i, p in enumerate(paragraphs))


def rendition(index: int, speed: float = 1.0, voice: str = "af_heart") -> Rendition:
    return Rendition(index, voice, speed)


def renditions(first: int, last: int, speed: float = 1.0) -> tuple[Rendition, ...]:
    return tuple(rendition(i, speed) for i in range(first, last + 1))


def playing_at(index: int, *paragraphs: int) -> Reading:
    """A reading of one sentence per paragraph index given, playing sentence `index`."""
    return Reading(sentences(*paragraphs), SETTINGS, current=index, loaded=rendition(index))


def test_start_asks_for_the_first_sentence_then_reads_ahead() -> None:
    reading, actions = start(sentences(0, 0, 1, 1, 2), SETTINGS)
    assert (reading.current, reading.status, reading.loaded) == (0, "playing", None)
    assert actions == (Synthesize(rendition(0), renditions(1, 3)),)


def test_start_refuses_an_empty_document() -> None:
    with pytest.raises(ValueError):
        start((), SETTINGS)


def test_read_ahead_stops_at_the_last_sentence() -> None:
    _, actions = start(sentences(0, 0), SETTINGS)
    assert actions == (Synthesize(rendition(0), (rendition(1),)),)


def test_audio_for_the_current_sentence_plays_it() -> None:
    reading, _ = start(sentences(0, 0, 0, 0, 0), SETTINGS)
    reading, actions = step(reading, AudioReady(rendition(0)))
    assert reading.loaded == rendition(0)
    assert actions == (Play(rendition(0)), Synthesize(None, renditions(1, 3)))


def test_audio_for_another_sentence_is_ignored() -> None:
    reading, _ = start(sentences(0, 0, 0), SETTINGS)
    assert step(reading, AudioReady(rendition(1))) == (reading, ())


def test_audio_in_outdated_settings_is_ignored() -> None:
    reading, _ = start(sentences(0, 0, 0), SETTINGS)
    assert step(reading, AudioReady(rendition(0, speed=1.5))) == (reading, ())


def test_audio_arriving_twice_plays_once() -> None:
    reading = playing_at(0, 0, 0, 0)
    assert step(reading, AudioReady(rendition(0))) == (reading, ())


def test_a_finished_sentence_moves_on_and_asks_for_the_next() -> None:
    reading, actions = step(playing_at(1, 0, 0, 0, 0, 0, 0), SentenceFinished(rendition(1)))
    assert (reading.current, reading.loaded) == (2, None)
    assert actions == (Synthesize(rendition(2), renditions(3, 5)),)


def test_the_next_sentence_is_asked_for_even_when_read_ahead_is_unchanged() -> None:
    _, actions = step(playing_at(0, 0, 0, 0), SentenceFinished(rendition(0)))
    assert actions == (Synthesize(rendition(1), (rendition(2),)),)


def test_finishing_the_last_sentence_ends_the_reading() -> None:
    reading, actions = step(playing_at(2, 0, 0, 0), SentenceFinished(rendition(2)))
    assert reading.status == "ended"
    assert actions == (End(),)


def test_a_finish_for_audio_no_longer_loaded_is_ignored() -> None:
    reading = playing_at(2, 0, 0, 0, 0)
    assert step(reading, SentenceFinished(rendition(1))) == (reading, ())


def test_an_ended_reading_ignores_everything() -> None:
    reading = replace(playing_at(0, 0), status="ended", loaded=None)
    assert step(reading, AudioReady(rendition(0))) == (reading, ())
    assert step(reading, SentenceFinished(rendition(0))) == (reading, ())


def test_a_reading_plays_front_to_back() -> None:
    # Stands in for the shell, with an engine that always has the audio ready.
    reading, actions = start(sentences(0, 0, 1, 1, 2), SETTINGS)
    played: list[int] = []
    while reading.status != "ended":
        reading, actions = step(reading, _reply(actions))
        played += [a.rendition.index for a in actions if isinstance(a, Play)]
    assert played == [0, 1, 2, 3, 4]


def _reply(actions: tuple[Action, ...]) -> AudioReady | SentenceFinished:
    for action in actions:
        match action:
            case Synthesize(due=Rendition() as due):
                return AudioReady(due)
            case Play(rendition):
                return SentenceFinished(rendition)
            case _:
                pass
    raise AssertionError(f"nothing to answer in {actions}")
