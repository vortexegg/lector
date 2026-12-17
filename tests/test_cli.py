import io
import json
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

import pytest
from sounddevice import PortAudioError

from lector import cli
from lector.app.control import Control
from lector.app.lock import one_app, one_reading
from lector.app.menu import status_line
from lector.app.reader import Ended, Reason
from lector.app.settings import DEFAULTS, Loaded, load
from lector.cli import StatusLine, main, parse_args
from lector.core.engine import FakeSynth, KokoroNotDownloaded, Synth
from lector.core.session import Reading, ReadingSettings, Rendition, Sentence
from lector.safari.bridge import SafariError
from lector.safari.contract import ContractError, InitAnswer, TickState, parse_init

SENTENCES = tuple(Sentence(f"Sentence {i}.", i) for i in range(307))
SETTINGS = ReadingSettings("af_heart", 1.1)


def playing(current: int = 11, settings: ReadingSettings = SETTINGS) -> Reading:
    loaded = Rendition(current, SETTINGS.voice, SETTINGS.speed)
    return Reading(SENTENCES, settings, current, "playing", loaded)


class Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_the_status_line_counts_sentences_from_one() -> None:
    assert status_line(playing()) == "sentence 12 of 307 · 1.10× · af_heart"


def test_the_status_line_says_when_the_reading_is_paused() -> None:
    reading = replace(playing(), status="paused")
    assert status_line(reading) == "sentence 12 of 307 · 1.10× · af_heart · paused"


def test_the_status_line_marks_a_speed_waiting_for_the_next_sentence() -> None:
    reading = playing(settings=replace(SETTINGS, speed=1.15))
    assert status_line(reading) == "sentence 12 of 307 · 1.10× → 1.15× · af_heart"


def test_the_status_line_marks_a_voice_waiting_for_the_next_sentence() -> None:
    reading = playing(settings=replace(SETTINGS, voice="bf_emma"))
    assert status_line(reading) == "sentence 12 of 307 · 1.10× · af_heart → bf_emma"


def test_nothing_is_pending_while_the_sentence_is_being_made() -> None:
    reading = replace(playing(settings=replace(SETTINGS, speed=1.15)), loaded=None)
    assert status_line(reading) == "sentence 12 of 307 · 1.15× · af_heart"


def test_the_status_line_is_redrawn_in_place_only_when_it_changes() -> None:
    out = Terminal()
    status = StatusLine(out)
    status.draw(playing(11))
    status.draw(playing(11))
    status.draw(playing(12))
    status.end()
    assert out.getvalue() == (
        "\r\x1b[Ksentence 12 of 307 · 1.10× · af_heart"
        "\r\x1b[Ksentence 13 of 307 · 1.10× · af_heart\n"
    )


def test_no_status_line_is_drawn_when_the_output_is_not_a_terminal() -> None:
    out = io.StringIO()
    status = StatusLine(out)
    status.draw(playing())
    status.end()
    assert out.getvalue() == ""


def test_read_takes_the_voice_the_speed_and_when_changes_apply() -> None:
    given = parse_args(["read", "--voice", "bf_emma", "--speed", "1.25", "--changes", "now"])
    assert given == ("read", {"voice": "bf_emma", "speed": 1.25, "changes": "now"})


def test_read_leaves_out_what_it_is_not_given() -> None:
    assert parse_args(["read", "--speed", "1.25"]) == ("read", {"speed": 1.25})


def test_app_takes_nothing() -> None:
    assert parse_args(["app"]) == ("app", {})


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["--voice", "jf_alpha"], "'jf_alpha' isn't an American (a…) or British (b…) English"),
        (["--speed", "2.5"], "2.5 is outside 0.5 to 2.0"),
        (["--speed", "nan"], "nan is outside 0.5 to 2.0"),
        (["--speed", "fast"], "'fast' isn't a number"),
        (["--changes", "later"], "invalid choice: 'later'"),
    ],
)
def test_read_refuses_what_it_cannot_use(
    arguments: list[str], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exited:
        parse_args(["read", *arguments])
    assert exited.value.code == 2
    assert message in capsys.readouterr().err


ANSWER = parse_init((Path(__file__).parent / "contract" / "init-answer.json").read_text())
ARTICLE = ANSWER.sentences


class FakeTab:
    def __init__(self, sentences: tuple[Sentence, ...] = ARTICLE) -> None:
        self.sentences = sentences
        self.failure: Exception | None = None
        self.log: list[str] = []

    def start(self) -> InitAnswer:
        self.log.append("start")
        if self.failure is not None:
            raise self.failure
        return InitAnswer(ANSWER.title, self.sentences)

    def tick(self, state: TickState) -> str:
        return "[]"

    def destroy(self) -> None:
        self.log.append("destroy")


@dataclass
class Lector:
    """`lector read` and `lector app` with Safari, Kokoro, the reading and the menu bar
    stood in for."""

    tab: FakeTab = field(default_factory=FakeTab)
    ended: Ended | BaseException = field(default_factory=lambda: Ended("finished"))
    voice: Synth | BaseException = field(default_factory=FakeSynth)
    # The speed after each tick of the reading, as ⌥= and ⌥− change it.
    speeds: tuple[float, ...] = ()
    calls: list[tuple[object, ...]] = field(default_factory=list)

    def front(self) -> FakeTab:
        return self.tab

    def load_voice(self, voice: str) -> Synth:
        self.calls.append(("load_voice", voice))
        if isinstance(self.voice, BaseException):
            raise self.voice
        return self.voice

    def read(
        self,
        page: FakeTab,
        synth: Synth,
        sentences: tuple[Sentence, ...],
        settings: ReadingSettings,
        *,
        after_tick: Callable[[Reading], None] | None = None,
    ) -> Ended:
        self.calls.append(("read", sentences, settings, after_tick is not None))
        if after_tick is not None:
            for speed in self.speeds:
                after_tick(Reading(sentences, replace(settings, speed=speed)))
        if isinstance(self.ended, BaseException):
            raise self.ended
        return self.ended

    def run_app(self, control: Control) -> None:
        self.calls.append(("run_app",))
        deadline = time.monotonic() + 5
        while control.state.voice == "loading":
            assert time.monotonic() < deadline, "the voice never loaded"
            control.tick()
            time.sleep(0.002)


@pytest.fixture
def lector(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Lector:
    stand_in = Lector()
    monkeypatch.setattr(cli, "READING_LOCK", tmp_path / "reading.lock")
    monkeypatch.setattr(cli, "APP_LOCK", tmp_path / "app.lock")
    monkeypatch.setattr(cli, "run_app", stand_in.run_app)
    monkeypatch.setattr(cli, "SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setattr(cli.SafariTab, "front", lambda: stand_in.front())
    monkeypatch.setattr(cli, "load_voice", stand_in.load_voice)
    monkeypatch.setattr(cli, "read", stand_in.read)
    return stand_in


def test_read_reads_the_front_tab_with_the_settings_given(lector: Lector) -> None:
    assert main(["read", "--voice", "bf_emma", "--speed", "1.5"]) == 0
    assert lector.calls == [
        ("load_voice", "bf_emma"),
        ("read", ARTICLE, ReadingSettings("bf_emma", 1.5, "next"), True),
    ]
    assert lector.tab.log == ["start", "destroy"]


SAVED = {"voice": "bf_emma", "speed": 1.5, "changes": "now"}


def test_read_starts_from_the_saved_settings(lector: Lector) -> None:
    cli.SETTINGS_FILE.write_text(json.dumps(SAVED))
    assert main(["read"]) == 0
    assert lector.calls == [
        ("load_voice", "bf_emma"),
        ("read", ARTICLE, ReadingSettings("bf_emma", 1.5, "now"), True),
    ]


def test_the_command_line_wins_over_the_saved_settings_for_this_run_only(lector: Lector) -> None:
    cli.SETTINGS_FILE.write_text(json.dumps(SAVED))
    assert main(["read", "--speed", "1.25"]) == 0
    assert lector.calls[-1] == ("read", ARTICLE, ReadingSettings("bf_emma", 1.25, "now"), True)
    assert json.loads(cli.SETTINGS_FILE.read_text()) == SAVED


def test_a_speed_changed_during_the_reading_is_where_the_next_one_starts(lector: Lector) -> None:
    lector.speeds = (1.0, 1.05, 1.1)
    assert main(["read"]) == 0
    assert load(cli.SETTINGS_FILE) == Loaded(ReadingSettings("af_heart", 1.1, "next"))


def test_a_speed_given_on_the_command_line_is_not_saved(lector: Lector) -> None:
    lector.speeds = (1.5,)
    assert main(["read", "--speed", "1.5"]) == 0
    assert not cli.SETTINGS_FILE.exists()


def test_what_the_saved_settings_get_wrong_is_said_and_the_default_used(
    lector: Lector, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.SETTINGS_FILE.write_text(json.dumps({"speed": 3.0}))
    assert main(["read"]) == 0
    problem = "settings.json: speed 3.0 is outside 0.5 to 2.0, so 1.0 is used.\n"
    assert capsys.readouterr().err == problem
    assert lector.calls[-1] == ("read", ARTICLE, DEFAULTS, True)


def test_a_change_that_cannot_be_saved_is_said_after_the_reading(
    lector: Lector, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.SETTINGS_FILE.write_text("{")
    lector.speeds = (1.05,)
    assert main(["read"]) == 0
    out, err = capsys.readouterr()
    assert out.endswith("Finished.\n")
    assert err == (
        "settings.json isn't valid JSON (line 1), so the defaults are used.\n"
        "settings.json isn't valid JSON (line 1), so speed 1.05 wasn't saved.\n"
    )
    assert cli.SETTINGS_FILE.read_text() == "{"


@pytest.mark.parametrize(
    ("reason", "status", "said"),
    [
        ("finished", 0, "Finished."),
        ("stopped", 0, "Stopped."),
        ("gone", 0, "The page went away."),
        ("interrupted", 130, "Stopped."),
    ],
)
def test_each_ending_is_reported(
    lector: Lector, reason: Reason, status: int, said: str, capsys: pytest.CaptureFixture[str]
) -> None:
    lector.ended = Ended(reason)
    assert main(["read"]) == status
    out = capsys.readouterr().out
    assert out == f"Found {len(ARTICLE)} sentences. Loading the voice…\n{said}\n"


def test_a_reading_while_another_holds_the_lock_is_refused_before_safari_is_asked(
    lector: Lector, capsys: pytest.CaptureFixture[str]
) -> None:
    with one_reading(cli.READING_LOCK):
        assert main(["read"]) == 1
    assert capsys.readouterr().err == "Lector is already reading a page.\n"
    assert lector.tab.log == []


def test_a_failed_reading_says_why(lector: Lector, capsys: pytest.CaptureFixture[str]) -> None:
    lector.ended = Ended("failed", "the audio callback failed: no device")
    assert main(["read"]) == 1
    assert capsys.readouterr().err == "Reading failed: the audio callback failed: no device\n"
    assert lector.tab.log == ["start", "destroy"]


def test_a_page_with_nothing_to_read_is_left_before_the_voice_loads(
    lector: Lector, capsys: pytest.CaptureFixture[str]
) -> None:
    lector.tab = FakeTab(sentences=())
    assert main(["read"]) == 1
    assert capsys.readouterr().err == "Nothing to read on this page.\n"
    assert lector.calls == []
    assert lector.tab.log == ["start", "destroy"]


def test_ctrl_c_while_the_voice_loads_leaves_the_page(
    lector: Lector, capsys: pytest.CaptureFixture[str]
) -> None:
    lector.voice = KeyboardInterrupt()
    assert main(["read"]) == 130
    assert capsys.readouterr().out.endswith("Stopped.\n")
    assert lector.tab.log == ["start", "destroy"]


NOT_ALLOWED = "Not authorized to send Apple events to Safari."
NOT_DOWNLOADED = "Kokoro isn't fully downloaded."


@pytest.mark.parametrize(
    ("step", "failure", "said"),
    [
        ("start", SafariError(NOT_ALLOWED, -1743), NOT_ALLOWED),
        ("start", ContractError("not JSON: oops"), "not JSON: oops"),
        ("load_voice", KokoroNotDownloaded(NOT_DOWNLOADED), NOT_DOWNLOADED),
        (
            "read",
            PortAudioError("Error opening OutputStream"),
            "No audio output: Error opening OutputStream",
        ),
    ],
)
def test_a_failure_before_the_reading_says_what_and_leaves_the_page(
    lector: Lector, step: str, failure: Exception, said: str, capsys: pytest.CaptureFixture[str]
) -> None:
    match step:
        case "start":
            lector.tab.failure = failure
        case "load_voice":
            lector.voice = failure
        case _:
            lector.ended = failure
    assert main(["read"]) == 1
    assert capsys.readouterr().err == f"{said}\n"
    assert lector.tab.log == ["start", "destroy"]


def test_no_safari_tab_means_nothing_to_leave(
    lector: Lector, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_safari() -> FakeTab:
        raise SafariError("Safari isn't running.")

    monkeypatch.setattr(cli.SafariTab, "front", no_safari)
    assert main(["read"]) == 1
    assert capsys.readouterr().err == "Safari isn't running.\n"
    assert lector.calls == []


# Exits with this when Kokoro's weights aren't downloaded.
NOT_DOWNLOADED_STATUS = 3


def test_the_voice_loads_without_torch_talking_about_itself() -> None:
    # A fresh interpreter, since torch warns about some things only once per process, and
    # importing huggingface_hub here would read HF_HUB_OFFLINE before Kokoro sets it.
    loading = (
        "import sys\n"
        "from lector.cli import load_voice\n"
        "from lector.core.engine import KokoroNotDownloaded\n"
        "try:\n"
        "    load_voice('af_heart')\n"
        "except KokoroNotDownloaded:\n"
        f"    sys.exit({NOT_DOWNLOADED_STATUS})\n"
    )
    result = subprocess.run([sys.executable, "-c", loading], capture_output=True, text=True)
    if result.returncode == NOT_DOWNLOADED_STATUS:
        pytest.skip("Kokoro's weights aren't downloaded")
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


def test_app_puts_lector_in_the_menu_bar_with_the_saved_voice(lector: Lector) -> None:
    cli.SETTINGS_FILE.write_text(json.dumps(SAVED))
    assert main(["app"]) == 0
    # The voice loads on its own thread, as the app starts running.
    assert sorted(lector.calls) == [("load_voice", "bf_emma"), ("run_app",)]


def test_a_second_copy_of_the_app_quits_at_once(
    lector: Lector, capsys: pytest.CaptureFixture[str]
) -> None:
    with one_app(cli.APP_LOCK):
        assert main(["app"]) == 1
    assert capsys.readouterr().err == "Lector is already running.\n"
    assert lector.calls == []
