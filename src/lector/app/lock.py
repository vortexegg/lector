"""One reading at a time, across Lector's app and `lector read`, and one copy of the app.

Each is an advisory lock on a file. The system lets go of it when the process ends,
however it ends, so a crash never leaves it held.
"""

import fcntl
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

LOCKS = Path.home() / "Library" / "Application Support" / "Lector"
READING_LOCK = LOCKS / "reading.lock"
APP_LOCK = LOCKS / "app.lock"


class AlreadyReading(Exception):
    """Another reading holds the lock."""


class AlreadyRunning(Exception):
    """Another copy of the app holds its lock."""


@contextmanager
def one_reading(path: Path) -> Iterator[None]:
    """Hold the reading lock at `path` for the block, or raise `AlreadyReading` at once."""
    with _held(path, AlreadyReading("Lector is already reading a page.")):
        yield


@contextmanager
def one_app(path: Path) -> Iterator[None]:
    """Hold the app's lock at `path` for the block, or raise `AlreadyRunning` at once."""
    with _held(path, AlreadyRunning("Lector is already running.")):
        yield


@contextmanager
def _held(path: Path, refusal: Exception) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise refusal from None
        # Closing the file lets go of the lock.
        yield
