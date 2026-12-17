"""Turns a reading's sentences into speech on a worker thread, ahead of when they're needed.

The engine serves the session's `Synthesize` requests: the due sentence first, then the
ones ahead, each made once and kept in the cache. Kokoro is imported only when a
`KokoroSynth` is made, so importing this module doesn't load torch.
"""

import os
import threading
from collections import OrderedDict
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Protocol, Self

import numpy as np
import numpy.typing as npt

from lector.core.session import Rendition, Synthesize

SAMPLE_RATE = 24_000
KOKORO_REPO = "hexgrad/Kokoro-82M"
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


class KokoroNotDownloaded(Exception):
    """Kokoro's weights or a voice aren't in the local Hugging Face cache."""


class KokoroSynth:
    """Kokoro-82M on the CPU, loaded from the local Hugging Face cache, never the network.

    Loading takes a few seconds, so make one and keep it for every reading.
    """

    def __init__(self, voice: str) -> None:
        # huggingface_hub reads this once, when it's first imported, and kokoro imports it.
        os.environ["HF_HUB_OFFLINE"] = "1"
        from huggingface_hub.errors import LocalEntryNotFoundError
        from kokoro import KModel, KPipeline

        self._not_downloaded = LocalEntryNotFoundError
        self._new_pipeline = KPipeline
        with self._downloaded():
            self._model = KModel(repo_id=KOKORO_REPO).to("cpu").eval()
        self._pipelines: dict[str, Any] = {}
        # Loads the voice now, so a missing one fails here rather than mid-reading.
        self.synthesize("Ready.", voice, 1.0)

    def synthesize(self, text: str, voice: str, speed: float) -> Speech:
        pipeline = self._pipeline(voice)
        # A line break inside a sentence is layout, not speech, and Kokoro would read the
        # words either side of it as one.
        text = " ".join(text.split())
        parts: list[Audio] = []
        tokens: list[Token] = []
        offset_s = 0.0
        # Kokoro splits a sentence over 510 phonemes into chunks, each timed from its own start.
        for chunk in pipeline(text, voice=voice, speed=speed, split_pattern=None):
            if chunk.audio is None:
                continue
            audio = chunk.audio.numpy()
            for token in chunk.tokens or ():
                if token.start_ts is not None and token.end_ts is not None:
                    start_s, end_s = token.start_ts + offset_s, token.end_ts + offset_s
                    tokens.append(Token(token.text, start_s, end_s))
            parts.append(audio)
            offset_s += len(audio) / SAMPLE_RATE
        audio = np.concatenate(parts) if parts else np.zeros(0, np.float32)
        return Speech(audio, tuple(tokens))

    def _pipeline(self, voice: str) -> Any:
        """The pipeline for the voice's language, with the voice loaded."""
        language = voice[0]  # "a" for American English, "b" for British
        if language not in self._pipelines:
            self._pipelines[language] = self._new_pipeline(
                lang_code=language, repo_id=KOKORO_REPO, model=self._model
            )
        pipeline = self._pipelines[language]
        with self._downloaded():
            pipeline.load_voice(voice)
        return pipeline

    @contextmanager
    def _downloaded(self) -> Iterator[None]:
        try:
            yield
        except self._not_downloaded as error:
            raise KokoroNotDownloaded(
                f"Kokoro isn't fully downloaded. Run: uv run hf download {KOKORO_REPO}"
            ) from error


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
        self._abandoned = False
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
        """Stop the worker, waiting for the sentence it is making (unless abandoned)."""
        with self._changed:
            self._closed = True
            self._changed.notify()
        if not self._abandoned:
            self._worker.join()

    def abandon(self) -> None:
        """Stop the worker without waiting for the sentence it is making, for a process that
        is about to exit: the worker is a daemon thread, so the exit doesn't wait for it
        either. Nothing else may use the synth afterwards, and a later `close` doesn't wait."""
        with self._changed:
            self._abandoned = True
            self._closed = True
            self._changed.notify()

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
