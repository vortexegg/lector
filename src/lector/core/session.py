"""One reading of one document, as a pure state machine.

`step` takes where a reading stands and one thing that happened, and returns where it
stands now plus the actions the caller must carry out. Threads, audio, Safari and the
clock all live in the caller.
"""

from dataclasses import dataclass, replace
from typing import Literal

type Changes = Literal["next", "now"]
type Status = Literal["playing", "paused", "ended"]
# Why a reading ended: it read its last sentence, or it was stopped where it was.
type EndReason = Literal["finished", "stopped"]

# How many sentences past the current one to have synthesized in advance.
READ_AHEAD = 3
# Going back from further into a sentence than this restarts it instead.
RESTART_AFTER_S = 1.5
MIN_SPEED = 0.5
MAX_SPEED = 2.0


@dataclass(frozen=True, slots=True)
class Sentence:
    text: str
    paragraph: int
    # What only the page can tell about the text, as offsets in it: the [start, end) of each
    # footnote marker, which isn't spoken, and where two of the page's boxes meet with nothing
    # between them in its text ("40trees"), which is spoken as a pause.
    marks: tuple[tuple[int, int], ...] = ()
    breaks: tuple[int, ...] = ()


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


# Commands, from the page or any later control


@dataclass(frozen=True, slots=True)
class Toggle:
    """Pause if playing, play if paused."""


@dataclass(frozen=True, slots=True)
class NextSentence:
    pass


@dataclass(frozen=True, slots=True)
class PreviousSentence:
    pass


@dataclass(frozen=True, slots=True)
class NextParagraph:
    pass


@dataclass(frozen=True, slots=True)
class PreviousParagraph:
    pass


@dataclass(frozen=True, slots=True)
class Jump:
    """Read from this sentence on, resuming if paused."""

    index: int


@dataclass(frozen=True, slots=True)
class ChangeSpeed:
    delta: float


@dataclass(frozen=True, slots=True)
class SetSpeed:
    value: float


@dataclass(frozen=True, slots=True)
class SetVoice:
    voice: str


@dataclass(frozen=True, slots=True)
class StopReading:
    """End the reading where it is."""


@dataclass(frozen=True, slots=True)
class PauseReading:
    """Pause if playing. Unlike Toggle, a paused reading stays paused."""


type Command = (
    Toggle
    | NextSentence
    | PreviousSentence
    | NextParagraph
    | PreviousParagraph
    | Jump
    | ChangeSpeed
    | SetSpeed
    | SetVoice
    | StopReading
    | PauseReading
)


# Events


@dataclass(frozen=True, slots=True)
class CommandGiven:
    command: Command
    # How far into the current sentence the player was, for going back.
    position_s: float = 0.0


@dataclass(frozen=True, slots=True)
class AudioReady:
    rendition: Rendition


@dataclass(frozen=True, slots=True)
class SentenceFinished:
    rendition: Rendition


type Event = CommandGiven | AudioReady | SentenceFinished


# Actions


@dataclass(frozen=True, slots=True)
class Play:
    """Load this audio into the player from its start. A paused player stays paused."""

    rendition: Rendition


@dataclass(frozen=True, slots=True)
class Stop:
    """Silence the player and drop its audio."""


@dataclass(frozen=True, slots=True)
class Pause:
    pass


@dataclass(frozen=True, slots=True)
class Resume:
    pass


@dataclass(frozen=True, slots=True)
class Synthesize:
    """Replace everything asked for before. `due` is the current sentence's audio, needed
    at once (None when it is already loaded); `ahead` is the next few, in order."""

    due: Rendition | None
    ahead: tuple[Rendition, ...]


@dataclass(frozen=True, slots=True)
class End:
    """The reading is over."""

    reason: EndReason


type Action = Play | Stop | Pause | Resume | Synthesize | End


def start(
    sentences: tuple[Sentence, ...], settings: ReadingSettings
) -> tuple[Reading, tuple[Action, ...]]:
    if not sentences:
        raise ValueError("a reading needs at least one sentence")
    snapped = replace(settings, speed=_snap_speed(settings.speed))
    reading = Reading(sentences=sentences, settings=snapped)
    return reading, (_wanted(reading),)


def step(reading: Reading, event: Event) -> tuple[Reading, tuple[Action, ...]]:
    if reading.status == "ended":
        return reading, ()
    match event:
        case CommandGiven(command, position_s):
            after, actions = _command(reading, command, position_s)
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


def _command(
    reading: Reading, command: Command, position_s: float
) -> tuple[Reading, tuple[Action, ...]]:
    current, last = reading.current, len(reading.sentences) - 1
    match command:
        case Toggle():
            if reading.status == "playing":
                return replace(reading, status="paused"), (Pause(),)
            return replace(reading, status="playing"), (Resume(),)
        case NextSentence():
            return (reading, ()) if current == last else _go(reading, current + 1)
        case PreviousSentence():
            if position_s > RESTART_AFTER_S or current == 0:
                return _go(reading, current)
            return _go(reading, current - 1)
        case NextParagraph():
            following = _paragraph_end(reading, current) + 1
            return (reading, ()) if following > last else _go(reading, following)
        case PreviousParagraph():
            first = _paragraph_start(reading, current)
            if current != first or position_s > RESTART_AFTER_S or first == 0:
                return _go(reading, first)
            return _go(reading, _paragraph_start(reading, first - 1))
        case Jump(index):
            after, actions = _go(reading, min(max(index, 0), last))
            if after.status == "paused":
                return replace(after, status="playing"), (*actions, Resume())
            return after, actions
        case ChangeSpeed(delta):
            speed = _snap_speed(reading.settings.speed + delta)
            return _change(reading, replace(reading.settings, speed=speed))
        case SetSpeed(value):
            return _change(reading, replace(reading.settings, speed=_snap_speed(value)))
        case SetVoice(voice):
            return _change(reading, replace(reading.settings, voice=voice))
        case StopReading():
            return replace(reading, status="ended", loaded=None), (End("stopped"),)
        case PauseReading():
            if reading.status == "playing":
                return replace(reading, status="paused"), (Pause(),)
            return reading, ()


def _change(reading: Reading, settings: ReadingSettings) -> tuple[Reading, tuple[Action, ...]]:
    """Take new settings: from the next sentence, or in "now" mode by restarting this one.
    A sentence still waiting for its audio takes them at once either way."""
    if settings == reading.settings:
        return reading, ()
    after = replace(reading, settings=settings)
    if settings.changes == "now" and reading.loaded is not None:
        return _go(after, after.current)
    return after, ()


def _snap_speed(speed: float) -> float:
    """Round to the nearest 0.05 and clamp to the speed limits. Dividing by 20 keeps each
    step exact, where multiplying by 0.05 gives 23 * 0.05 == 1.1500000000000001."""
    return min(MAX_SPEED, max(MIN_SPEED, round(speed * 20) / 20))


def _go(reading: Reading, index: int) -> tuple[Reading, tuple[Action, ...]]:
    """Move to a sentence, or restart this one, dropping the audio that was playing."""
    return replace(reading, current=index, loaded=None), (Stop(),)


def _paragraph_start(reading: Reading, index: int) -> int:
    paragraph = reading.sentences[index].paragraph
    while index > 0 and reading.sentences[index - 1].paragraph == paragraph:
        index -= 1
    return index


def _paragraph_end(reading: Reading, index: int) -> int:
    paragraph = reading.sentences[index].paragraph
    last = len(reading.sentences) - 1
    while index < last and reading.sentences[index + 1].paragraph == paragraph:
        index += 1
    return index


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
        return replace(reading, status="ended", loaded=None), (End("finished"),)
    return replace(reading, current=reading.current + 1, loaded=None), ()


def _due(reading: Reading) -> Rendition:
    """The rendition the current sentence should be played in."""
    return Rendition(reading.current, reading.settings.voice, reading.settings.speed)
