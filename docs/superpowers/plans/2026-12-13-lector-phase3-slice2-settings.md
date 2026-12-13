# Lector Phase 3 · Slice 2 — Saved settings: Implementation Plan

The voice, the speed and when changes apply move into one settings file that Lector writes, `~/Library/Application Support/Lector/settings.json`, and `lector read` starts from it: a speed changed with ⌥= during one run is where the next run starts, while the command line's `--voice`, `--speed` and `--changes` stay for that run only. A file or a value Lector can't use never stops a reading: that value takes its default and a line says why. The shortcuts are not in the file (owner, 2026-12-13, decision 1), the menu that changes settings is slice 10, the app that reads the file is slice 3, and notifications are slice 5.

Source of truth for the design is [the spec](../specs/2026-12-12-lector-phase-3-menu-bar-app-design.md) §4.1 (*The settings file*) and §4.2's invariants 1 and 8; the slice's scope is the Slice 2 entry in [the index](2026-12-12-lector-phase3-slices.md).

Branch: `phase3-slice2-settings`, off `main` at `4624f6f`; the spec, index and roadmap amendments for decision 1 are its first commit, `da64365`.

## Global constraints

- **Files touched, and only these:** `tests/app/test_settings.py` (new), `src/lector/app/settings.py` (new), `src/lector/cli.py`, `src/lector/core/session.py`, `tests/test_cli.py`. Then the agent's docs: this plan, the spec, the slice index.
- **Every task ends green on every gate** (`uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in the order each task lists them (tests first). Each change is shown as a diff against the file as the task before left it; a new file is shown whole. A file changed in more than one place is one whole-file Write, checked with `cmp` against the scratch-verified copy first.
- **No test reads or writes the real settings file.** `cli.SETTINGS_FILE` is pointed at a temporary folder in the CLI's fixture, and the settings tests take their path as an argument.
- **The owner's Safari is the owner's.** The `lector read` runs in Task 5 are the owner's, each step listed in the chat turn.

## Decisions made before planning

1. **The shortcuts are built in, not in the settings file** (owner, 2026-12-13). The settings file is Lector's to write: every setting in it is changed from the menu or the page, so none is ever changed by typing into the file. ⌃⌥L and ⌃⌥⌘L are built in until the shortcut recorder (roadmap, *Shortcut behaviour*) brings their setting and the menu item that changes it together. This drops the chord format and its parser from this slice and the key-code table from slice 4. The spec, the index and the roadmap were amended in `da64365`.
2. **A change to a file Lector can't read isn't written** (agent; stated with the owner's choice of decision 1). A file that isn't JSON, isn't text or doesn't hold an object can't have one key replaced without losing the rest, so the change holds for that reading only and a line says it wasn't saved; nothing in the file is lost (invariant 8). The spec's §4.1 says so since `da64365`.
3. **The module is `lector.app.settings`, beside `lector.app.lock`** (agent). It is outside `lector.core` (invariant 1), and both `lector read` and the app use it, as they do the lock. `SETTINGS_FILE` is a module constant, like `READING_LOCK`, and every function takes its path as an argument.
4. **The voice rule stays `lector read`'s, now shared by the file and the flags** (agent): a name starting with `a` or `b`, Kokoro's American and British pipelines. `voice_problem` and `speed_problem` move into the settings module, and the CLI's `--voice` and `--speed` use them, so the two never disagree; their messages are unchanged, so the CLI's tests are too. Checking a voice against the voices actually downloaded is slice 10's, which builds that list for the voice submenu.
5. **A speed between steps (1.13) is accepted, and the reading snaps it** (agent), as it does a `--speed` of 1.13 today. The session's `_snap_speed` becomes the public `snap_speed`, so that `Remember` can tell the snap at the start from a change and doesn't write 1.15 over a 1.13 nobody changed.
6. **A setting is written in the tick the reading changes it** (agent). `Remember` is given the reading after every tick, as the status line is, and writes each setting that differs from the tick before, re-reading the file each time and replacing only that key. The settings a run starts with are never written, so a `--speed` stays for that run only, while a ⌥= on top of it is the last value used and is written. Under `lector read` only the speed can change (voice changes from the page are the on-page controls phase's), but `Remember` watches all three, so the app can use it as it is in slice 3.
7. **What `lector read` says about the settings goes to standard error** (agent): what the file gets wrong before the reading starts, and a change that couldn't be saved after it ends, since a line printed mid-reading would break the status line. Each is one sentence naming `settings.json`, which the app's notifications (slice 5) can show as they are.
8. **A first change with no file writes the defaults with it** (spec §4.1's letter), so the file always shows all three settings.
9. **No library** (research pass, 2026-12-13). An atomic replace is the standard pattern: write a temporary file in the same folder, `fsync` it, and `os.replace` it over the old one, which is atomic on one file system; the `atomicwrites` package that wrapped it was archived by its author in 2022. Validating three fields doesn't earn a dependency such as pydantic. `tempfile.mkstemp` makes the file readable by the owner only (mode 0600), which suits a settings file.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `da64365` (a `git worktree` in the scratch directory, with `data/`, `wheels/` and `node_modules/` linked in, and `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`), task by task, each task's tests run red before its code. Each **Expected:** line was observed in that copy. The copy lacks this plan file, which `ruff format --check` counts, so the real tree's "files already formatted" is the scratch figure plus one, as the Expected lines below already give it.

Specifically checked, rather than assumed:

- **The gates at `4624f6f`** (on `main`, before the branch; `da64365` changes only docs that already existed): 643 passed and 16 expected failures, ruff clean, 79 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.
- **What Python's `json` does with a broken file:** a trailing comma on line 2 of a three-line file raises `JSONDecodeError` with `lineno` 2; the byte `\x80` raises `UnicodeDecodeError` from `json.loads` on bytes (hence "isn't text"); `NaN` parses to a float that fails the range check; `true` arrives as a bool, which Python counts as a number, so it is refused by name. Each is a test case.
- **Four mutations**, run with `PYTHONDONTWRITEBYTECODE=1 -p no:cacheprovider`: writing the file directly instead of through a renamed temporary file, and leaving the temporary file behind after a failed write, each fail `test_a_write_that_fails_leaves_the_file_as_it_was_and_nothing_beside_it`; dropping the snap from `Remember`'s starting settings fails `test_a_speed_the_reading_snaps_to_its_step_as_it_starts_is_not_a_change`; and giving `Remember` the saved settings instead of the run's fails `test_a_speed_given_on_the_command_line_is_not_saved`.
- **A page's ⌥= reaches the file through the real reader:** a scratch probe ran `host.read` with the test suite's `FakePage` pressing two `{"cmd": "speed", "delta": 0.05}` commands, `FakeSynth`, the suite's fake audio output and `Remember` as `after_tick`; the file then held `"speed": 1.1` with the defaults, and `problem` was None. The CLI's own tests stand in for `read`, so this is what shows the session's speed reaching `Remember` in the tick it changes.
- **No test touches the real home folder:** after the whole suite, `~/Library/Application Support/Lector` still held only `reading.lock`, from the owner's runs in slice 1.
- **`lector read --help`** prints `--voice VOICE  default: the voice last used`, `--speed SPEED  0.5 to 2.0, default: the speed last used` and `--changes {next,now}  … default: as last set`.
- **The scripts outside the gates are unaffected:** `scripts/smoke_safari.py` calls `read` with its own settings, and `scripts/check_offline.py` goes through `cli.main`, which now reads the owner's settings file, as a real run should; reading a file makes no network call.

---

## Task 1: Reading the settings file

`load` reads the file into the reading's settings: each setting the file lacks takes its default, a key it doesn't know is ignored, and a value or a whole file Lector can't use takes the default with a sentence saying why. The CLI's flag checks move into the module so the file and the flags follow one rule. Nothing reads the file yet; Task 4 makes `lector read` use it.

- [ ] **Step 1: Write the failing tests** in `tests/app/test_settings.py` (new)

```python
"""The settings file: what Lector reads from it."""

import json
from pathlib import Path

import pytest

from lector.app.settings import DEFAULTS, Loaded, load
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
```

- [ ] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_settings.py -q`
Expected: FAIL at collection, `ModuleNotFoundError: No module named 'lector.app.settings'`

- [ ] **Step 3: Implement** in `src/lector/app/settings.py` (new), then `src/lector/cli.py`

```python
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
```

The CLI's `--voice` and `--speed` now use the module's rules, with the same messages:

```diff
diff --git a/src/lector/cli.py b/src/lector/cli.py
index a660183..2e4ea0e 100644
--- a/src/lector/cli.py
+++ b/src/lector/cli.py
@@ -12,14 +12,12 @@ from sounddevice import PortAudioError
 
 from lector.app.host import read
 from lector.app.lock import READING_LOCK, AlreadyReading, one_reading
+from lector.app.settings import speed_problem, voice_problem
 from lector.core.engine import KokoroNotDownloaded, KokoroSynth
 from lector.core.session import MAX_SPEED, MIN_SPEED, Reading, ReadingSettings
 from lector.safari.bridge import SafariError, SafariTab
 from lector.safari.contract import ContractError
 
-# Kokoro has a pipeline for American ("a") and British ("b") English only, and a voice's
-# name starts with the letter of its pipeline.
-LANGUAGES = ("a", "b")
 # What torch says about its own internals while Kokoro loads, none of it ours to act on:
 # three warnings, and a log line about a feature macOS lacks.
 _LOAD_WARNINGS = (
@@ -152,10 +150,8 @@ class StatusLine:
 
 
 def _voice(name: str) -> str:
-    if name[:1] not in LANGUAGES:
-        raise argparse.ArgumentTypeError(
-            f"{name!r} isn't an American (a…) or British (b…) English voice"
-        )
+    if (problem := voice_problem(name)) is not None:
+        raise argparse.ArgumentTypeError(problem)
     return name
 
 
@@ -164,8 +160,8 @@ def _speed(text: str) -> float:
         speed = float(text)
     except ValueError:
         raise argparse.ArgumentTypeError(f"{text!r} isn't a number") from None
-    if not MIN_SPEED <= speed <= MAX_SPEED:
-        raise argparse.ArgumentTypeError(f"{speed} is outside {MIN_SPEED} to {MAX_SPEED}")
+    if (problem := speed_problem(speed)) is not None:
+        raise argparse.ArgumentTypeError(problem)
     return speed
 
 
```

- [ ] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 659 passed and 16 xfailed (the verdict test's known list); ruff "All checks passed!"; 82 files already formatted (81 in scratch, plus this plan); basedpyright 0 errors, 0 warnings, 0 notes; tsc clean; Biome "Checked 17 files".

- [ ] **Step 5: Commit (owner)** — `Read the voice, speed and when changes apply from a settings file, with the default and a reason for anything it gets wrong`

## Task 2: Writing one setting

`save` writes one setting and keeps everything else the file holds, a key Lector doesn't know or a value it can't use included; with no file, it writes the defaults with the change. The new text is written to a temporary file beside the old one and renamed over it, so a crash leaves the old file or the new one. A file Lector can't read, or a write that fails, raises `NotSaved` and leaves the file as it was. Nothing calls `save` yet.

- [ ] **Step 1: Write the failing tests** in `tests/app/test_settings.py`

```diff
diff --git a/tests/app/test_settings.py b/tests/app/test_settings.py
index 31d8cfb..7d746ad 100644
--- a/tests/app/test_settings.py
+++ b/tests/app/test_settings.py
@@ -1,11 +1,14 @@
-"""The settings file: what Lector reads from it."""
+"""The settings file: what Lector reads from it, and what it writes."""
 
+import errno
 import json
+import os
 from pathlib import Path
 
 import pytest
 
-from lector.app.settings import DEFAULTS, Loaded, load
+from lector.app import settings
+from lector.app.settings import DEFAULTS, Loaded, NotSaved, load, save
 from lector.core.session import ReadingSettings
 
 
@@ -83,3 +86,57 @@ def test_a_file_that_cannot_be_opened_means_the_defaults(path: Path) -> None:
     path.mkdir()
     problem = "settings.json can't be read (Is a directory), so the defaults are used."
     assert load(path) == Loaded(DEFAULTS, (problem,))
+
+
+def test_a_change_with_no_file_writes_the_defaults_with_it(tmp_path: Path) -> None:
+    # The folder isn't there either before the first change.
+    path = tmp_path / "Lector" / "settings.json"
+    save(path, "speed", 1.15)
+    written = '{\n  "voice": "af_heart",\n  "speed": 1.15,\n  "changes": "next"\n}\n'
+    assert path.read_text() == written
+
+
+def test_a_change_rewrites_only_its_own_key_and_keeps_what_lector_cannot_use(
+    path: Path,
+) -> None:
+    path.write_text(json.dumps({"theme": "dark", "speed": 3.0, "voice": "bf_emma"}))
+    save(path, "voice", "am_adam")
+    held = json.loads(path.read_text())
+    assert list(held.items()) == [("theme", "dark"), ("speed", 3.0), ("voice", "am_adam")]
+
+
+@pytest.mark.parametrize(
+    ("content", "problem"),
+    [
+        (b'{"speed": 1.5,}', "isn't valid JSON (line 1)"),
+        (b"[]", "doesn't hold a JSON object"),
+    ],
+)
+def test_a_file_lector_cannot_read_is_left_as_it_is(
+    path: Path, content: bytes, problem: str
+) -> None:
+    path.write_bytes(content)
+    with pytest.raises(NotSaved) as raised:
+        save(path, "speed", 1.15)
+    assert str(raised.value) == f"settings.json {problem}, so speed 1.15 wasn't saved."
+    assert path.read_bytes() == content
+
+
+def test_a_write_that_fails_leaves_the_file_as_it_was_and_nothing_beside_it(
+    path: Path, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    path.write_text(json.dumps({"speed": 1.5}))
+    before = path.read_bytes()
+
+    def full(*_: object) -> None:
+        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
+
+    # The new file is written beside the old, then renamed over it.
+    monkeypatch.setattr(settings.os, "replace", full)
+    with pytest.raises(NotSaved) as raised:
+        save(path, "speed", 1.15)
+    assert str(raised.value) == (
+        "settings.json can't be written (No space left on device), so speed 1.15 wasn't saved."
+    )
+    assert path.read_bytes() == before
+    assert list(path.parent.iterdir()) == [path]
```

- [ ] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_settings.py -q`
Expected: FAIL at collection, `ImportError: cannot import name 'NotSaved' from 'lector.app.settings'`

- [ ] **Step 3: Implement** in `src/lector/app/settings.py`

```diff
diff --git a/src/lector/app/settings.py b/src/lector/app/settings.py
index 3e9da53..c8ac5f4 100644
--- a/src/lector/app/settings.py
+++ b/src/lector/app/settings.py
@@ -1,11 +1,14 @@
 """The settings Lector keeps between runs: the voice, the speed, and when changes apply.
 
-They live in one JSON file that Lector writes, and the last value used wins. A file or a
-value Lector can't use never stops it: that value takes its default, and a message says
-why.
+They live in one JSON file that Lector writes, and the last value used wins. A change
+reads the file again and replaces only its own key, so a value written meanwhile, by the
+app, `lector read` or the owner, stays as it is. A file or a value Lector can't use never
+stops it: that value takes its default, and a message says why.
 """
 
 import json
+import os
+import tempfile
 from dataclasses import asdict, dataclass
 from pathlib import Path
 from typing import Any
@@ -27,6 +30,10 @@ class Loaded:
     problems: tuple[str, ...] = ()
 
 
+class NotSaved(Exception):
+    """A setting wasn't written, and the file is as it was."""
+
+
 def voice_problem(name: str) -> str | None:
     """Why `name` can't be a voice's name, or None if it can."""
     if name[:1] not in LANGUAGES:
@@ -63,6 +70,25 @@ def load(path: Path) -> Loaded:
     return Loaded(ReadingSettings(**values), tuple(problems))
 
 
+def save(path: Path, key: str, value: object) -> None:
+    """Write one setting, keeping everything else the file holds as it is; with no file,
+    the defaults are written with it. Raises `NotSaved`, with the file untouched, when the
+    file can't be read or written."""
+    try:
+        held = _read(path)
+    except _Unusable as error:
+        raise NotSaved(f"{error}, so {key} {value!r} wasn't saved.") from None
+    if held is None:
+        held = asdict(DEFAULTS)
+    held[key] = value
+    try:
+        _write(path, json.dumps(held, indent=2) + "\n")
+    except OSError as error:
+        raise NotSaved(
+            f"{path.name} can't be written ({error.strerror}), so {key} {value!r} wasn't saved."
+        ) from None
+
+
 def _problem(key: str, value: Any) -> str | None:
     """Why the file's value for `key` can't be used, or None if it can."""
     match key:
@@ -99,3 +125,19 @@ def _read(path: Path) -> dict[str, Any] | None:
     if not isinstance(held, dict):
         raise _Unusable(f"{path.name} doesn't hold a JSON object")
     return held
+
+
+def _write(path: Path, text: str) -> None:
+    """Replace the file in one step: the text is written to a new file beside it, which is
+    then renamed over it, so a crash leaves the old file or the new, never half of one."""
+    path.parent.mkdir(parents=True, exist_ok=True)
+    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
+    try:
+        with os.fdopen(handle, "w", encoding="utf-8") as file:
+            file.write(text)
+            file.flush()
+            os.fsync(file.fileno())
+        os.replace(temporary, path)
+    except BaseException:
+        Path(temporary).unlink(missing_ok=True)
+        raise
```

- [ ] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 664 passed and 16 xfailed (the verdict test's known list); ruff "All checks passed!"; 82 files already formatted (81 in scratch, plus this plan); basedpyright 0 errors, 0 warnings, 0 notes; tsc clean; Biome "Checked 17 files".

- [ ] **Step 5: Commit (owner)** — `Write one setting at a time, keeping the rest of the file, through a temporary file renamed over it`

## Task 3: Writing what a reading changes, as it changes

`Remember` is given the reading after every tick and writes each setting that changed since the tick before. A write that fails is kept as `problem` rather than raised, since an exception out of a tick ends the reading. The settings the reading started with are never written. The session's `_snap_speed` becomes public `snap_speed` (decision 5), so the snap at the start isn't taken for a change; its other three uses are renamed with it.

- [ ] **Step 1: Write the failing tests** in `tests/app/test_settings.py`

```diff
diff --git a/tests/app/test_settings.py b/tests/app/test_settings.py
index 7d746ad..e406a75 100644
--- a/tests/app/test_settings.py
+++ b/tests/app/test_settings.py
@@ -1,15 +1,16 @@
-"""The settings file: what Lector reads from it, and what it writes."""
+"""The settings file: what Lector reads from it, what it writes, and when."""
 
 import errno
 import json
 import os
+from dataclasses import replace
 from pathlib import Path
 
 import pytest
 
 from lector.app import settings
-from lector.app.settings import DEFAULTS, Loaded, NotSaved, load, save
-from lector.core.session import ReadingSettings
+from lector.app.settings import DEFAULTS, Loaded, NotSaved, Remember, load, save
+from lector.core.session import Reading, ReadingSettings, Sentence, start
 
 
 @pytest.fixture
@@ -140,3 +141,45 @@ def test_a_write_that_fails_leaves_the_file_as_it_was_and_nothing_beside_it(
     )
     assert path.read_bytes() == before
     assert list(path.parent.iterdir()) == [path]
+
+
+SENTENCES = (Sentence("One.", 0), Sentence("Two.", 1))
+
+
+def reading(settings: ReadingSettings) -> Reading:
+    return Reading(SENTENCES, settings)
+
+
+def test_a_speed_the_reading_changes_is_written_when_it_changes(path: Path) -> None:
+    remember = Remember(path, DEFAULTS)
+    remember(reading(DEFAULTS))
+    assert not path.exists()
+    remember(reading(replace(DEFAULTS, speed=1.05)))
+    assert load(path) == Loaded(ReadingSettings("af_heart", 1.05, "next"))
+
+
+def test_only_what_the_reading_changed_is_written(path: Path) -> None:
+    # Started with `lector read --speed 1.5`, which is for that run only.
+    started = replace(DEFAULTS, speed=1.5)
+    remember = Remember(path, started)
+    remember(reading(started))
+    assert not path.exists()
+    remember(reading(replace(started, voice="bf_emma")))
+    assert load(path) == Loaded(ReadingSettings("bf_emma", 1.0, "next"))
+
+
+def test_a_speed_the_reading_snaps_to_its_step_as_it_starts_is_not_a_change(path: Path) -> None:
+    started = replace(DEFAULTS, speed=1.13)
+    remember = Remember(path, started)
+    first, _ = start(SENTENCES, started)
+    remember(first)
+    assert (first.settings.speed, path.exists()) == (1.15, False)
+
+
+def test_a_change_that_cannot_be_saved_is_kept_as_the_problem_not_raised(path: Path) -> None:
+    path.write_text("{")
+    remember = Remember(path, DEFAULTS)
+    remember(reading(replace(DEFAULTS, speed=1.05)))
+    problem = "settings.json isn't valid JSON (line 1), so speed 1.05 wasn't saved."
+    assert remember.problem == problem
+    assert path.read_text() == "{"
```

- [ ] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_settings.py -q`
Expected: FAIL at collection, `ImportError: cannot import name 'Remember' from 'lector.app.settings'`

- [ ] **Step 3: Implement** in `src/lector/core/session.py`, then `src/lector/app/settings.py`

```diff
diff --git a/src/lector/core/session.py b/src/lector/core/session.py
index 764ecd3..dac2dcd 100644
--- a/src/lector/core/session.py
+++ b/src/lector/core/session.py
@@ -208,7 +208,7 @@ def start(
 ) -> tuple[Reading, tuple[Action, ...]]:
     if not sentences:
         raise ValueError("a reading needs at least one sentence")
-    snapped = replace(settings, speed=_snap_speed(settings.speed))
+    snapped = replace(settings, speed=snap_speed(settings.speed))
     reading = Reading(sentences=sentences, settings=snapped)
     return reading, (_wanted(reading),)
 
@@ -267,10 +267,10 @@ def _command(
                 return replace(after, status="playing"), (*actions, Resume())
             return after, actions
         case ChangeSpeed(delta):
-            speed = _snap_speed(reading.settings.speed + delta)
+            speed = snap_speed(reading.settings.speed + delta)
             return _change(reading, replace(reading.settings, speed=speed))
         case SetSpeed(value):
-            return _change(reading, replace(reading.settings, speed=_snap_speed(value)))
+            return _change(reading, replace(reading.settings, speed=snap_speed(value)))
         case SetVoice(voice):
             return _change(reading, replace(reading.settings, voice=voice))
         case StopReading():
@@ -292,7 +292,7 @@ def _change(reading: Reading, settings: ReadingSettings) -> tuple[Reading, tuple
     return after, ()
 
 
-def _snap_speed(speed: float) -> float:
+def snap_speed(speed: float) -> float:
     """Round to the nearest 0.05 and clamp to the speed limits. Dividing by 20 keeps each
     step exact, where multiplying by 0.05 gives 23 * 0.05 == 1.1500000000000001."""
     return min(MAX_SPEED, max(MIN_SPEED, round(speed * 20) / 20))
```

```diff
diff --git a/src/lector/app/settings.py b/src/lector/app/settings.py
index c8ac5f4..b012f9f 100644
--- a/src/lector/app/settings.py
+++ b/src/lector/app/settings.py
@@ -9,11 +9,11 @@ stops it: that value takes its default, and a message says why.
 import json
 import os
 import tempfile
-from dataclasses import asdict, dataclass
+from dataclasses import asdict, dataclass, replace
 from pathlib import Path
 from typing import Any
 
-from lector.core.session import MAX_SPEED, MIN_SPEED, ReadingSettings
+from lector.core.session import MAX_SPEED, MIN_SPEED, Reading, ReadingSettings, snap_speed
 
 SETTINGS_FILE = Path.home() / "Library" / "Application Support" / "Lector" / "settings.json"
 DEFAULTS = ReadingSettings(voice="af_heart", speed=1.0, changes="next")
@@ -89,6 +89,29 @@ def save(path: Path, key: str, value: object) -> None:
         ) from None
 
 
+class Remember:
+    """Writes each setting a reading changes, as it changes: give it the reading after
+    every tick. A write that fails doesn't stop the reading; its message is kept as
+    `problem`. The settings the reading started with aren't written, since they are the
+    saved ones or `lector read`'s for one run."""
+
+    def __init__(self, path: Path, settings: ReadingSettings) -> None:
+        self._path = path
+        # The reading starts with its speed snapped to a step, which isn't a change.
+        self._last = replace(settings, speed=snap_speed(settings.speed))
+        self.problem: str | None = None
+
+    def __call__(self, reading: Reading) -> None:
+        last, now = asdict(self._last), asdict(reading.settings)
+        self._last = reading.settings
+        for key, value in now.items():
+            if value != last[key]:
+                try:
+                    save(self._path, key, value)
+                except NotSaved as error:
+                    self.problem = str(error)
+
+
 def _problem(key: str, value: Any) -> str | None:
     """Why the file's value for `key` can't be used, or None if it can."""
     match key:
```

- [ ] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 668 passed and 16 xfailed (the verdict test's known list); ruff "All checks passed!"; 82 files already formatted (81 in scratch, plus this plan); basedpyright 0 errors, 0 warnings, 0 notes; tsc clean; Biome "Checked 17 files".

- [ ] **Step 5: Commit (owner)** — `Save each setting a reading changes in the tick it changes, but not the ones it started with`

## Task 4: `lector read` starts from the saved settings and saves a speed change

`lector read` loads the file once it holds the reading lock, says what the file gets wrong, lays the command line's settings over the saved ones, and hands `Remember` the reading after every tick beside the status line. `parse_args` now answers only the settings given, by name, so one not given falls back to the file. A change that couldn't be saved is said after the reading ends.

- [ ] **Step 1: Write the failing tests** in `tests/test_cli.py`

```diff
diff --git a/tests/test_cli.py b/tests/test_cli.py
index aee8c04..c71ec20 100644
--- a/tests/test_cli.py
+++ b/tests/test_cli.py
@@ -1,4 +1,5 @@
 import io
+import json
 import subprocess
 import sys
 from collections.abc import Callable
@@ -11,6 +12,7 @@ from sounddevice import PortAudioError
 from lector import cli
 from lector.app.lock import one_reading
 from lector.app.reader import Ended, Reason
+from lector.app.settings import DEFAULTS, Loaded, load
 from lector.cli import StatusLine, main, parse_args, status_line
 from lector.core.engine import FakeSynth, KokoroNotDownloaded, Synth
 from lector.core.session import Reading, ReadingSettings, Rendition, Sentence
@@ -77,12 +79,12 @@ def test_no_status_line_is_drawn_when_the_output_is_not_a_terminal() -> None:
 
 
 def test_read_takes_the_voice_the_speed_and_when_changes_apply() -> None:
-    settings = parse_args(["read", "--voice", "bf_emma", "--speed", "1.25", "--changes", "now"])
-    assert settings == ReadingSettings("bf_emma", 1.25, "now")
+    given = parse_args(["read", "--voice", "bf_emma", "--speed", "1.25", "--changes", "now"])
+    assert given == {"voice": "bf_emma", "speed": 1.25, "changes": "now"}
 
 
-def test_read_has_defaults() -> None:
-    assert parse_args(["read"]) == ReadingSettings("af_heart", 1.0, "next")
+def test_read_leaves_out_what_it_is_not_given() -> None:
+    assert parse_args(["read", "--speed", "1.25"]) == {"speed": 1.25}
 
 
 @pytest.mark.parametrize(
@@ -133,6 +135,8 @@ class Lector:
     tab: FakeTab = field(default_factory=FakeTab)
     ended: Ended | BaseException = field(default_factory=lambda: Ended("finished"))
     voice: Synth | BaseException = field(default_factory=FakeSynth)
+    # The speed after each tick of the reading, as ⌥= and ⌥− change it.
+    speeds: tuple[float, ...] = ()
     calls: list[tuple[object, ...]] = field(default_factory=list)
 
     def front(self) -> FakeTab:
@@ -154,6 +158,9 @@ class Lector:
         after_tick: Callable[[Reading], None] | None = None,
     ) -> Ended:
         self.calls.append(("read", sentences, settings, after_tick is not None))
+        if after_tick is not None:
+            for speed in self.speeds:
+                after_tick(Reading(sentences, replace(settings, speed=speed)))
         if isinstance(self.ended, BaseException):
             raise self.ended
         return self.ended
@@ -163,6 +170,7 @@ class Lector:
 def lector(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Lector:
     stand_in = Lector()
     monkeypatch.setattr(cli, "READING_LOCK", tmp_path / "reading.lock")
+    monkeypatch.setattr(cli, "SETTINGS_FILE", tmp_path / "settings.json")
     monkeypatch.setattr(cli.SafariTab, "front", lambda: stand_in.front())
     monkeypatch.setattr(cli, "load_voice", stand_in.load_voice)
     monkeypatch.setattr(cli, "read", stand_in.read)
@@ -178,6 +186,62 @@ def test_read_reads_the_front_tab_with_the_settings_given(lector: Lector) -> Non
     assert lector.tab.log == ["start", "destroy"]
 
 
+SAVED = {"voice": "bf_emma", "speed": 1.5, "changes": "now"}
+
+
+def test_read_starts_from_the_saved_settings(lector: Lector) -> None:
+    cli.SETTINGS_FILE.write_text(json.dumps(SAVED))
+    assert main(["read"]) == 0
+    assert lector.calls == [
+        ("load_voice", "bf_emma"),
+        ("read", ARTICLE, ReadingSettings("bf_emma", 1.5, "now"), True),
+    ]
+
+
+def test_the_command_line_wins_over_the_saved_settings_for_this_run_only(lector: Lector) -> None:
+    cli.SETTINGS_FILE.write_text(json.dumps(SAVED))
+    assert main(["read", "--speed", "1.25"]) == 0
+    assert lector.calls[-1] == ("read", ARTICLE, ReadingSettings("bf_emma", 1.25, "now"), True)
+    assert json.loads(cli.SETTINGS_FILE.read_text()) == SAVED
+
+
+def test_a_speed_changed_during_the_reading_is_where_the_next_one_starts(lector: Lector) -> None:
+    lector.speeds = (1.0, 1.05, 1.1)
+    assert main(["read"]) == 0
+    assert load(cli.SETTINGS_FILE) == Loaded(ReadingSettings("af_heart", 1.1, "next"))
+
+
+def test_a_speed_given_on_the_command_line_is_not_saved(lector: Lector) -> None:
+    lector.speeds = (1.5,)
+    assert main(["read", "--speed", "1.5"]) == 0
+    assert not cli.SETTINGS_FILE.exists()
+
+
+def test_what_the_saved_settings_get_wrong_is_said_and_the_default_used(
+    lector: Lector, capsys: pytest.CaptureFixture[str]
+) -> None:
+    cli.SETTINGS_FILE.write_text(json.dumps({"speed": 3.0}))
+    assert main(["read"]) == 0
+    problem = "settings.json: speed 3.0 is outside 0.5 to 2.0, so 1.0 is used.\n"
+    assert capsys.readouterr().err == problem
+    assert lector.calls[-1] == ("read", ARTICLE, DEFAULTS, True)
+
+
+def test_a_change_that_cannot_be_saved_is_said_after_the_reading(
+    lector: Lector, capsys: pytest.CaptureFixture[str]
+) -> None:
+    cli.SETTINGS_FILE.write_text("{")
+    lector.speeds = (1.05,)
+    assert main(["read"]) == 0
+    out, err = capsys.readouterr()
+    assert out.endswith("Finished.\n")
+    assert err == (
+        "settings.json isn't valid JSON (line 1), so the defaults are used.\n"
+        "settings.json isn't valid JSON (line 1), so speed 1.05 wasn't saved.\n"
+    )
+    assert cli.SETTINGS_FILE.read_text() == "{"
+
+
 @pytest.mark.parametrize(
     ("reason", "status", "said"),
     [
```

- [ ] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/test_cli.py -q`
Expected: FAIL, 2 failed, 13 passed, 20 errors: every test using the `lector` fixture errors with `AttributeError: <module 'lector.cli' …> has no attribute 'SETTINGS_FILE'`, and the two `parse_args` tests fail because it still answers a `ReadingSettings`.

- [ ] **Step 3: Implement** in `src/lector/cli.py`

```diff
diff --git a/src/lector/cli.py b/src/lector/cli.py
index 2e4ea0e..190e7d6 100644
--- a/src/lector/cli.py
+++ b/src/lector/cli.py
@@ -1,18 +1,30 @@
-"""`lector read`: reads the front Safari tab aloud, with a status line in the terminal."""
+"""`lector read`: reads the front Safari tab aloud, with a status line in the terminal.
+
+It starts from the saved settings, and a speed changed during the reading is saved for
+the next. The settings given on the command line are for that run only.
+"""
 
 import argparse
 import logging
 import re
 import sys
 import warnings
-from collections.abc import Sequence
-from typing import TextIO
+from collections.abc import Callable, Sequence
+from dataclasses import replace
+from typing import Any, TextIO
 
 from sounddevice import PortAudioError
 
 from lector.app.host import read
 from lector.app.lock import READING_LOCK, AlreadyReading, one_reading
-from lector.app.settings import speed_problem, voice_problem
+from lector.app.settings import (
+    CHANGES,
+    SETTINGS_FILE,
+    Remember,
+    load,
+    speed_problem,
+    voice_problem,
+)
 from lector.core.engine import KokoroNotDownloaded, KokoroSynth
 from lector.core.session import MAX_SPEED, MIN_SPEED, Reading, ReadingSettings
 from lector.safari.bridge import SafariError, SafariTab
@@ -38,18 +50,32 @@ _INTERRUPTED = 130
 
 def main(argv: Sequence[str] | None = None) -> int:
     """`lector read`: read the front Safari tab aloud. Answers the exit status."""
-    settings = parse_args(argv)
+    given = parse_args(argv)
     try:
         # One page is read at a time, by the app or here.
         with one_reading(READING_LOCK):
-            return _read(settings)
+            loaded = load(SETTINGS_FILE)
+            for problem in loaded.problems:
+                print(problem, file=sys.stderr)
+            settings = replace(loaded.settings, **given)
+            remember = Remember(SETTINGS_FILE, settings)
+            exit_status = _read(settings, remember)
+            if remember.problem is not None:
+                print(remember.problem, file=sys.stderr)
+            return exit_status
     except AlreadyReading as error:
         return _failed(str(error))
 
 
-def _read(settings: ReadingSettings) -> int:
-    """Read the front Safari tab with these settings. Answers the exit status."""
+def _read(settings: ReadingSettings, remember: Callable[[Reading], None]) -> int:
+    """Read the front Safari tab with these settings, giving `remember` the reading after
+    every tick. Answers the exit status."""
     status = StatusLine(sys.stdout)
+
+    def after_tick(reading: Reading) -> None:
+        status.draw(reading)
+        remember(reading)
+
     tab: SafariTab | None = None
     try:
         # The tab is found before the voice loads, so it's the one in front when the
@@ -60,7 +86,7 @@ def _read(settings: ReadingSettings) -> int:
             return _failed("Nothing to read on this page.")
         print(f"Found {len(sentences)} sentences. Loading the voice…", flush=True)
         synth = load_voice(settings.voice)
-        ended = read(tab, synth, sentences, settings, after_tick=status.draw)
+        ended = read(tab, synth, sentences, settings, after_tick=after_tick)
     except KeyboardInterrupt:
         status.end()
         print(_ENDINGS["interrupted"])
@@ -91,24 +117,25 @@ def load_voice(voice: str) -> KokoroSynth:
         return KokoroSynth(voice)
 
 
-def parse_args(argv: Sequence[str] | None = None) -> ReadingSettings:
-    """The reading's settings from the command line. Exits with a usage message, status 2,
-    for anything it can't use."""
+def parse_args(argv: Sequence[str] | None = None) -> dict[str, Any]:
+    """The settings given on the command line, by name; one not given is left out, so the
+    saved one is used. Exits with a usage message, status 2, for anything it can't use."""
     parser = argparse.ArgumentParser(prog="lector", description="Reads Safari articles aloud.")
     commands = parser.add_subparsers(dest="command", required=True)
     command = commands.add_parser("read", help="read the front Safari tab aloud")
-    command.add_argument("--voice", type=_voice, default="af_heart", help="default: af_heart")
+    command.add_argument("--voice", type=_voice, help="default: the voice last used")
     command.add_argument(
-        "--speed", type=_speed, default=1.0, help=f"{MIN_SPEED} to {MAX_SPEED}, default: 1.0"
+        "--speed", type=_speed, help=f"{MIN_SPEED} to {MAX_SPEED}, default: the speed last used"
     )
     command.add_argument(
         "--changes",
-        choices=("next", "now"),
-        default="next",
-        help="a speed change applies from the next sentence, or now by restarting this one",
+        choices=CHANGES,
+        help="a speed change applies from the next sentence, or now by restarting this one;"
+        " default: as last set",
     )
     args = parser.parse_args(argv)
-    return ReadingSettings(args.voice, args.speed, args.changes)
+    given = {"voice": args.voice, "speed": args.speed, "changes": args.changes}
+    return {name: value for name, value in given.items() if value is not None}
 
 
 def status_line(reading: Reading) -> str:
```

- [ ] **Step 4: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: 674 passed and 16 xfailed (the verdict test's known list); ruff "All checks passed!"; 82 files already formatted (81 in scratch, plus this plan); basedpyright 0 errors, 0 warnings, 0 notes; tsc clean; Biome "Checked 17 files".

- [ ] **Step 5: Commit (owner)** — `Start lector read from the saved settings, keep its flags to the run, and save a speed changed during it`

## Task 5: Close out the slice

- [ ] Review the slice's diffs end to end (agent)
- [ ] The owner's check in their Safari, each step listed in the chat turn: with no settings file yet, `uv run lector read` on an article starts at 1.00×; ⌥= twice shows 1.10× from the next sentence; Ctrl-C; the file holds `"speed": 1.1` with the voice and when changes apply; a second `uv run lector read` starts at 1.10×; `uv run lector read --speed 1.5` starts at 1.50× and, stopped with no key pressed, leaves the file at 1.1 (owner)
- [ ] Amend the spec where the plan deviated from its letter: §4.1's settings bullets with what was built (agent)
- [ ] Write the slice index's Result note and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase3-slice2-settings`

## Done when

A speed changed with ⌥= in one `lector read` run is where the next run starts, in the owner's Safari, and a `--speed` given on the command line isn't saved; all gates green (674 passed and 16 expected failures, ruff clean, 82 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files).

## Self-review

**Spec coverage (§4.1, *The settings file*).** Lector writes the file (decision 1) · one value per setting, last used wins: Tasks 3 and 4 · a change during a reading from the page written when made: Tasks 3 and 4 (the menu's, slice 10) · `lector read` starts from the file, its flags for that run only: Task 4 · a change re-reads the file and writes only its key, keeping what the app can't use: Task 2 · the app reads the file at start and at each reading's start: slice 3, with `load` · no shortcuts in the file: decision 1 · missing file means the defaults, written on the first change: Tasks 1 and 2 · a missing key takes its default, an unknown key is ignored: Task 1 · an unreadable file or a bad value never stops it, the default and a message: Task 1 (the message is a line on standard error here, a notification in slice 5) · a change to an unreadable file isn't written: Tasks 2 and 3 · written through a temporary file and a rename: Task 2 · new keys without a version number: unknown keys are kept on every write (Task 2). Invariant 1: `lector.core` gains only the public name `snap_speed`, and the import-boundary test still passes. Invariant 8: Tasks 1 and 2.

**Placeholders:** none; every step's code and expected output are the scratch run's.

**Names across tasks:** `SETTINGS_FILE`, `DEFAULTS`, `LANGUAGES`, `CHANGES`, `Loaded`, `NotSaved`, `load`, `save`, `Remember`, `voice_problem`, `speed_problem` and `snap_speed` are spelled the same in every task and test. `parse_args` changes its answer from `ReadingSettings` to a dict of the settings given; its only callers are `main` and `tests/test_cli.py`.

**Homed elsewhere:** checking a voice against the downloaded voices, slice 10 (decision 4); the app's reading of the file and its use of `Remember` for the page's ⌥=, slice 3; the problems as notifications, slice 5; the shortcuts' setting, the roadmap's shortcut recorder (decision 1).
