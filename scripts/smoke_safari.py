"""Check the bridge and the page script in real Safari, in a window of the script's own.

    uv run scripts/smoke_safari.py

Playwright's WebKit isn't Safari, so this checks in Safari itself what the tests check
there: the sentences `init` finds, the highlight and its style, a silent reading from the
first sentence to the last, a reading following its tab when a tab before it closes, a
reload and a closed window each ending a reading, and the page left as it was. It opens a
window on the article fixture, adds a second tab, and closes the window at the end.
It makes no sound: the reading's speech is the fake synth's silence.

Needs Safari running, with Develop ▸ Allow JavaScript from Apple Events on. The ⌥-keys
aren't pressed here: pressing them takes an Accessibility grant, and would type into
whatever window is in front. Nor is what Safari paints: the highlight is checked in the
page, and only someone watching sees whether the screen keeps up with it.
"""

import json
import statistics
import time
from collections.abc import Callable
from pathlib import Path

from lector.app.host import read
from lector.app.reader import Ended
from lector.core.engine import FakeSynth
from lector.core.session import ReadingSettings
from lector.safari.bridge import SafariError, SafariTab, literal, run_applescript
from lector.safari.contract import GONE, TickState, parse_init

TESTS = Path(__file__).parents[1] / "tests"
FIXTURE = (TESTS / "page" / "fixtures" / "article.html").as_uri()
INIT_ANSWER = TESTS / "contract" / "init-answer.json"
# The text of the highlighted sentence.
HIGHLIGHTED = (
    "[...CSS.highlights.get('lector-sentence')].map((range) => range.toString()).join('|')"
)
# What a page script could leave behind.
LEFTOVERS = (
    "JSON.stringify([typeof window.__lector, CSS.highlights.size,"
    " document.adoptedStyleSheets.length])"
)


class TimedTab:
    """A tab that times each tick, as the reading's page."""

    def __init__(self, tab: SafariTab) -> None:
        self.tab = tab
        self.ticks_ms: list[float] = []

    def tick(self, state: TickState) -> str:
        started = time.perf_counter()
        answer = self.tab.tick(state)
        self.ticks_ms.append((time.perf_counter() - started) * 1000)
        return answer

    def destroy(self) -> None:
        self.tab.destroy()


def main() -> None:
    window_id = open_window()
    try:
        check(window_id)
    finally:
        safari(f"close window id {window_id}", missing_ok=True)
    print("Smoke test passed.")


def check(window_id: int) -> None:
    def javascript(script: str, tab: int = 1) -> str | None:
        return safari(f"do JavaScript {literal(script)} in tab {tab} of window id {window_id}")

    wait_for_load(javascript)
    page_before = javascript("document.documentElement.outerHTML")

    tab = SafariTab(window_id, 1)
    answer = tab.start()
    assert answer == parse_init(INIT_ANSWER.read_text(encoding="utf-8")), answer
    sentences = answer.sentences
    print(f"ok: init found the title and the {len(sentences)} sentences WebKit finds")

    assert tab.tick(TickState(3)) == "[]"
    highlighted = javascript(HIGHLIGHTED)
    assert highlighted == sentences[3].text, highlighted
    rules = javascript(
        "document.adoptedStyleSheets.flatMap((sheet) => [...sheet.cssRules])"
        ".map((rule) => rule.cssText).join('|')"
    )
    assert rules == (
        "::highlight(lector-sentence) { background-color: rgba(255, 214, 10, 0.3); }"
    ), rules
    print("ok: the highlight covers sentence 4, styled from the adopted style sheet")

    assert tab.tick(TickState(1)) == "[]"
    moved = javascript(HIGHLIGHTED)
    assert moved == sentences[1].text, moved
    print("ok: a tick moves the highlight to the next sentence it is given")

    timed = TimedTab(tab)
    started = time.perf_counter()
    ended = read(timed, FakeSynth(), sentences, ReadingSettings("af_heart", 2.0))
    assert ended == Ended("finished"), ended
    ticks = timed.ticks_ms
    print(
        f"ok: a silent reading ran to the end in {time.perf_counter() - started:.1f} s,"
        f" {len(ticks)} ticks, Safari's answer p50 {statistics.median(ticks):.1f} ms,"
        f" max {max(ticks):.1f} ms"
    )
    assert javascript(LEFTOVERS) == '["undefined",0,0]'
    assert javascript("document.documentElement.outerHTML") == page_before
    print("ok: the page is as it was, with nothing of Lector's left")

    reloaded = SafariTab(window_id, 1)
    reloaded.start()
    javascript("location.reload()")
    assert until_gone(reloaded), "a reloaded page never answered gone"
    print("ok: a reloaded page has gone")

    wait_for_load(javascript)
    safari(
        f"make new tab at end of tabs of window id {window_id}"
        f" with properties {{URL:{literal(FIXTURE)}}}"
    )
    wait_for_load(lambda script: javascript(script, tab=2))
    following = SafariTab(window_id, 2)
    following.start()
    safari(f"close tab 1 of window id {window_id}")
    started = time.perf_counter()
    assert following.tick(TickState(2)) == "[]"
    found_ms = (time.perf_counter() - started) * 1000
    highlighted = javascript(HIGHLIGHTED)
    assert highlighted == sentences[2].text, highlighted
    following.destroy()
    assert javascript(LEFTOVERS) == '["undefined",0,0]'
    print(
        f"ok: a reading follows its tab when the tab before it closes, found again in"
        f" {found_ms:.1f} ms, and its page is left as it was"
    )

    wait_for_load(javascript)
    closed = SafariTab(window_id, 1)
    closed.start()
    safari(f"close window id {window_id}")
    assert closed.tick(TickState(0)) == GONE
    closed.destroy()
    print("ok: a closed window has gone, and destroying its page does nothing")


def open_window() -> int:
    """A new Safari window on the article fixture, by its id."""
    if run_applescript('return (application "Safari" is running) as text') != "true":
        raise SystemExit("Safari isn't running.")
    answer = safari(
        "set earlier to id of every window\n"
        f"make new document with properties {{URL:{literal(FIXTURE)}}}\n"
        "repeat with opened in windows\n"
        "if earlier does not contain {id of opened} then return id of opened as text\n"
        "end repeat"
    )
    return int(str(answer))


def safari(commands: str, *, missing_ok: bool = False) -> str | None:
    try:
        return run_applescript(f'tell application "Safari"\n{commands}\nend tell')
    except SafariError:
        if missing_ok:
            return None
        raise


def wait_for_load(javascript: Callable[[str], str | None]) -> None:
    deadline = time.monotonic() + 10
    # A new window shows a blank page, already complete, before it starts on the fixture.
    loaded = (
        f"String(location.href === {json.dumps(FIXTURE)} && document.readyState === 'complete')"
    )
    while javascript(loaded) != "true":
        assert time.monotonic() < deadline, "the page never finished loading"
        time.sleep(0.1)


def until_gone(tab: SafariTab) -> bool:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if tab.tick(TickState(0)) == GONE:
            return True
        time.sleep(0.04)
    return False


if __name__ == "__main__":
    main()
