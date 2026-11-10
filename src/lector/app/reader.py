"""One reading, moved on a tick at a time from the app's main thread.

Each tick gives the page the sentence to highlight and takes the commands pressed since
the last tick, then tells the session what the player and the engine report, in that
order: commands, then a finished sentence, then audio that has arrived. Commands go first
because the player finishes a sentence as its last audio reaches the device, while it can
still be heard, so a key pressed then means what the listener hears. Audio goes last, so
the next sentence starts in the tick the last one finishes.
"""

from dataclasses import dataclass
from typing import Literal, Protocol

from lector.core.engine import Engine, Speech
from lector.core.player import Player
from lector.core.session import (
    Action,
    AudioReady,
    CommandGiven,
    End,
    Event,
    Pause,
    Play,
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
from lector.safari.contract import GONE, TickState, parse_commands

type Reason = Literal["finished", "gone", "interrupted", "failed"]


@dataclass(frozen=True, slots=True)
class Ended:
    reason: Reason
    message: str = ""


class Page(Protocol):
    def tick(self, state: TickState) -> str:
        """The page's answer: the commands pressed since the last tick, as JSON text, or
        `GONE` once the page has gone."""
        ...

    def destroy(self) -> None: ...


class Reader:
    """Reads one page's sentences through an engine and a player. Call it from one thread
    only, except `interrupt`."""

    def __init__(
        self,
        page: Page,
        engine: Engine,
        player: Player,
        sentences: tuple[Sentence, ...],
        settings: ReadingSettings,
    ) -> None:
        self._page = page
        self._engine = engine
        self._player = player
        self._due: Rendition | None = None
        self._interrupted = False
        self.ended: Ended | None = None
        self.reading, actions = start(sentences, settings)
        self._carry_out(actions)

    def interrupt(self) -> None:
        """End the reading at the next tick. Safe to call from a signal handler, which can
        run in the middle of a tick."""
        self._interrupted = True

    def tick(self) -> None:
        if self.ended is not None:
            return
        if self._interrupted:
            self._end(Ended("interrupted"))
            return
        answer = self._page.tick(TickState(self.reading.current))
        if answer == GONE:
            self._end(Ended("gone"))
            return
        for command in parse_commands(answer):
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
                case End():
                    self._end(Ended("finished"))

    def _end(self, ended: Ended) -> None:
        if self.ended is None:
            self.ended = ended
            self._player.stop()
