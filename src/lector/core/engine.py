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
# How many renditions the cache keeps, dropping the least recently used: about 30 MB at five
# seconds each, so going back a few sentences needs no synthesis.
CACHE_SIZE = 64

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


class SynthesisError(Exception):
    """The synth failed on the worker thread. Raised to the engine's caller, from the synth's
    own error."""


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

    def __init__(self, synth: Synth, texts: Sequence[str], cache_size: int = CACHE_SIZE) -> None:
        self._synth = synth
        self._texts = tuple(texts)
        self._cache_size = cache_size
        self._cache: OrderedDict[Rendition, Speech] = OrderedDict()
        self._wanted: tuple[Rendition, ...] = ()
        self._closed = False
        self._failure: tuple[Rendition, Exception] | None = None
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
            self._raise_failure()
            self._wanted = ((wanted.due,) if wanted.due is not None else ()) + wanted.ahead
            self._changed.notify()

    def get(self, rendition: Rendition) -> Speech | None:
        """The speech for a rendition, if it has been made."""
        with self._changed:
            self._raise_failure()
            speech = self._cache.get(rendition)
            if speech is not None:
                self._cache.move_to_end(rendition)
            return speech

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
            try:
                speech = self._synth.synthesize(text, rendition.voice, rendition.speed)
            except Exception as error:
                with self._changed:
                    self._failure = (rendition, error)
                return
            with self._changed:
                self._cache[rendition] = speech
                if len(self._cache) > self._cache_size:
                    self._cache.popitem(last=False)

    def _raise_failure(self) -> None:
        if self._failure is not None:
            rendition, error = self._failure
            raise SynthesisError(
                f"synthesizing sentence {rendition.index} in {rendition.voice}"
                f" at {rendition.speed}× failed"
            ) from error

    def _next(self) -> Rendition | None:
        """The first rendition asked for that hasn't been made."""
        return next((r for r in self._wanted if r not in self._cache), None)
