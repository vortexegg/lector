"""What Lector's menu bar app does, apart from drawing its menu: it loads the voice once,
starts and ends readings of the front Safari tab, and keeps the last message.

Everything here runs on the main thread except loading the voice, which takes a few
seconds on a thread of its own. A choice from the menu acts at once; one that steers a
reading is a command the reading takes at its next tick, after the page's own.
"""

import sys
import threading
import traceback
from collections.abc import Callable
from concurrent.futures import Future
from contextlib import AbstractContextManager, ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, TextIO

from sounddevice import PortAudioError

from lector.app.host import OpenReading
from lector.app.lock import AlreadyReading, one_reading
from lector.app.menu import Choice, State, Voice
from lector.app.reader import Page, ending
from lector.app.settings import Remember, load
from lector.core.engine import Synth
from lector.core.player import Player, describe_output, output
from lector.core.session import (
    Command,
    NextSentence,
    PreviousSentence,
    ReadingSettings,
    Sentence,
    StopReading,
    Toggle,
)
from lector.safari.bridge import SafariError
from lector.safari.contract import ContractError, InitAnswer

# What the reading's commands in the menu ask of a reading that has started.
_COMMANDS: dict[Choice, Command] = {
    "listen": Toggle(),
    "pause": Toggle(),
    "next": NextSentence(),
    "previous": PreviousSentence(),
}


class Tab(Page, Protocol):
    def start(self) -> InitAnswer:
        """Put the page script in the tab, and find the page's title and sentences."""
        ...

    def in_front(self) -> bool:
        """Whether the tab's page is in the current tab of Safari's front window."""
        ...


@dataclass
class _Reading:
    """A page with the page script in it and the reading lock held: a reading, once the
    voice has loaded and it is opened."""

    tab: Tab
    title: str
    sentences: tuple[Sentence, ...]
    settings: ReadingSettings
    remember: Remember
    held: ExitStack
    opened: OpenReading | None = None


class Control:
    """The app's state and what it does, moved on by `tick` on the main run loop while
    `busy`. Messages go to `log` as well as the menu's line."""

    def __init__(
        self,
        load_voice: Callable[[str], Synth],
        front_tab: Callable[[], Tab],
        *,
        settings_file: Path,
        reading_lock: Path,
        open_output: Callable[[Player], AbstractContextManager[None]] = output,
        describe_output: Callable[[], str] = describe_output,
        log: TextIO = sys.stderr,
    ) -> None:
        self._front_tab = front_tab
        self._settings_file = settings_file
        self._reading_lock = reading_lock
        self._open_output = open_output
        self._describe_output = describe_output
        self._log = log
        self._current: _Reading | None = None
        # A tab to read once the reading being ended has closed.
        self._instead: Tab | None = None
        self.message: str | None = None
        loaded = load(settings_file)
        self.say(*loaded.problems)
        # Set from the loading thread; read on the main thread, which notices it in a tick.
        self._voice: Future[Synth] = Future()
        self._voice_noticed = False
        threading.Thread(
            target=self._load, args=(load_voice, loaded.settings.voice), daemon=True
        ).start()

    @property
    def state(self) -> State:
        """What the menu shows."""
        current = self._current
        if current is None:
            return State(self._voice_state(), message=self.message)
        reading = current.opened.reading if current.opened is not None else None
        return State(self._voice_state(), current.title, reading, self.message)

    @property
    def busy(self) -> bool:
        """Whether `tick` has anything to do: the voice is loading, or there is a reading."""
        return not self._voice_noticed or self._current is not None

    def choose(self, choice: Choice) -> None:
        """Act on a choice from the menu."""
        current = self._current
        match choice:
            case "listen" if current is None:
                if (tab := self._front()) is not None:
                    self._start(tab)
            case "read":
                self._read(current)
            case "listen" | "pause" | "next" | "previous":
                if current is not None and current.opened is not None:
                    current.opened.give(_COMMANDS[choice])
            case "stop":
                if current is not None:
                    self._end(current)
            case "instead":
                # The tab is the one in front now, though it is read once the reading
                # being ended has closed.
                if (tab := self._front()) is not None:
                    if current is None:
                        self._start(tab)
                    else:
                        self._instead = tab
                        self._end(current)
            case "quit":
                self.quit()

    def tick(self) -> None:
        """Notice the voice has loaded, open a reading that waited for it, and move the
        reading on, letting go of it in the tick it ends."""
        if not self._voice_noticed and self._voice.done():
            self._voice_noticed = True
            if (error := self._voice.exception()) is not None:
                self.say(str(error))
                if self._current is not None:
                    self._close(self._current)
        current = self._current
        if current is None:
            return
        if current.opened is None:
            if self._voice_state() == "ready":
                self._open(current)
            return
        current.opened.tick()
        ended = current.opened.ended
        if ended is not None:
            if (error := current.opened.error) is not None:
                self._trace(error)
            self._close(current, ending(ended))

    def quit(self) -> None:
        """End any reading and close what it opened, at once, before the app stops."""
        self._instead = None
        if self._current is not None:
            self._close_now(self._current, abandon=True)

    def _load(self, load_voice: Callable[[str], Synth], voice: str) -> None:
        try:
            self._voice.set_result(load_voice(voice))
        except Exception as error:
            self._voice.set_exception(error)

    def _voice_state(self) -> Voice:
        if not self._voice_noticed:
            return "loading"
        return "failed" if self._voice.exception() is not None else "ready"

    def _front(self) -> Tab | None:
        try:
            return self._front_tab()
        except SafariError as error:
            self.say(str(error))
            return None

    def _read(self, current: _Reading | None) -> None:
        """Read the front tab: with nothing reading, start it; with its page in front, pause
        or resume the reading; with another page in front, read that page in its place, if
        it has something to read. A Safari problem leaves the reading as it was."""
        if current is None:
            if (tab := self._front()) is not None:
                self._start(tab)
            return
        try:
            in_front = current.tab.in_front()
        except SafariError as error:
            self.say(str(error))
            return
        if in_front:
            # A reading still waiting for the voice has nothing to pause yet.
            if current.opened is not None:
                current.opened.give(Toggle())
        elif (tab := self._front()) is not None:
            self._start(tab, replacing=current)

    def _start(self, tab: Tab, replacing: _Reading | None = None) -> None:
        """Put the page script in the tab and find its sentences, now, then read them once
        the voice has loaded. A reading it replaces is closed only once the tab is known to
        have something to read."""
        if self._voice_state() == "failed":
            self.say(str(self._voice.exception()))
            return
        # The last message stays until the next reading starts.
        self.message = None
        held = ExitStack()
        if replacing is None:
            try:
                held.enter_context(one_reading(self._reading_lock))
            except AlreadyReading as error:
                self.say(str(error))
                return
        loaded = load(self._settings_file)
        self.say(*loaded.problems)
        try:
            answer = tab.start()
        except Exception as error:
            # The page script is in the page from `start` on, whatever happens after.
            self._leave(tab)
            held.close()
            self._fail(error)
            return
        if not answer.sentences:
            self._leave(tab)
            held.close()
            self.say("Nothing to read on this page.")
            return
        if replacing is not None:
            # The reading lock passes from the reading replaced, so `lector read` can't take
            # it between the two.
            held = replacing.held.pop_all()
            self._close_now(replacing)
        remember = Remember(self._settings_file, loaded.settings)
        self._current = _Reading(
            tab, answer.title, answer.sentences, loaded.settings, remember, held
        )
        if self._voice_state() == "ready":
            self._open(self._current)

    def _open(self, current: _Reading) -> None:
        print(f"Audio output: {self._describe_output()}", file=self._log, flush=True)
        try:
            current.opened = OpenReading(
                current.tab,
                self._voice.result(),
                current.sentences,
                current.settings,
                open_output=self._open_output,
                after_tick=current.remember,
            )
        except Exception as error:
            self._close(current)
            self._fail(error)

    def _end(self, current: _Reading) -> None:
        """End the reading: one that has opened at its next tick, one still waiting for the
        voice now."""
        if current.opened is not None:
            current.opened.give(StopReading())
        else:
            self._close(current, "Stopped.")

    def _close_now(self, current: _Reading, *, abandon: bool = False) -> None:
        """End the reading and close what it opened now, rather than at the next tick, without
        saying how it ended. With `abandon`, as the app quits, the sentence being made isn't
        waited for."""
        if current.opened is not None:
            if abandon:
                current.opened.abandon()
            current.opened.interrupt()
            # The tick that ends a reading closes what it opened.
            current.opened.tick()
            if (error := current.opened.error) is not None:
                self._trace(error)
        self._close(current)

    def _close(self, current: _Reading, said: str | None = None) -> None:
        """Let go of a reading that has ended, or never opened: leave its page if it never
        opened (an opened one leaves its own), let go of the lock, say how it ended, and
        start the reading asked for instead."""
        if current.opened is None:
            self._leave(current.tab)
        current.held.close()
        self._current = None
        self.say(*(text for text in (said, current.remember.problem) if text is not None))
        if self._instead is not None:
            tab, self._instead = self._instead, None
            self._start(tab)

    def _leave(self, tab: Tab) -> None:
        try:
            tab.destroy()
        except Exception as error:
            self._trace(error)

    def _fail(self, error: Exception) -> None:
        if isinstance(error, SafariError | ContractError):
            self.say(str(error))
        elif isinstance(error, PortAudioError):
            self.say(f"No audio output: {error}")
        else:
            self._trace(error)
            self.say(f"Reading failed: {error}")

    def say(self, *texts: str) -> None:
        """Make the texts the menu's message, and log each. Nothing said leaves the message."""
        if texts:
            self.message = " ".join(texts)
            for text in texts:
                print(text, file=self._log, flush=True)

    def _trace(self, error: Exception) -> None:
        traceback.print_exception(error, file=self._log)
