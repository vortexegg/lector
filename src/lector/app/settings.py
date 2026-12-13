"""The settings Lector keeps between runs: the voice, the speed, and when changes apply.

They live in one JSON file that Lector writes, and the last value used wins. A file or a
value Lector can't use never stops it: that value takes its default, and a message says
why.
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from lector.core.session import MAX_SPEED, MIN_SPEED, ReadingSettings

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
