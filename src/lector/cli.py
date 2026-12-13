"""`lector read`: reads the front Safari tab aloud, with a status line in the terminal."""

import argparse
import logging
import re
import sys
import warnings
from collections.abc import Sequence
from typing import TextIO

from sounddevice import PortAudioError

from lector.app.host import read
from lector.app.lock import READING_LOCK, AlreadyReading, one_reading
from lector.core.engine import KokoroNotDownloaded, KokoroSynth
from lector.core.session import MAX_SPEED, MIN_SPEED, Reading, ReadingSettings
from lector.safari.bridge import SafariError, SafariTab
from lector.safari.contract import ContractError

# Kokoro has a pipeline for American ("a") and British ("b") English only, and a voice's
# name starts with the letter of its pipeline.
LANGUAGES = ("a", "b")
# What torch says about its own internals while Kokoro loads, none of it ours to act on:
# three warnings, and a log line about a feature macOS lacks.
_LOAD_WARNINGS = (
    "dropout option adds dropout after all but last recurrent layer",
    "`torch.nn.utils.weight_norm` is deprecated",
    "`torch.jit.script` is not supported in Python 3.14+",
)
_LOAD_LOGGER = "torch.distributed.elastic.multiprocessing.redirects"
_ENDINGS = {
    "finished": "Finished.",
    "stopped": "Stopped.",
    "gone": "The page went away.",
    "interrupted": "Stopped.",
}
# The exit status for Ctrl-C, by the shell's convention: 128 plus SIGINT's number.
_INTERRUPTED = 130


def main(argv: Sequence[str] | None = None) -> int:
    """`lector read`: read the front Safari tab aloud. Answers the exit status."""
    settings = parse_args(argv)
    try:
        # One page is read at a time, by the app or here.
        with one_reading(READING_LOCK):
            return _read(settings)
    except AlreadyReading as error:
        return _failed(str(error))


def _read(settings: ReadingSettings) -> int:
    """Read the front Safari tab with these settings. Answers the exit status."""
    status = StatusLine(sys.stdout)
    tab: SafariTab | None = None
    try:
        # The tab is found before the voice loads, so it's the one in front when the
        # command was given, and a problem with Safari shows at once.
        tab = SafariTab.front()
        sentences = tab.start()
        if not sentences:
            return _failed("Nothing to read on this page.")
        print(f"Found {len(sentences)} sentences. Loading the voice…", flush=True)
        synth = load_voice(settings.voice)
        ended = read(tab, synth, sentences, settings, after_tick=status.draw)
    except KeyboardInterrupt:
        status.end()
        print(_ENDINGS["interrupted"])
        return _INTERRUPTED
    except PortAudioError as error:
        status.end()
        return _failed(f"No audio output: {error}")
    except (SafariError, ContractError, KokoroNotDownloaded) as error:
        status.end()
        return _failed(str(error))
    finally:
        # The page script is in the page from `start` on, whatever happens after.
        if tab is not None:
            tab.destroy()
    status.end()
    if ended.reason == "failed":
        return _failed(f"Reading failed: {ended.message}")
    print(_ENDINGS[ended.reason])
    return _INTERRUPTED if ended.reason == "interrupted" else 0


def load_voice(voice: str) -> KokoroSynth:
    """Kokoro with the voice loaded, without torch's notes about its own internals."""
    logging.getLogger(_LOAD_LOGGER).setLevel(logging.ERROR)
    with warnings.catch_warnings():
        for message in _LOAD_WARNINGS:
            warnings.filterwarnings("ignore", message=re.escape(message))
        return KokoroSynth(voice)


def parse_args(argv: Sequence[str] | None = None) -> ReadingSettings:
    """The reading's settings from the command line. Exits with a usage message, status 2,
    for anything it can't use."""
    parser = argparse.ArgumentParser(prog="lector", description="Reads Safari articles aloud.")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("read", help="read the front Safari tab aloud")
    command.add_argument("--voice", type=_voice, default="af_heart", help="default: af_heart")
    command.add_argument(
        "--speed", type=_speed, default=1.0, help=f"{MIN_SPEED} to {MAX_SPEED}, default: 1.0"
    )
    command.add_argument(
        "--changes",
        choices=("next", "now"),
        default="next",
        help="a speed change applies from the next sentence, or now by restarting this one",
    )
    args = parser.parse_args(argv)
    return ReadingSettings(args.voice, args.speed, args.changes)


def status_line(reading: Reading) -> str:
    """For example `sentence 12 of 307 · 1.10× → 1.15× · af_heart · paused`, where the
    arrow marks a speed that waits for the next sentence."""
    settings, loaded = reading.settings, reading.loaded
    speed = f"{settings.speed:.2f}×"
    voice = settings.voice
    if loaded is not None and loaded.speed != settings.speed:
        speed = f"{loaded.speed:.2f}× → {speed}"
    if loaded is not None and loaded.voice != settings.voice:
        voice = f"{loaded.voice} → {voice}"
    parts = [f"sentence {reading.current + 1} of {len(reading.sentences)}", speed, voice]
    if reading.status == "paused":
        parts.append("paused")
    return " · ".join(parts)


class StatusLine:
    """The reading's status line, redrawn in place whenever it changes, on a terminal only."""

    def __init__(self, out: TextIO) -> None:
        self._out = out
        self._shown: str | None = None

    def draw(self, reading: Reading) -> None:
        line = status_line(reading)
        if line != self._shown and self._out.isatty():
            # Back to the start of the line, and clear it.
            self._out.write(f"\r\x1b[K{line}")
            self._out.flush()
            self._shown = line

    def end(self) -> None:
        """Leave the status line as it is, so what follows starts on a line of its own."""
        if self._shown is not None:
            self._out.write("\n")
            self._shown = None


def _voice(name: str) -> str:
    if name[:1] not in LANGUAGES:
        raise argparse.ArgumentTypeError(
            f"{name!r} isn't an American (a…) or British (b…) English voice"
        )
    return name


def _speed(text: str) -> float:
    try:
        speed = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} isn't a number") from None
    if not MIN_SPEED <= speed <= MAX_SPEED:
        raise argparse.ArgumentTypeError(f"{speed} is outside {MIN_SPEED} to {MAX_SPEED}")
    return speed


def _failed(message: str) -> int:
    print(message, file=sys.stderr)
    return 1
