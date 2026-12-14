"""The settings Lector keeps between runs: the voice, the speed, and when changes apply.

They live in one JSON file that Lector writes, and the last value used wins. A change
reads the file again and replaces only its own key, so a value written meanwhile, by the
app, `lector read` or the owner, stays as it is. A file or a value Lector can't use never
stops it: that value takes its default, and a message says why.
"""

import json
import os
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from lector.core.session import MAX_SPEED, MIN_SPEED, Reading, ReadingSettings, snap_speed

SETTINGS_FILE = Path.home() / "Library" / "Application Support" / "Lector" / "settings.json"
DEFAULTS = ReadingSettings(voice="af_heart", speed=1.0, changes="next")
# Kokoro has a pipeline for American ("a") and British ("b") English only, and a voice's
# name starts with the letter of its pipeline.
LANGUAGES = ("a", "b")
CHANGES = ("next", "now")


@dataclass(frozen=True, slots=True)
class Loaded:
    settings: ReadingSettings
    # Why a value, or the whole file, was set aside for the default, a sentence each.
    problems: tuple[str, ...] = ()


class NotSaved(Exception):
    """A setting wasn't written, and the file is as it was."""


def voice_problem(name: str) -> str | None:
    """Why `name` can't be a voice's name, or None if it can."""
    if name[:1] not in LANGUAGES:
        return f"{name!r} isn't an American (a…) or British (b…) English voice"
    return None


def speed_problem(speed: float) -> str | None:
    """Why `speed` can't be a speed, or None if it can."""
    if not MIN_SPEED <= speed <= MAX_SPEED:
        return f"{speed} is outside {MIN_SPEED} to {MAX_SPEED}"
    return None


def load(path: Path) -> Loaded:
    """The settings the file holds, with the default for each one it lacks or gets wrong."""
    try:
        held = _read(path)
    except _Unusable as error:
        return Loaded(DEFAULTS, (f"{error}, so the defaults are used.",))
    if held is None:
        return Loaded(DEFAULTS)
    values = asdict(DEFAULTS)
    problems: list[str] = []
    for key, default in asdict(DEFAULTS).items():
        if key not in held:
            continue
        value = held[key]
        problem = _problem(key, value)
        if problem is not None:
            problems.append(f"{path.name}: {key} {problem}, so {default!r} is used.")
        else:
            values[key] = float(value) if key == "speed" else value
    return Loaded(ReadingSettings(**values), tuple(problems))


def save(path: Path, key: str, value: object) -> None:
    """Write one setting, keeping everything else the file holds as it is; with no file,
    the defaults are written with it. Raises `NotSaved`, with the file untouched, when the
    file can't be read or written."""
    try:
        held = _read(path)
    except _Unusable as error:
        raise NotSaved(f"{error}, so {key} {value!r} wasn't saved.") from None
    if held is None:
        held = asdict(DEFAULTS)
    held[key] = value
    try:
        _write(path, json.dumps(held, indent=2) + "\n")
    except OSError as error:
        raise NotSaved(
            f"{path.name} can't be written ({error.strerror}), so {key} {value!r} wasn't saved."
        ) from None


class Remember:
    """Writes each setting a reading changes, as it changes: give it the reading after
    every tick. A write that fails doesn't stop the reading; its message is kept as
    `problem`. The settings the reading started with aren't written, since they are the
    saved ones or `lector read`'s for one run."""

    def __init__(self, path: Path, settings: ReadingSettings) -> None:
        self._path = path
        # The reading starts with its speed snapped to a step, which isn't a change.
        self._last = replace(settings, speed=snap_speed(settings.speed))
        self.problem: str | None = None

    def __call__(self, reading: Reading) -> None:
        last, now = asdict(self._last), asdict(reading.settings)
        self._last = reading.settings
        for key, value in now.items():
            if value != last[key]:
                try:
                    save(self._path, key, value)
                except NotSaved as error:
                    self.problem = str(error)


def _problem(key: str, value: Any) -> str | None:
    """Why the file's value for `key` can't be used, or None if it can."""
    match key:
        case "voice":
            if not isinstance(value, str):
                return f"{value!r} isn't a voice's name"
            return voice_problem(value)
        case "speed":
            # JSON's true and false arrive as Python's bools, which are numbers to Python.
            if isinstance(value, bool) or not isinstance(value, int | float):
                return f"{value!r} isn't a number"
            return speed_problem(value)
        case _:
            return None if value in CHANGES else f"{value!r} isn't 'next' or 'now'"


class _Unusable(Exception):
    """The file is there, but Lector can't read settings from it."""


def _read(path: Path) -> dict[str, Any] | None:
    """What the file holds, or None when there's no file. Raises `_Unusable` with the
    reason when there's a file Lector can't read settings from."""
    try:
        held = json.loads(path.read_bytes())
    except FileNotFoundError:
        return None
    except OSError as error:
        raise _Unusable(f"{path.name} can't be read ({error.strerror})") from None
    except json.JSONDecodeError as error:
        raise _Unusable(f"{path.name} isn't valid JSON (line {error.lineno})") from None
    except UnicodeDecodeError:
        raise _Unusable(f"{path.name} isn't text") from None
    if not isinstance(held, dict):
        raise _Unusable(f"{path.name} doesn't hold a JSON object")
    return held


def _write(path: Path, text: str) -> None:
    """Replace the file in one step: the text is written to a new file beside it, which is
    then renamed over it, so a crash leaves the old file or the new, never half of one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
