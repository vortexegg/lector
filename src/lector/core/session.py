"""One reading of one document, as a pure state machine.

`step` takes where a reading stands and one thing that happened, and returns where it
stands now plus the actions the caller must carry out. Threads, audio, Safari and the
clock all live in the caller.
"""

from dataclasses import dataclass, replace
from typing import Literal

type Changes = Literal["next", "now"]
type Status = Literal["playing", "paused", "ended"]

# How many sentences past the current one to have synthesized in advance.
READ_AHEAD = 3


@dataclass(frozen=True, slots=True)
class Sentence:
    text: str
    paragraph: int


@dataclass(frozen=True, slots=True)
class ReadingSettings:
    voice: str
    speed: float
    # Whether a speed or voice change waits for the next sentence or restarts this one.
    changes: Changes = "next"


@dataclass(frozen=True, slots=True)
class Rendition:
    """One sentence as spoken in one voice at one speed: the unit of synthesized audio."""

    index: int
    voice: str
    speed: float


@dataclass(frozen=True, slots=True)
class Reading:
    sentences: tuple[Sentence, ...]
    # The latest settings. They differ from `loaded`'s voice or speed while a change waits
    # for the next sentence.
    settings: ReadingSettings
    current: int = 0
    status: Status = "playing"
    # The audio in the player for the current sentence; None while it is being synthesized.
    loaded: Rendition | None = None


# Events


@dataclass(frozen=True, slots=True)
class AudioReady:
    rendition: Rendition


@dataclass(frozen=True, slots=True)
class SentenceFinished:
    rendition: Rendition


type Event = AudioReady | SentenceFinished


# Actions


@dataclass(frozen=True, slots=True)
class Play:
    """Load this audio into the player from its start. A paused player stays paused."""

    rendition: Rendition


@dataclass(frozen=True, slots=True)
class Synthesize:
    """Replace everything asked for before. `due` is the current sentence's audio, needed
    at once (None when it is already loaded); `ahead` is the next few, in order."""

    due: Rendition | None
    ahead: tuple[Rendition, ...]


@dataclass(frozen=True, slots=True)
class End:
    """The reading is over."""


type Action = Play | Synthesize | End


def start(
    sentences: tuple[Sentence, ...], settings: ReadingSettings
) -> tuple[Reading, tuple[Action, ...]]:
    if not sentences:
        raise ValueError("a reading needs at least one sentence")
    reading = Reading(sentences=sentences, settings=settings)
    return reading, (_wanted(reading),)


def step(reading: Reading, event: Event) -> tuple[Reading, tuple[Action, ...]]:
    if reading.status == "ended":
        return reading, ()
    match event:
        case AudioReady(rendition):
            after, actions = _audio_ready(reading, rendition)
        case SentenceFinished(rendition):
            after, actions = _sentence_finished(reading, rendition)
    if _wanted(after) != _wanted(reading):
        actions = (*actions, _wanted(after))
    return after, actions


def _wanted(reading: Reading) -> Synthesize:
    """What the reading needs synthesized, all in the latest settings."""
    if reading.status == "ended":
        return Synthesize(None, ())
    last = min(reading.current + READ_AHEAD, len(reading.sentences) - 1)
    voice, speed = reading.settings.voice, reading.settings.speed
    ahead = tuple(Rendition(i, voice, speed) for i in range(reading.current + 1, last + 1))
    return Synthesize(_due(reading) if reading.loaded is None else None, ahead)


def _audio_ready(reading: Reading, rendition: Rendition) -> tuple[Reading, tuple[Action, ...]]:
    if reading.loaded is not None or rendition != _due(reading):
        return reading, ()
    return replace(reading, loaded=rendition), (Play(rendition),)


def _sentence_finished(
    reading: Reading, rendition: Rendition
) -> tuple[Reading, tuple[Action, ...]]:
    if rendition != reading.loaded:
        return reading, ()
    if reading.current == len(reading.sentences) - 1:
        return replace(reading, status="ended", loaded=None), (End(),)
    return replace(reading, current=reading.current + 1, loaded=None), ()


def _due(reading: Reading) -> Rendition:
    """The rendition the current sentence should be played in."""
    return Rendition(reading.current, reading.settings.voice, reading.settings.speed)
