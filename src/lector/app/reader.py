"""One reading, moved on a tick at a time from the app's main thread.

Each tick gives the page the sentence to highlight and takes the commands pressed since
the last tick, then those the app gave, then tells the session what the player and the
engine report, in that order: commands, then a finished sentence, then audio that has
arrived. Commands go first because the player finishes a sentence as its last audio
reaches the device, while it can still be heard, so a key pressed then means what the
listener hears. Audio goes last, so the next sentence starts in the tick the last one
finishes.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from lector.core.engine import Engine, Speech, SynthesisError
from lector.core.player import Player, PlayerError
from lector.core.session import (
    Action,
    AudioReady,
    Command,
    CommandGiven,
    End,
    Event,
    Pause,
    Play,
    Reading,
    ReadingSettings,
    Rendition,
    Resume,
    Sentence,
    SentenceFinished,
    Stop,
    Synthesize,
    start,
    step,
)
from lector.safari.contract import GONE, ContractError, TickState, parse_commands

type Reason = Literal["finished", "stopped", "gone", "interrupted", "failed"]


@dataclass(frozen=True, slots=True)
class Ended:
    reason: Reason
    message: str = ""


_ENDINGS = {
    "finished": "Finished.",
    "stopped": "Stopped.",
    "gone": "The page went away.",
    "interrupted": "Stopped.",
}


def ending(ended: Ended) -> str:
    """How the reading ended, in a sentence, for `lector read` to print and the menu to show."""
    if ended.reason == "failed":
        return f"Reading failed: {ended.message}"
    return _ENDINGS[ended.reason]


class Page(Protocol):
    def tick(self, state: TickState) -> str:
        """The page's answer: the commands pressed since the last tick, as JSON text, or
        `GONE` once the page has gone."""
        ...

    def destroy(self) -> None: ...


class Reader:
    """Reads one page's sentences through an engine and a player. Call it from one thread
    only, except `interrupt`.

    An error ends the reading as failed. One the reading doesn't expect is also kept as
    `error`, for the caller to raise once it has closed everything. `after_tick` is given
    the reading after every tick, and an error it raises is treated the same way.
    """

    def __init__(
        self,
        page: Page,
        engine: Engine,
        player: Player,
        sentences: tuple[Sentence, ...],
        settings: ReadingSettings,
        after_tick: Callable[[Reading], None] | None = None,
    ) -> None:
        self._page = page
        self._engine = engine
        self._player = player
        self._after_tick = after_tick
        self._due: Rendition | None = None
        self._interrupted = False
        self._given: list[Command] = []
        self.ended: Ended | None = None
        self.error: Exception | None = None
        self.reading, actions = start(sentences, settings)
        self._carry_out(actions)

    def give(self, command: Command) -> None:
        """Take a command from the app, such as its menu's or a shortcut's, at the next
        tick, after the page's own."""
        self._given.append(command)

    def interrupt(self) -> None:
        """End the reading at the next tick. Safe to call from a signal handler, which can
        run in the middle of a tick."""
        self._interrupted = True

    def tick(self) -> None:
        """Move the reading on. This never raises: an exception escaping a run-loop timer
        stops the timer without a word, so an error ends the reading instead."""
        if self.ended is None:
            try:
                self._tick()
                if self._after_tick is not None:
                    self._after_tick(self.reading)
            except Exception as error:
                if not isinstance(error, ContractError | SynthesisError | PlayerError):
                    self.error = error
                self._end(Ended("failed", _describe(error)))

    def _tick(self) -> None:
        if self._interrupted:
            self._end(Ended("interrupted"))
            return
        answer = self._page.tick(TickState(self.reading.current))
        if answer == GONE:
            self._end(Ended("gone"))
            return
        given, self._given = self._given, []
        for command in (*parse_commands(answer), *given):
            # Until the current sentence's audio is loaded, the player still holds the
            # sentence before it, so its position says nothing about this one.
            position_s = self._player.position_s if self.reading.loaded is not None else 0.0
            self._step(CommandGiven(command, position_s))
        finished = self._player.finished
        if finished is not None:
            self._step(SentenceFinished(finished))
        if self._due is not None and (speech := self._engine.get(self._due)) is not None:
            self._step(AudioReady(self._due), speech)

    def _step(self, event: Event, speech: Speech | None = None) -> None:
        self.reading, actions = step(self.reading, event)
        self._carry_out(actions, speech)

    def _carry_out(self, actions: tuple[Action, ...], speech: Speech | None = None) -> None:
        for action in actions:
            match action:
                case Play(rendition):
                    # The session plays only the audio it was just told is ready.
                    assert speech is not None
                    self._player.play(rendition, speech)
                case Stop():
                    self._player.stop()
                case Pause():
                    self._player.pause()
                case Resume():
                    self._player.resume()
                case Synthesize(due):
                    self._due = due
                    self._engine.request(action)
                case End(reason):
                    self._end(Ended(reason))

    def _end(self, ended: Ended) -> None:
        if self.ended is None:
            self.ended = ended
            self._player.stop()


def _describe(error: Exception) -> str:
    """The error's message, followed by its cause's: the engine and the player each raise
    their own error from the one that failed on their thread."""
    cause = error.__cause__
    return f"{error}: {cause}" if cause is not None else str(error)
