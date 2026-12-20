# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
"""Drives one Safari tab through AppleScript's `do JavaScript`, run in-process.

`NSAppleScript` isn't thread-safe: two threads using it at once fail. Use a tab from one
thread only, the main run loop's.
"""

import json
import secrets
from collections.abc import Callable
from typing import Self

from Foundation import NSAppleScript

from lector.safari import page_script
from lector.safari.contract import GONE, InitAnswer, InitRequest, TickState, parse_init

# Safari's error number when the tab or window asked about no longer exists.
NO_SUCH_OBJECT = -1728
# What the call wrapper puts before the message of an error thrown on the page.
_FAILED = "error: "

type Run = Callable[[str], str | None]
# Where a tab is: its window's id and its place in that window, counting from 1.
type Place = tuple[int, int]

# Lists every tab of every window, a line each: its window's id, its place in that window
# and its address, separated by tab characters. Safari answers the windows' ids and their
# tabs' addresses in one Apple event each, however many tabs are open.
TAB_LINES = """set found to {}
repeat with w from 1 to count of ids
    set i to 0
    repeat with address in item w of addresses
        set i to i + 1
        set address to contents of address
        if address is missing value then set address to ""
        set end of found to ((item w of ids) as text) & tab & (i as text) & tab & address
    end repeat
end repeat
set AppleScript's text item delimiters to linefeed
return found as text"""
LIST_TABS = (
    'tell application "Safari"\n'
    "    set ids to id of every window\n"
    "    set addresses to URL of every tab of every window\n"
    "end tell\n" + TAB_LINES
)


class SafariError(Exception):
    """AppleScript or Safari reported an error, or the page script failed in the page."""

    def __init__(self, message: str, number: int | None = None) -> None:
        super().__init__(message)
        self.number = number


def run_applescript(source: str) -> str | None:
    """Run AppleScript and return its result as text, or None when it has no value. Safari
    answers None for a JavaScript result of undefined or null, and for a thrown error."""
    script = NSAppleScript.alloc().initWithSource_(source)
    result, error = script.executeAndReturnError_(None)
    if error is not None:
        number = error.get("NSAppleScriptErrorNumber")
        message = error.get("NSAppleScriptErrorMessage", "AppleScript failed")
        raise SafariError(str(message), None if number is None else int(number))
    return None if result is None else result.stringValue()


def literal(text: str) -> str:
    """The text as an AppleScript string literal."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


class SafariTab:
    """One Safari tab, and the page script Lector puts in it for one reading. Safari's tabs
    have no id, so the tab is addressed by its place; when the tab moves, the reading finds
    it again among the tabs showing its page's address, by its page script's token."""

    def __init__(self, window_id: int, tab_index: int, run: Run = run_applescript) -> None:
        self._place: Place = (window_id, tab_index)
        self._run = run
        self._token = secrets.token_hex(8)
        self._address = ""
        self._destroyed = False

    @classmethod
    def front(cls, run: Run = run_applescript) -> Self:
        """The current tab of Safari's front window. Refuses rather than launching Safari."""
        return cls(*_front_place(run), run)

    def start(self) -> InitAnswer:
        """Put the page script in the tab, and find the page's title and its article's
        sentences."""
        loaded = self._javascript(self._place, page_script())
        if loaded != "ok":
            raise SafariError(f"the page script didn't load: it answered {loaded!r}")
        request = InitRequest(self._token).to_json()
        answer = parse_init(self._ask(self._place, f"init({request})", mine=False))
        self._address = dict(self._tabs()).get(self._place, "")
        return answer

    def in_front(self) -> bool:
        """Whether this reading's page is in the current tab of Safari's front window: that
        tab's page script is this reading's. Refuses rather than launching Safari."""
        return self._ask(_front_place(self._run), "token") != GONE

    def tick(self, state: TickState) -> str:
        """Highlight the current sentence and take the commands given since the last tick,
        as JSON text, or `GONE` once no tab holds this reading's page."""
        return self._call(f"tick({state.to_json()})")

    def destroy(self) -> None:
        """Remove the page script, from whichever tab holds this reading's page now. Only the
        first call does anything, and a page that has gone is left alone."""
        if self._destroyed:
            return
        self._destroyed = True
        self._call("destroy()")

    def _call(self, call: str) -> str:
        """Call this reading's page script and answer its result as JSON text, or `GONE` when
        no tab holds it. When the tab isn't where it was (it was dragged, or a tab before it
        closed), it is looked for among the tabs showing the same address, and addressed
        where it is found from then on."""
        answer = self._ask(self._place, call)
        if answer != GONE:
            return answer
        for place in self._tabs_showing_the_address():
            answer = self._ask(place, call)
            if answer != GONE:
                self._place = place
                return answer
        return GONE

    def _ask(self, place: Place, call: str, *, mine: bool = True) -> str:
        """Call a method of the page script in the tab at `place` and answer its result as
        JSON text, or `GONE` when the page has no page script, or when the page didn't run
        the call at all, as happens while its tab is closing. When `mine`, it is also `GONE`
        when the page script is another reading's, or when no tab is at `place`."""
        missing = "lector === undefined"
        if mine:
            missing += f" || lector.token !== {json.dumps(self._token)}"
        try:
            answer = self._javascript(
                place,
                "(() => { const lector = window.__lector;"
                f" if ({missing}) return {json.dumps(GONE)};"
                f' try {{ return JSON.stringify(lector.{call}) ?? "null"; }}'
                f" catch (error) {{ return {json.dumps(_FAILED)} + error; }} }})()",
            )
        except SafariError as error:
            if mine and error.number == NO_SUCH_OBJECT:
                return GONE
            raise
        if answer is None:
            return GONE
        if answer.startswith(_FAILED):
            raise SafariError(f"the page script failed: {answer.removeprefix(_FAILED)}")
        return answer

    def _tabs_showing_the_address(self) -> list[Place]:
        """The tabs showing this reading's address, its fragment aside: those in this tab's
        window first, then the rest, each in Safari's order."""
        page = _without_fragment(self._address)
        places = [place for place, address in self._tabs() if _without_fragment(address) == page]
        return sorted(places, key=lambda place: place[0] != self._place[0])

    def _tabs(self) -> list[tuple[Place, str]]:
        """Every tab of every window, by its place, with its address."""
        tabs: list[tuple[Place, str]] = []
        for line in (self._run(LIST_TABS) or "").splitlines():
            window_id, tab_index, address = line.split("\t", 2)
            tabs.append(((int(window_id), int(tab_index)), address))
        return tabs

    def _javascript(self, place: Place, script: str) -> str | None:
        window_id, tab_index = place
        return self._run(
            f'tell application "Safari" to do JavaScript {literal(script)}'
            f" in tab {tab_index} of window id {window_id}"
        )


def _front_place(run: Run) -> Place:
    """Where the current tab of Safari's front window is."""
    if run('return (application "Safari" is running) as text') != "true":
        raise SafariError("Safari isn't running.")
    try:
        answer = run(
            'tell application "Safari" to return (id of front window as text) & " " & '
            "(index of current tab of front window as text)"
        )
    except SafariError as error:
        if error.number == NO_SUCH_OBJECT:
            raise SafariError("Safari has no window open.", error.number) from error
        raise
    window_id, tab_index = str(answer).split()
    return int(window_id), int(tab_index)


def _without_fragment(address: str) -> str:
    return address.split("#", 1)[0]
