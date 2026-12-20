"""The app's logic, against a stand-in Safari, Kokoro and audio output."""

import io
import json
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from fakes import ANSWER, FakeTab, fake_output

from lector.app.control import Control
from lector.app.lock import one_reading
from lector.app.menu import State
from lector.core.engine import FakeSynth, KokoroNotDownloaded, Speech, Synth
from lector.safari.bridge import SafariError
from lector.safari.contract import InitAnswer


class StuckSynth(FakeSynth):
    """Takes five seconds over each sentence, unless it is released."""

    def __init__(self) -> None:
        super().__init__()
        self.started = threading.Event()
        self.release = threading.Event()

    def synthesize(self, text: str, voice: str, speed: float) -> Speech:
        self.started.set()
        self.release.wait(5)
        return super().synthesize(text, voice, speed)


@dataclass
class Voice:
    """Stands in for loading Kokoro: it loads at once, or when `ready` is set."""

    ready: threading.Event = field(default_factory=threading.Event)
    failure: Exception | None = None
    loaded: list[str] = field(default_factory=list)
    synth: Synth = field(default_factory=FakeSynth)

    def load(self, voice: str) -> Synth:
        self.ready.wait(5)
        self.loaded.append(voice)
        if self.failure is not None:
            raise self.failure
        return self.synth


@dataclass
class Lector:
    """The app's logic with Safari's front tabs, Kokoro, the audio output and the files it
    keeps stood in for."""

    folder: Path
    voice: Voice = field(default_factory=Voice)
    tabs: list[FakeTab] = field(default_factory=list)
    safari_failure: SafariError | None = None
    log: list[str] = field(default_factory=list)
    said: io.StringIO = field(default_factory=io.StringIO)

    @property
    def settings_file(self) -> Path:
        return self.folder / "settings.json"

    @property
    def reading_lock(self) -> Path:
        return self.folder / "reading.lock"

    def front(self) -> FakeTab:
        if self.safari_failure is not None:
            raise self.safari_failure
        return self.tabs.pop(0)

    def tab(self, answer: InitAnswer = ANSWER) -> FakeTab:
        """A tab that will be in front when Safari is next asked."""
        tab = FakeTab(answer, self.log)
        self.tabs.append(tab)
        return tab

    def start(self, *, loaded: bool = True) -> Control:
        if loaded:
            self.voice.ready.set()
        control = Control(
            self.voice.load,
            self.front,
            settings_file=self.settings_file,
            reading_lock=self.reading_lock,
            open_output=fake_output(self.log),
            describe_output=lambda: "Test Speakers",
            log=self.said,
        )
        if loaded:
            tick_until(control, lambda: control.state.voice == "ready")
        return control

    def lock_is_free(self) -> bool:
        try:
            with one_reading(self.reading_lock):
                return True
        except Exception:
            return False


def tick_until(control: Control, done: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5
    while not done():
        assert time.monotonic() < deadline, "never happened"
        control.tick()
        time.sleep(0.002)


def reading_ended(control: Control) -> bool:
    return control.state.title is None


@pytest.fixture
def lector(tmp_path: Path) -> Lector:
    return Lector(tmp_path)


def test_the_voice_loads_on_its_own_thread_and_the_menu_says_so_meanwhile(lector: Lector) -> None:
    control = lector.start(loaded=False)
    control.tick()
    assert control.state == State("loading")
    assert control.busy
    lector.voice.ready.set()
    tick_until(control, lambda: control.state.voice == "ready")
    assert lector.voice.loaded == ["af_heart"]
    assert not control.busy


def test_the_voice_loaded_is_the_saved_one(lector: Lector) -> None:
    lector.settings_file.write_text(json.dumps({"voice": "bf_emma"}))
    lector.start()
    assert lector.voice.loaded == ["bf_emma"]


def test_read_page_reads_the_front_tab_to_its_end_and_lets_go_of_it(lector: Lector) -> None:
    control = lector.start()
    tab = lector.tab()
    control.choose("read")
    assert control.state.title == "The Quiet Orchard"
    assert control.busy
    tick_until(control, lambda: reading_ended(control))
    assert control.state == State("ready", message="Finished.")
    assert list(dict.fromkeys(tab.highlighted)) == list(range(len(ANSWER.sentences)))
    assert lector.log == ["start", "destroy", "output closed"]
    assert lector.lock_is_free()
    assert not control.busy


def test_one_voice_reads_one_reading_after_another(lector: Lector) -> None:
    control = lector.start()
    for _ in range(2):
        lector.tab()
        control.choose("read")
        tick_until(control, lambda: reading_ended(control))
    assert lector.voice.loaded == ["af_heart"]
    assert lector.log == ["start", "destroy", "output closed"] * 2


def test_read_page_while_the_voice_loads_starts_the_page_now_and_reads_it_once_loaded(
    lector: Lector,
) -> None:
    control = lector.start(loaded=False)
    lector.tab()
    control.choose("read")
    control.tick()
    assert lector.log == ["start"]
    assert control.state == State("loading", title="The Quiet Orchard")
    lector.voice.ready.set()
    tick_until(control, lambda: control.state.reading is not None)


def status(control: Control) -> str:
    reading = control.state.reading
    assert reading is not None
    return reading.status


def test_read_page_on_the_page_being_read_pauses_it_and_again_resumes_it(lector: Lector) -> None:
    control = lector.start()
    lector.tab().front = True
    control.choose("read")
    control.tick()
    control.choose("read")
    assert status(control) == "playing"
    control.tick()
    assert status(control) == "paused"
    control.choose("read")
    control.tick()
    assert status(control) == "playing"
    assert lector.log == ["start"]


def test_pause_pauses_and_resumes_the_reading_without_asking_safari(lector: Lector) -> None:
    control = lector.start()
    lector.tab().front_failure = SafariError("Safari isn't running.")
    control.choose("read")
    control.tick()
    control.choose("pause")
    control.tick()
    assert status(control) == "paused"
    control.choose("pause")
    control.tick()
    assert status(control) == "playing"
    assert control.state.message is None


def test_pause_with_nothing_reading_does_nothing(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("pause")
    assert control.state == State("ready")
    assert lector.log == []


def test_read_page_on_its_page_while_the_voice_loads_does_nothing(lector: Lector) -> None:
    control = lector.start(loaded=False)
    lector.tab().front = True
    control.choose("read")
    control.choose("read")
    assert control.state == State("loading", title="The Quiet Orchard")
    assert lector.log == ["start"]


def test_read_page_in_front_of_another_page_reads_that_page_instead_at_once(
    lector: Lector,
) -> None:
    control = lector.start()
    lector.tab()
    control.choose("read")
    control.tick()
    second = lector.tab(InitAnswer("Another page", ANSWER.sentences))
    control.choose("read")
    # The new page is started before the reading it replaces is closed.
    assert lector.log == ["start", "start", "destroy", "output closed"]
    assert control.state.title == "Another page"
    # How the reading replaced ended isn't said.
    assert control.state.message is None
    control.tick()
    assert second.highlighted == [0]
    assert not lector.lock_is_free()
    tick_until(control, lambda: reading_ended(control))
    assert lector.lock_is_free()


def test_an_error_leaving_the_page_replaced_is_written_out(lector: Lector) -> None:
    control = lector.start()
    lector.tab().destroy_failure = RuntimeError("leaving broke")
    control.choose("read")
    control.tick()
    lector.tab(InitAnswer("Another page", ANSWER.sentences))
    control.choose("read")
    assert control.state.title == "Another page"
    assert "RuntimeError: leaving broke" in lector.said.getvalue()


def test_another_page_with_nothing_to_read_leaves_the_reading_as_it_was(lector: Lector) -> None:
    control = lector.start()
    first = lector.tab()
    control.choose("read")
    control.tick()
    lector.tab(InitAnswer("Empty", ()))
    control.choose("read")
    assert lector.log == ["start", "start", "destroy"]
    assert control.state.title == "The Quiet Orchard"
    assert control.state.message == "Nothing to read on this page."
    control.tick()
    assert first.highlighted == [0, 0]


def test_another_page_whose_page_script_fails_leaves_the_reading_as_it_was(
    lector: Lector,
) -> None:
    control = lector.start()
    lector.tab()
    control.choose("read")
    control.tick()
    lector.tab().start_failure = SafariError("the page script didn't load")
    control.choose("read")
    assert lector.log == ["start", "start", "destroy"]
    assert control.state.title == "The Quiet Orchard"
    assert control.state.message == "the page script didn't load"


def test_a_safari_problem_asking_what_is_in_front_leaves_the_reading_as_it_was(
    lector: Lector,
) -> None:
    control = lector.start()
    lector.tab().front_failure = SafariError("Safari has no window open.")
    control.choose("read")
    control.tick()
    control.choose("read")
    assert lector.log == ["start"]
    assert status(control) == "playing"
    assert control.state.message == "Safari has no window open."


def test_a_safari_problem_finding_the_front_tab_leaves_the_reading_as_it_was(
    lector: Lector,
) -> None:
    control = lector.start()
    lector.tab()
    control.choose("read")
    control.tick()
    lector.safari_failure = SafariError("Safari has no window open.")
    control.choose("read")
    assert lector.log == ["start"]
    assert control.state.title == "The Quiet Orchard"
    assert control.state.message == "Safari has no window open."


def test_read_page_in_front_of_another_page_replaces_a_reading_waiting_for_the_voice(
    lector: Lector,
) -> None:
    control = lector.start(loaded=False)
    lector.tab()
    control.choose("read")
    second = lector.tab(InitAnswer("Another page", ANSWER.sentences))
    control.choose("read")
    assert lector.log == ["start", "start", "destroy"]
    assert control.state == State("loading", title="Another page")
    assert not lector.lock_is_free()
    lector.voice.ready.set()
    tick_until(control, lambda: control.state.reading is not None)
    control.tick()
    assert second.highlighted == [0]


def test_next_and_previous_sentence_move_the_reading(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("read")
    control.tick()
    control.choose("next")
    control.tick()
    assert control.state.reading is not None and control.state.reading.current == 1
    control.choose("previous")
    control.tick()
    assert control.state.reading is not None and control.state.reading.current == 0


def test_stop_reading_ends_the_reading_at_its_next_tick_and_closes_it(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("read")
    control.tick()
    control.choose("stop")
    control.tick()
    assert control.state == State("ready", message="Stopped.")
    assert lector.log == ["start", "destroy", "output closed"]
    assert lector.lock_is_free()


def test_stop_reading_while_waiting_for_the_voice_leaves_the_page_at_once(lector: Lector) -> None:
    control = lector.start(loaded=False)
    lector.tab()
    control.choose("read")
    control.choose("stop")
    assert control.state == State("loading", message="Stopped.")
    assert lector.log == ["start", "destroy"]
    assert lector.lock_is_free()


def test_read_instead_reads_the_tab_in_front_when_chosen_once_the_reading_has_closed(
    lector: Lector,
) -> None:
    control = lector.start()
    lector.tab()
    control.choose("listen")
    control.tick()
    second = lector.tab(InitAnswer("Another page", ANSWER.sentences))
    control.choose("instead")
    assert lector.tabs == []
    assert lector.log == ["start"]
    control.tick()
    assert lector.log == ["start", "destroy", "output closed", "start"]
    assert control.state.title == "Another page"
    tick_until(control, lambda: control.state.reading is not None)
    control.tick()
    assert second.highlighted == [0]


def test_read_instead_with_nothing_reading_reads_the_front_tab(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("instead")
    assert control.state.title == "The Quiet Orchard"


def test_a_page_with_nothing_to_read_is_left_and_said(lector: Lector) -> None:
    control = lector.start()
    lector.tab(InitAnswer("Empty", ()))
    control.choose("read")
    assert control.state == State("ready", message="Nothing to read on this page.")
    assert lector.log == ["start", "destroy"]
    assert lector.lock_is_free()


def test_a_safari_problem_is_said_and_nothing_is_read(lector: Lector) -> None:
    control = lector.start()
    lector.safari_failure = SafariError("Safari isn't running.")
    control.choose("read")
    assert control.state == State("ready", message="Safari isn't running.")
    assert lector.said.getvalue() == "Safari isn't running.\n"


def test_a_page_script_that_fails_is_said_and_the_page_left(lector: Lector) -> None:
    control = lector.start()
    lector.tab().start_failure = SafariError("the page script didn't load")
    control.choose("read")
    assert control.state == State("ready", message="the page script didn't load")
    assert lector.log == ["start", "destroy"]
    assert lector.lock_is_free()


def test_a_reading_while_lector_read_holds_the_lock_is_refused_before_the_page_is_touched(
    lector: Lector,
) -> None:
    control = lector.start()
    lector.tab()
    with one_reading(lector.reading_lock):
        control.choose("read")
    assert control.state == State("ready", message="Lector is already reading a page.")
    assert lector.log == []


def test_a_voice_that_fails_to_load_is_said_and_a_waiting_reading_left(lector: Lector) -> None:
    lector.voice.failure = KokoroNotDownloaded("Kokoro isn't fully downloaded.")
    control = lector.start(loaded=False)
    lector.tab()
    control.choose("read")
    lector.voice.ready.set()
    tick_until(control, lambda: control.state.voice == "failed")
    assert control.state == State("failed", message="Kokoro isn't fully downloaded.")
    assert lector.log == ["start", "destroy"]
    assert lector.lock_is_free()
    assert not control.busy


def test_read_page_after_the_voice_failed_to_load_says_why_and_leaves_the_page(
    lector: Lector,
) -> None:
    # The menu disables Read page then, but its shortcut still reaches `choose`.
    lector.voice.failure = KokoroNotDownloaded("Kokoro isn't fully downloaded.")
    control = lector.start(loaded=False)
    lector.voice.ready.set()
    tick_until(control, lambda: control.state.voice == "failed")
    control.say("Something else.")
    lector.tab()
    control.choose("read")
    assert control.state == State("failed", message="Kokoro isn't fully downloaded.")
    assert lector.log == []
    assert not control.busy


def test_quit_closes_a_reading_in_order_at_once(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("read")
    control.tick()
    control.quit()
    assert lector.log == ["start", "destroy", "output closed"]
    assert control.state.title is None
    assert lector.lock_is_free()


def test_quit_does_not_wait_for_the_sentence_being_made(lector: Lector) -> None:
    stuck = StuckSynth()
    lector.voice.synth = stuck
    control = lector.start()
    lector.tab()
    control.choose("read")
    control.tick()
    assert stuck.started.wait(5), "no sentence was started"
    began = time.monotonic()
    try:
        control.quit()
        assert time.monotonic() - began < 2
    finally:
        stuck.release.set()
    assert lector.log == ["start", "destroy", "output closed"]
    assert lector.lock_is_free()


def test_each_reading_logs_the_audio_output_it_opens(lector: Lector) -> None:
    control = lector.start()
    lector.tab()
    control.choose("read")
    control.tick()
    assert lector.said.getvalue() == "Audio output: Test Speakers\n"


def test_an_error_the_reading_did_not_expect_is_said_and_written_out(lector: Lector) -> None:
    control = lector.start()
    lector.tab().failure = RuntimeError("the page broke")
    control.choose("read")
    control.tick()
    assert control.state == State("ready", message="Reading failed: the page broke")
    assert "RuntimeError: the page broke" in lector.said.getvalue()
    assert lector.lock_is_free()


def test_a_speed_changed_on_the_page_during_a_reading_is_saved(lector: Lector) -> None:
    control = lector.start()
    lector.tab().press({"cmd": "speed", "delta": 0.05})
    control.choose("read")
    control.tick()
    assert json.loads(lector.settings_file.read_text())["speed"] == 1.05


def test_what_the_saved_settings_get_wrong_is_said(lector: Lector) -> None:
    lector.settings_file.write_text("{")
    control = lector.start()
    assert control.state.message is not None
    assert control.state.message.startswith("settings.json")


def test_the_last_message_stays_until_the_next_reading_starts(lector: Lector) -> None:
    control = lector.start()
    lector.tab(InitAnswer("Empty", ()))
    control.choose("read")
    assert control.state.message == "Nothing to read on this page."
    control.choose("next")
    assert control.state.message == "Nothing to read on this page."
    lector.tab()
    control.choose("read")
    assert control.state.message is None


def test_a_message_from_elsewhere_in_the_app_is_the_menu_s_line_and_is_logged(
    lector: Lector,
) -> None:
    control = lector.start()
    control.say("Couldn't set up the shortcut ⌃⌥L (error -9878).")
    assert control.state.message == "Couldn't set up the shortcut ⌃⌥L (error -9878)."
    assert lector.said.getvalue().endswith("Couldn't set up the shortcut ⌃⌥L (error -9878).\n")


def test_saying_nothing_leaves_the_last_message(lector: Lector) -> None:
    control = lector.start()
    lector.tab(InitAnswer("Empty", ()))
    control.choose("read")
    control.say()
    assert control.state.message == "Nothing to read on this page."
