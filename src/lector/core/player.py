"""Plays one sentence's speech at a time, from the audio device's callback.

The tick calls `play`, `stop`, `pause` and `resume`, and reads `position_s` and `finished`.
The audio thread calls `callback`. They share no lock: each `play` makes a new track, and
the callback only ever advances the track it read at the start of a block, so a block still
being written for the old sentence can't move or finish the new one.
"""

from typing import Any

import numpy as np
import numpy.typing as npt

from lector.core.engine import SAMPLE_RATE, Audio, Speech
from lector.core.session import Rendition

# Frames per callback: 21 ms at 24 kHz, and about 55 ms from a command to the speakers.
BLOCK_FRAMES = 512


class PlayerError(Exception):
    """The audio callback failed. Raised on the reader's thread, from the callback's own
    error."""


class _Track:
    """One sentence loaded in the player. Only the callback writes `frames` and `finished`."""

    __slots__ = ("audio", "finished", "frames", "rendition")

    def __init__(self, rendition: Rendition, audio: Audio) -> None:
        self.rendition = rendition
        self.audio = audio
        self.frames = 0
        self.finished = False


class Player:
    """One reading's audio output. Call everything but `callback` from one thread only."""

    def __init__(self) -> None:
        self._track: _Track | None = None
        self._paused = False
        self._failure: Exception | None = None

    def play(self, rendition: Rendition, speech: Speech) -> None:
        """Load a sentence's speech from its start. A paused player stays paused."""
        self._track = _Track(rendition, speech.audio)

    def stop(self) -> None:
        """Silence the player and drop its audio."""
        self._track = None

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    @property
    def position_s(self) -> float:
        """How far into the sentence the player is, counted in audio handed to the device."""
        self._raise_failure()
        track = self._track
        return 0.0 if track is None else track.frames / SAMPLE_RATE

    @property
    def finished(self) -> Rendition | None:
        """The sentence loaded, once all of its audio has been handed to the device."""
        self._raise_failure()
        track = self._track
        return track.rendition if track is not None and track.finished else None

    def callback(
        self, outdata: npt.NDArray[np.float32], frames: int, time: Any, status: Any
    ) -> None:
        """Fill one block of the device's mono buffer: the sentence's next samples, then
        silence. An exception here would stop the device for good, so a failure writes
        silence and is kept for the reader instead."""
        if self._failure is not None:
            outdata.fill(0)
            return
        try:
            self._fill(outdata)
        except Exception as error:
            outdata.fill(0)
            self._failure = error

    def _fill(self, outdata: npt.NDArray[np.float32]) -> None:
        track = self._track
        if track is None or self._paused:
            outdata.fill(0)
            return
        start = track.frames
        written = min(len(outdata), len(track.audio) - start)
        outdata[:written, 0] = track.audio[start : start + written]
        outdata[written:] = 0
        track.frames = start + written
        if track.frames == len(track.audio):
            track.finished = True

    def _raise_failure(self) -> None:
        if self._failure is not None:
            raise PlayerError("the audio callback failed") from self._failure
