from dataclasses import replace

import pytest

from lector.core.session import (
    Action,
    AudioReady,
    ChangeSpeed,
    CommandGiven,
    End,
    Jump,
    NextParagraph,
    NextSentence,
    Pause,
    PauseReading,
    Play,
    PreviousParagraph,
    PreviousSentence,
    Reading,
    ReadingSettings,
    Rendition,
    Resume,
    Sentence,
    SentenceFinished,
    SetSpeed,
    SetVoice,
    Stop,
    StopReading,
    Synthesize,
    Toggle,
    start,
    step,
)

SETTINGS = ReadingSettings(voice="af_heart", speed=1.0)


def sentences(*paragraphs: int) -> tuple[Sentence, ...]:
    """One sentence per argument, in the paragraph given."""
    return tuple(Sentence(f"Sentence {i}.", p) for i, p in enumerate(paragraphs))


def rendition(index: int, speed: float = 1.0, voice: str = "af_heart") -> Rendition:
    return Rendition(index, voice, speed)


def renditions(
    first: int, last: int, speed: float = 1.0, voice: str = "af_heart"
) -> tuple[Rendition, ...]:
    return tuple(rendition(i, speed, voice) for i in range(first, last + 1))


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
    assert actions == (End("finished"),)


def test_stop_reading_ends_the_reading_and_cancels_what_was_asked_for() -> None:
    reading, actions = step(playing_at(1, 0, 0, 0, 0), CommandGiven(StopReading()))
    assert (reading.status, reading.loaded) == ("ended", None)
    assert actions == (End("stopped"), Synthesize(None, ()))


def test_stop_reading_ends_a_paused_reading() -> None:
    paused = replace(playing_at(1, 0, 0, 0), status="paused")
    reading, actions = step(paused, CommandGiven(StopReading()))
    assert reading.status == "ended"
    assert actions == (End("stopped"), Synthesize(None, ()))


def test_pause_pauses_a_playing_reading() -> None:
    reading, actions = step(playing_at(0, 0, 0), CommandGiven(PauseReading()))
    assert reading.status == "paused"
    assert actions == (Pause(),)


def test_pause_leaves_a_paused_reading_as_it_is() -> None:
    paused = replace(playing_at(0, 0, 0), status="paused")
    assert step(paused, CommandGiven(PauseReading())) == (paused, ())


def test_a_finish_for_audio_no_longer_loaded_is_ignored() -> None:
    reading = playing_at(2, 0, 0, 0, 0)
    assert step(reading, SentenceFinished(rendition(1))) == (reading, ())


def test_an_ended_reading_ignores_everything() -> None:
    reading = replace(playing_at(0, 0), status="ended", loaded=None)
    assert step(reading, AudioReady(rendition(0))) == (reading, ())
    assert step(reading, SentenceFinished(rendition(0))) == (reading, ())
    assert step(reading, CommandGiven(Toggle())) == (reading, ())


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


def test_toggle_pauses_a_playing_reading() -> None:
    reading, actions = step(playing_at(0, 0, 0), CommandGiven(Toggle()))
    assert (reading.status, actions) == ("paused", (Pause(),))


def test_toggle_resumes_a_paused_reading() -> None:
    reading, actions = step(replace(playing_at(0, 0, 0), status="paused"), CommandGiven(Toggle()))
    assert (reading.status, actions) == ("playing", (Resume(),))


def test_audio_arriving_while_paused_is_loaded_and_stays_paused() -> None:
    reading, _ = start(sentences(0, 0), SETTINGS)
    reading, _ = step(reading, CommandGiven(Toggle()))
    reading, actions = step(reading, AudioReady(rendition(0)))
    assert (reading.status, reading.loaded) == ("paused", rendition(0))
    assert actions[0] == Play(rendition(0))


def test_next_sentence_drops_the_audio_and_asks_for_the_next() -> None:
    reading, actions = step(playing_at(1, 0, 0, 0, 0, 0, 0), CommandGiven(NextSentence()))
    assert (reading.current, reading.loaded) == (2, None)
    assert actions == (Stop(), Synthesize(rendition(2), renditions(3, 5)))


def test_next_sentence_on_the_last_does_nothing() -> None:
    reading = playing_at(2, 0, 0, 0)
    assert step(reading, CommandGiven(NextSentence())) == (reading, ())


def test_a_skip_while_paused_stays_paused() -> None:
    paused = replace(playing_at(0, 0, 0, 0), status="paused")
    reading, _ = step(paused, CommandGiven(NextSentence()))
    assert (reading.current, reading.status) == (1, "paused")


@pytest.mark.parametrize(
    ("current", "position_s", "expected"),
    [
        (2, 0.4, 1),  # early in a sentence: the one before
        (2, 1.5, 1),  # exactly 1.5 s is not "more than"
        (2, 1.6, 2),  # past 1.5 s: restart this one
        (0, 0.4, 0),  # nothing before the first: restart it
    ],
)
def test_previous_sentence_follows_the_restart_rule(
    current: int, position_s: float, expected: int
) -> None:
    command = CommandGiven(PreviousSentence(), position_s)
    reading, actions = step(playing_at(current, 0, 0, 0, 0), command)
    assert (reading.current, reading.loaded) == (expected, None)
    assert actions[0] == Stop()


def test_restarting_a_sentence_asks_for_it_again() -> None:
    _, actions = step(playing_at(1, 0, 0, 0), CommandGiven(PreviousSentence(), 3.0))
    assert actions == (Stop(), Synthesize(rendition(1), (rendition(2),)))


def test_next_paragraph_goes_to_the_start_of_the_next() -> None:
    reading, _ = step(playing_at(0, 0, 0, 1, 1, 2), CommandGiven(NextParagraph()))
    assert reading.current == 2


def test_next_paragraph_in_the_last_paragraph_does_nothing() -> None:
    reading = playing_at(2, 0, 0, 1, 1)
    assert step(reading, CommandGiven(NextParagraph())) == (reading, ())


@pytest.mark.parametrize(
    ("current", "position_s", "expected"),
    [
        (4, 0.2, 2),  # mid-paragraph: this paragraph's start
        (2, 0.4, 0),  # early in a paragraph's first sentence: the paragraph before
        (2, 2.0, 2),  # past 1.5 s into a paragraph's first sentence: restart the paragraph
        (0, 0.4, 0),  # nothing before the first paragraph: restart it
    ],
)
def test_previous_paragraph_follows_the_restart_rule(
    current: int, position_s: float, expected: int
) -> None:
    command = CommandGiven(PreviousParagraph(), position_s)
    reading, actions = step(playing_at(current, 0, 0, 1, 1, 1), command)
    assert (reading.current, reading.loaded) == (expected, None)
    assert actions[0] == Stop()


def test_jump_reads_from_there_and_resumes_a_paused_reading() -> None:
    paused = replace(playing_at(0, 0, 0, 0, 0, 0, 0), status="paused")
    reading, actions = step(paused, CommandGiven(Jump(3)))
    assert (reading.current, reading.status) == (3, "playing")
    assert actions == (Stop(), Resume(), Synthesize(rendition(3), renditions(4, 5)))


@pytest.mark.parametrize(("index", "expected"), [(99, 2), (-5, 0)])
def test_jump_out_of_range_goes_to_the_nearest_end(index: int, expected: int) -> None:
    reading, _ = step(playing_at(1, 0, 0, 0), CommandGiven(Jump(index)))
    assert reading.current == expected


def now_mode(reading: Reading) -> Reading:
    return replace(reading, settings=replace(reading.settings, changes="now"))


@pytest.mark.parametrize(("given", "snapped"), [(1.03, 1.05), (3.0, 2.0), (0.1, 0.5)])
def test_start_snaps_the_speed_to_a_step_within_the_limits(given: float, snapped: float) -> None:
    reading, _ = start(sentences(0), ReadingSettings(voice="af_heart", speed=given))
    assert reading.settings.speed == snapped


def test_a_speed_change_lets_the_current_sentence_finish() -> None:
    reading, actions = step(playing_at(0, 0, 0, 0, 0, 0), CommandGiven(ChangeSpeed(0.05)))
    assert (reading.loaded, reading.settings.speed) == (rendition(0), 1.05)
    assert actions == (Synthesize(None, renditions(1, 3, speed=1.05)),)


def test_the_next_sentence_plays_at_the_pending_speed() -> None:
    reading, _ = step(playing_at(0, 0, 0, 0), CommandGiven(ChangeSpeed(0.05)))
    reading, actions = step(reading, SentenceFinished(rendition(0)))
    assert actions == (Synthesize(rendition(1, speed=1.05), (rendition(2, speed=1.05),)),)
    reading, actions = step(reading, AudioReady(rendition(1, speed=1.05)))
    assert actions[0] == Play(rendition(1, speed=1.05))


def test_changing_back_to_the_playing_speed_clears_the_pending_change() -> None:
    reading, _ = step(playing_at(0, 0, 0, 0, 0, 0), CommandGiven(ChangeSpeed(0.05)))
    reading, actions = step(reading, CommandGiven(ChangeSpeed(-0.05)))
    assert reading.settings == SETTINGS
    assert actions == (Synthesize(None, renditions(1, 3)),)


def test_repeated_speed_steps_land_exactly_on_the_step() -> None:
    reading = playing_at(0, 0)
    for _ in range(10):
        reading, _ = step(reading, CommandGiven(ChangeSpeed(0.05)))
    assert reading.settings.speed == 1.5


def test_a_speed_change_past_the_limit_does_nothing() -> None:
    reading = replace(playing_at(0, 0, 0), settings=replace(SETTINGS, speed=2.0))
    assert step(reading, CommandGiven(ChangeSpeed(0.05))) == (reading, ())


def test_set_speed_snaps_to_a_step() -> None:
    reading, _ = step(playing_at(0, 0), CommandGiven(SetSpeed(1.23)))
    assert reading.settings.speed == 1.25


def test_a_voice_change_lets_the_current_sentence_finish() -> None:
    reading, actions = step(playing_at(0, 0, 0, 0, 0, 0), CommandGiven(SetVoice("bf_emma")))
    assert (reading.loaded, reading.settings.voice) == (rendition(0), "bf_emma")
    assert actions == (Synthesize(None, renditions(1, 3, voice="bf_emma")),)


def test_a_skip_with_a_change_pending_uses_the_new_value() -> None:
    reading, _ = step(playing_at(0, 0, 0, 0), CommandGiven(ChangeSpeed(0.05)))
    _, actions = step(reading, CommandGiven(NextSentence()))
    assert actions == (Stop(), Synthesize(rendition(1, speed=1.05), (rendition(2, speed=1.05),)))


def test_a_change_while_the_sentence_waits_for_audio_applies_to_it() -> None:
    reading, _ = start(sentences(0, 0, 0, 0, 0), SETTINGS)
    _, actions = step(reading, CommandGiven(ChangeSpeed(0.05)))
    assert actions == (Synthesize(rendition(0, speed=1.05), renditions(1, 3, speed=1.05)),)


def test_now_mode_restarts_the_sentence_at_the_new_speed() -> None:
    reading = now_mode(playing_at(0, 0, 0, 0, 0, 0))
    reading, actions = step(reading, CommandGiven(ChangeSpeed(0.05)))
    assert (reading.current, reading.loaded) == (0, None)
    assert actions == (Stop(), Synthesize(rendition(0, speed=1.05), renditions(1, 3, speed=1.05)))


def test_now_mode_restarts_the_sentence_in_the_new_voice() -> None:
    reading = now_mode(playing_at(0, 0, 0))
    _, actions = step(reading, CommandGiven(SetVoice("bf_emma")))
    assert actions == (
        Stop(),
        Synthesize(rendition(0, voice="bf_emma"), (rendition(1, voice="bf_emma"),)),
    )


def test_now_mode_while_paused_restarts_and_stays_paused() -> None:
    reading = replace(now_mode(playing_at(0, 0, 0)), status="paused")
    reading, actions = step(reading, CommandGiven(ChangeSpeed(0.05)))
    assert (reading.status, reading.loaded) == ("paused", None)
    assert actions[0] == Stop()
