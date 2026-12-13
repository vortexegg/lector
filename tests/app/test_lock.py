import subprocess
import sys
from pathlib import Path

import pytest

from lector.app.lock import AlreadyReading, one_reading

# Holds the lock at the path given until it is killed.
HOLDER = (
    "import sys, time\n"
    "from pathlib import Path\n"
    "from lector.app.lock import one_reading\n"
    "with one_reading(Path(sys.argv[1])):\n"
    "    print('held', flush=True)\n"
    "    time.sleep(60)\n"
)


def test_a_second_reading_is_refused_while_the_first_holds_the_lock(tmp_path: Path) -> None:
    lock = tmp_path / "reading.lock"
    with (
        one_reading(lock),
        pytest.raises(AlreadyReading, match="already reading"),
        one_reading(lock),
    ):
        pass


def test_the_lock_is_free_once_its_reading_is_over(tmp_path: Path) -> None:
    lock = tmp_path / "reading.lock"
    with one_reading(lock):
        pass
    with one_reading(lock):
        pass


def test_the_lock_s_folder_is_made_when_it_is_missing(tmp_path: Path) -> None:
    lock = tmp_path / "Lector" / "reading.lock"
    with one_reading(lock):
        assert lock.exists()


def test_a_lock_whose_holder_died_is_free(tmp_path: Path) -> None:
    lock = tmp_path / "reading.lock"
    holder = subprocess.Popen(
        [sys.executable, "-c", HOLDER, str(lock)], stdout=subprocess.PIPE, text=True
    )
    try:
        assert holder.stdout is not None
        assert holder.stdout.readline() == "held\n"
        with pytest.raises(AlreadyReading), one_reading(lock):
            pass
    finally:
        holder.kill()
        holder.wait()
    with one_reading(lock):
        pass
