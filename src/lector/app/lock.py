"""One reading at a time, across Lector's app and `lector read`.

A reading holds an advisory lock on a file. The system lets go of it when the process
ends, however it ends, so a crash never leaves it held.
"""

import fcntl
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

READING_LOCK = Path.home() / "Library" / "Application Support" / "Lector" / "reading.lock"


class AlreadyReading(Exception):
    """Another reading holds the lock."""


@contextmanager
def one_reading(path: Path) -> Iterator[None]:
    """Hold the reading lock at `path` for the block, or raise `AlreadyReading` at once."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise AlreadyReading("Lector is already reading a page.") from None
        # Closing the file lets go of the lock.
        yield
