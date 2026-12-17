"""Lector's commands: `lector app` puts Lector in the menu bar, and `lector read` reads the
front Safari tab aloud, with a status line in the terminal.

Both start from the saved settings, and a speed changed during a reading is saved for the
next. The settings given to `lector read` on the command line are for that run only.
"""

import argparse
import logging
import re
import sys
import warnings
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any, TextIO

from sounddevice import PortAudioError

from lector.app.control import Control
from lector.app.host import read
from lector.app.lock import (
    APP_LOCK,
    READING_LOCK,
    AlreadyReading,
    AlreadyRunning,
    one_app,
    one_reading,
)
from lector.app.menu import status_line
from lector.app.reader import Ended, ending
from lector.app.settings import (
    CHANGES,
    SETTINGS_FILE,
    Remember,
    load,
    speed_problem,
    voice_problem,
)
from lector.app.status_menu import run_app
from lector.core.engine import KokoroNotDownloaded, KokoroSynth
from lector.core.session import MAX_SPEED, MIN_SPEED, Reading, ReadingSettings
from lector.safari.bridge import SafariError, SafariTab
from lector.safari.contract import ContractError

# What torch says about its own internals while Kokoro loads, none of it ours to act on:
# three warnings, and a log line about a feature macOS lacks.
_LOAD_WARNINGS = (
    "dropout option adds dropout after all but last recurrent layer",
    "`torch.nn.utils.weight_norm` is deprecated",
    "`torch.jit.script` is not supported in Python 3.14+",
)
_LOAD_LOGGER = "torch.distributed.elastic.multiprocessing.redirects"
# The exit status for Ctrl-C, by the shell's convention: 128 plus SIGINT's number.
_INTERRUPTED = 130


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command given: `lector app`, or `lector read` to read the front Safari tab
    aloud. Answers the exit status."""
    command, given = parse_args(argv)
    if command == "app":
        return _app()
    try:
        # One page is read at a time, by the app or here.
        with one_reading(READING_LOCK):
            loaded = load(SETTINGS_FILE)
            for problem in loaded.problems:
                print(problem, file=sys.stderr)
            settings = replace(loaded.settings, **given)
            remember = Remember(SETTINGS_FILE, settings)
            exit_status = _read(settings, remember)
            if remember.problem is not None:
                print(remember.problem, file=sys.stderr)
            return exit_status
    except AlreadyReading as error:
        return _failed(str(error))


def _app() -> int:
    """Lector in the menu bar, until it quits. Answers the exit status."""
    try:
        with one_app(APP_LOCK):
            control = Control(
                load_voice, SafariTab.front, settings_file=SETTINGS_FILE, reading_lock=READING_LOCK
            )
            run_app(control)
            return 0
    except AlreadyRunning as error:
        return _failed(str(error))


def _read(settings: ReadingSettings, remember: Callable[[Reading], None]) -> int:
    """Read the front Safari tab with these settings, giving `remember` the reading after
    every tick. Answers the exit status."""
    status = StatusLine(sys.stdout)

    def after_tick(reading: Reading) -> None:
        status.draw(reading)
        remember(reading)

    tab: SafariTab | None = None
    try:
        # The tab is found before the voice loads, so it's the one in front when the
        # command was given, and a problem with Safari shows at once.
        tab = SafariTab.front()
        sentences = tab.start().sentences
        if not sentences:
            return _failed("Nothing to read on this page.")
        print(f"Found {len(sentences)} sentences. Loading the voice…", flush=True)
        synth = load_voice(settings.voice)
        ended = read(tab, synth, sentences, settings, after_tick=after_tick)
    except KeyboardInterrupt:
        status.end()
        print(ending(Ended("interrupted")))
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
        return _failed(ending(ended))
    print(ending(ended))
    return _INTERRUPTED if ended.reason == "interrupted" else 0


def load_voice(voice: str) -> KokoroSynth:
    """Kokoro with the voice loaded, without torch's notes about its own internals."""
    logging.getLogger(_LOAD_LOGGER).setLevel(logging.ERROR)
    with warnings.catch_warnings():
        for message in _LOAD_WARNINGS:
            warnings.filterwarnings("ignore", message=re.escape(message))
        return KokoroSynth(voice)


def parse_args(argv: Sequence[str] | None = None) -> tuple[str, dict[str, Any]]:
    """The command given, and the settings given with it by name; one not given is left
    out, so the saved one is used. Exits with a usage message, status 2, for anything it
    can't use."""
    parser = argparse.ArgumentParser(prog="lector", description="Reads Safari articles aloud.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("app", help="put Lector in the menu bar, until it is quit")
    command = commands.add_parser("read", help="read the front Safari tab aloud")
    command.add_argument("--voice", type=_voice, help="default: the voice last used")
    command.add_argument(
        "--speed", type=_speed, help=f"{MIN_SPEED} to {MAX_SPEED}, default: the speed last used"
    )
    command.add_argument(
        "--changes",
        choices=CHANGES,
        help="a speed change applies from the next sentence, or now by restarting this one;"
        " default: as last set",
    )
    args = parser.parse_args(argv)
    if args.command == "app":
        return "app", {}
    given = {"voice": args.voice, "speed": args.speed, "changes": args.changes}
    return "read", {name: value for name, value in given.items() if value is not None}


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
    if (problem := voice_problem(name)) is not None:
        raise argparse.ArgumentTypeError(problem)
    return name


def _speed(text: str) -> float:
    try:
        speed = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} isn't a number") from None
    if (problem := speed_problem(speed)) is not None:
        raise argparse.ArgumentTypeError(problem)
    return speed


def _failed(message: str) -> int:
    print(message, file=sys.stderr)
    return 1
