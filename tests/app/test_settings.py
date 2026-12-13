"""The settings file: what Lector reads from it, and what it writes."""

import errno
import json
import os
from pathlib import Path

import pytest

from lector.app import settings
from lector.app.settings import DEFAULTS, Loaded, NotSaved, load, save
from lector.core.session import ReadingSettings


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "settings.json"


def test_no_file_means_the_defaults(path: Path) -> None:
    assert load(path) == Loaded(ReadingSettings("af_heart", 1.0, "next"))


def test_the_file_holds_the_voice_the_speed_and_when_changes_apply(path: Path) -> None:
    path.write_text(json.dumps({"voice": "bf_emma", "speed": 1.25, "changes": "now"}))
    assert load(path) == Loaded(ReadingSettings("bf_emma", 1.25, "now"))


def test_a_setting_the_file_lacks_takes_its_default_and_a_key_it_does_not_know_is_ignored(
    path: Path,
) -> None:
    path.write_text(json.dumps({"speed": 1.5, "theme": "dark"}))
    assert load(path) == Loaded(ReadingSettings("af_heart", 1.5, "next"))


def test_a_whole_number_is_a_speed(path: Path) -> None:
    path.write_text(json.dumps({"speed": 2}))
    speed = load(path).settings.speed
    assert (speed, type(speed)) == (2.0, float)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ('{"speed": 3.0}', "speed 3.0 is outside 0.5 to 2.0, so 1.0 is used."),
        ('{"speed": NaN}', "speed nan is outside 0.5 to 2.0, so 1.0 is used."),
        ('{"speed": "fast"}', "speed 'fast' isn't a number, so 1.0 is used."),
        ('{"speed": true}', "speed True isn't a number, so 1.0 is used."),
        (
            '{"voice": "jf_alpha"}',
            "voice 'jf_alpha' isn't an American (a…) or British (b…) English voice,"
            " so 'af_heart' is used.",
        ),
        ('{"voice": 7}', "voice 7 isn't a voice's name, so 'af_heart' is used."),
        ('{"changes": "later"}', "changes 'later' isn't 'next' or 'now', so 'next' is used."),
    ],
)
def test_a_value_lector_cannot_use_takes_its_default_and_says_why(
    path: Path, text: str, problem: str
) -> None:
    path.write_text(text)
    assert load(path) == Loaded(DEFAULTS, (f"settings.json: {problem}",))


def test_only_the_value_lector_cannot_use_takes_its_default(path: Path) -> None:
    path.write_text(json.dumps({"voice": "bf_emma", "speed": 3.0, "changes": "now"}))
    assert load(path).settings == ReadingSettings("bf_emma", 1.0, "now")


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        (b'{\n  "speed": 1.5,\n}\n', "isn't valid JSON (line 2)"),
        (b'["af_heart", 1.5]', "doesn't hold a JSON object"),
        (b"\x80", "isn't text"),
    ],
)
def test_a_file_lector_cannot_read_means_the_defaults_and_says_why(
    path: Path, content: bytes, problem: str
) -> None:
    path.write_bytes(content)
    assert load(path) == Loaded(DEFAULTS, (f"settings.json {problem}, so the defaults are used.",))


def test_a_file_that_cannot_be_opened_means_the_defaults(path: Path) -> None:
    path.mkdir()
    problem = "settings.json can't be read (Is a directory), so the defaults are used."
    assert load(path) == Loaded(DEFAULTS, (problem,))


def test_a_change_with_no_file_writes_the_defaults_with_it(tmp_path: Path) -> None:
    # The folder isn't there either before the first change.
    path = tmp_path / "Lector" / "settings.json"
    save(path, "speed", 1.15)
    written = '{\n  "voice": "af_heart",\n  "speed": 1.15,\n  "changes": "next"\n}\n'
    assert path.read_text() == written


def test_a_change_rewrites_only_its_own_key_and_keeps_what_lector_cannot_use(
    path: Path,
) -> None:
    path.write_text(json.dumps({"theme": "dark", "speed": 3.0, "voice": "bf_emma"}))
    save(path, "voice", "am_adam")
    held = json.loads(path.read_text())
    assert list(held.items()) == [("theme", "dark"), ("speed", 3.0), ("voice", "am_adam")]


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        (b'{"speed": 1.5,}', "isn't valid JSON (line 1)"),
        (b"[]", "doesn't hold a JSON object"),
    ],
)
def test_a_file_lector_cannot_read_is_left_as_it_is(
    path: Path, content: bytes, problem: str
) -> None:
    path.write_bytes(content)
    with pytest.raises(NotSaved) as raised:
        save(path, "speed", 1.15)
    assert str(raised.value) == f"settings.json {problem}, so speed 1.15 wasn't saved."
    assert path.read_bytes() == content


def test_a_write_that_fails_leaves_the_file_as_it_was_and_nothing_beside_it(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path.write_text(json.dumps({"speed": 1.5}))
    before = path.read_bytes()

    def full(*_: object) -> None:
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

    # The new file is written beside the old, then renamed over it.
    monkeypatch.setattr(settings.os, "replace", full)
    with pytest.raises(NotSaved) as raised:
        save(path, "speed", 1.15)
    assert str(raised.value) == (
        "settings.json can't be written (No space left on device), so speed 1.15 wasn't saved."
    )
    assert path.read_bytes() == before
    assert list(path.parent.iterdir()) == [path]
