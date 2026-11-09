"""Turns a reading's sentences into speech on a worker thread, ahead of when they're needed.

The engine serves the session's `Synthesize` requests: the due sentence first, then the
ones ahead, each made once and kept in the cache.
"""

import threading
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, Self

import numpy as np
import numpy.typing as npt

from lector.core.session import Rendition, Synthesize

SAMPLE_RATE = 24_000

type Audio = npt.NDArray[np.float32]


@dataclass(frozen=True, slots=True)
class Token:
    """A word or punctuation mark as spoken, timed in seconds from the sentence's start."""

    text: str
    start_s: float
    end_s: float


@dataclass(frozen=True, slots=True, eq=False)
class Speech:
    """One sentence as audio: mono samples at `SAMPLE_RATE`, and when each token is spoken."""

    audio: Audio
    tokens: tuple[Token, ...]

    @property
    def duration_s(self) -> float:
        return len(self.audio) / SAMPLE_RATE


class Synth(Protocol):
    def synthesize(self, text: str, voice: str, speed: float) -> Speech: ...


class FakeSynth:
    """Instant, predictable speech for tests: silence, a tenth of a second per word at 1.0×."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, float]] = []

    def synthesize(self, text: str, voice: str, speed: float) -> Speech:
        self.calls.append((text, voice, speed))
        words = text.split()
        per_s = 10 * speed
        tokens = tuple(Token(w, i / per_s, (i + 1) / per_s) for i, w in enumerate(words))
        return Speech(np.zeros(round(len(words) / per_s * SAMPLE_RATE), np.float32), tokens)


class Engine:
    """Makes one reading's sentences into speech on its own worker thread, and keeps them.

    Call it from one thread only. The worker is the only thread that uses the synth.
    """

    def __init__(self, synth: Synth, texts: Sequence[str]) -> None:
        self._synth = synth
        self._texts = tuple(texts)
        self._cache: OrderedDict[Rendition, Speech] = OrderedDict()
        self._wanted: tuple[Rendition, ...] = ()
        self._closed = False
        # Guards everything above, and wakes the worker when it changes.
        self._changed = threading.Condition()
        self._worker = threading.Thread(target=self._work, name="lector-synth", daemon=True)
        self._worker.start()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def request(self, wanted: Synthesize) -> None:
        """Replace everything asked for before: `due` first, then `ahead` in order."""
        with self._changed:
            self._wanted = ((wanted.due,) if wanted.due is not None else ()) + wanted.ahead
            self._changed.notify()

    def get(self, rendition: Rendition) -> Speech | None:
        """The speech for a rendition, if it has been made."""
        with self._changed:
            return self._cache.get(rendition)

    def close(self) -> None:
        """Stop the worker, waiting for the sentence it is making."""
        with self._changed:
            self._closed = True
            self._changed.notify()
        self._worker.join()

    def _work(self) -> None:
        while True:
            with self._changed:
                self._changed.wait_for(lambda: self._closed or self._next() is not None)
                rendition = self._next()
                if self._closed or rendition is None:
                    return
            text = self._texts[rendition.index]
            speech = self._synth.synthesize(text, rendition.voice, rendition.speed)
            with self._changed:
                self._cache[rendition] = speech

    def _next(self) -> Rendition | None:
        """The first rendition asked for that hasn't been made."""
        return next((r for r in self._wanted if r not in self._cache), None)
