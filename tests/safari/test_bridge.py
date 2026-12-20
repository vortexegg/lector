# PyObjC makes its names at run time, so the type checker can't see them.
# pyright: reportAttributeAccessIssue=false
import re
from pathlib import Path

import pytest
from playwright.sync_api import Page

from lector.safari import page_script
from lector.safari.bridge import (
    LIST_TABS,
    NO_SUCH_OBJECT,
    TAB_LINES,
    SafariError,
    SafariTab,
    literal,
    run_applescript,
)
from lector.safari.contract import GONE, TickState, parse_init

FIXTURES = Path(__file__).parents[1] / "page" / "fixtures"
OTHER_PAGE = (FIXTURES / "headings.html").as_uri()
INIT_ANSWER = Path(__file__).parents[1] / "contract" / "init-answer.json"
IS_RUNNING = 'return (application "Safari" is running) as text'
FRONT_TAB = "(index of current tab of front window as text)"
DO_JAVASCRIPT = re.compile(
    r'tell application "Safari" to do JavaScript (".*") in tab (\d+) of window id (\d+)', re.S
)


class WebKitSafari:
    """Stands in for Safari behind AppleScript, with WebKit pages for its tabs, each at a
    window's id and a place in that window. It runs each `do JavaScript` in the page at its
    tab, after real AppleScript has read the JavaScript back out of its string literal, and
    answers the list of every tab as Safari would. The reading's page starts in tab 2 of
    window 77, which is the current tab of the front window until `front` is moved."""

    def __init__(self, page: Page) -> None:
        self.page = page
        self.tabs: dict[tuple[int, int], Page] = {(77, 2): page}
        self.front = (77, 2)
        self.places: list[tuple[int, int]] = []
        self.listings = 0

    def move(self, window_id: int, tab_index: int) -> None:
        """Moves the reading's page to another tab, as dragging its tab does, or closing a
        tab before it."""
        (place,) = [place for place, page in self.tabs.items() if page is self.page]
        del self.tabs[place]
        self.tabs[window_id, tab_index] = self.page

    def open(self, window_id: int, tab_index: int, url: str) -> Page:
        """Opens another page in a tab of its own."""
        page = self.page.context.new_page()
        page.goto(url)
        self.tabs[window_id, tab_index] = page
        return page

    def __call__(self, source: str) -> str | None:
        if source == LIST_TABS:
            self.listings += 1
            return "\n".join(f"{w}\t{i}\t{page.url}" for (w, i), page in sorted(self.tabs.items()))
        if source == IS_RUNNING:
            return "true"
        if source.endswith(FRONT_TAB):
            window_id, tab_index = self.front
            return f"{window_id} {tab_index}"
        match = DO_JAVASCRIPT.fullmatch(source)
        assert match is not None, source
        tab_index, window_id = int(match[2]), int(match[3])
        self.places.append((tab_index, window_id))
        page = self.tabs.get((window_id, tab_index))
        if page is None:
            raise SafariError(
                f"Can’t get tab {tab_index} of window id {window_id}.", NO_SUCH_OBJECT
            )
        script = run_applescript(f"return {match[1]}")
        answer = page.evaluate("script => (0, eval)(script)", script)
        return None if answer is None else str(answer)


@pytest.fixture
def safari(page: Page) -> WebKitSafari:
    page.goto((FIXTURES / "article.html").as_uri())
    return WebKitSafari(page)


def started(safari: WebKitSafari) -> SafariTab:
    tab = SafariTab(77, 2, run=safari)
    tab.start()
    return tab


def lector_globals(page: Page) -> object:
    return page.evaluate("() => [typeof window.__lector, CSS.highlights.size]")


@pytest.mark.parametrize(
    "text",
    ['say "hi"', "a\\b", "end\\", "line\nbreak\r\ttab", "\u2028 \u2029", "⌥ 🎧 “quoted”", ""],
)
def test_a_literal_reads_back_as_the_same_text(text: str) -> None:
    assert run_applescript(f"return {literal(text)}") == text


def test_the_page_script_survives_being_put_in_a_literal() -> None:
    script = page_script()
    assert run_applescript(f"return {literal(script)}") == script


def test_the_list_of_tabs_has_a_line_for_each_tab() -> None:
    # Safari's two answers, given as literal lists: a tab with no page has no address, and a
    # window can have no tabs while it closes.
    answers = (
        "set ids to {77, 88, 99}\n"
        'set addresses to {{"https://a.example/x", missing value}, {}, {"https://b.example/y#z"}}\n'
    )
    assert run_applescript(answers + TAB_LINES) == (
        "77\t1\thttps://a.example/x\n77\t2\t\n99\t1\thttps://b.example/y#z"
    )


def test_an_applescript_error_carries_its_number() -> None:
    with pytest.raises(SafariError) as raised:
        run_applescript('error "no such tab" number -1728')
    assert raised.value.number == NO_SUCH_OBJECT
    assert str(raised.value) == "no such tab"


def test_start_injects_the_page_script_and_answers_its_sentences(safari: WebKitSafari) -> None:
    tab = SafariTab(77, 2, run=safari)
    assert tab.start() == parse_init(INIT_ANSWER.read_text(encoding="utf-8"))
    assert set(safari.places) == {(2, 77)}


def test_a_tick_highlights_and_hands_over_the_keys(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.page.keyboard.press("Alt+ArrowRight")
    assert tab.tick(TickState(3)) == '[{"cmd":"next"}]'
    assert tab.tick(TickState(3)) == "[]"
    assert lector_globals(safari.page) == ["object", 1]


def test_a_reading_whose_page_is_in_the_front_tab_is_in_front(safari: WebKitSafari) -> None:
    assert started(safari).in_front()


def test_a_reading_is_not_in_front_while_another_page_is(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.open(77, 3, OTHER_PAGE)
    # The other page has a page script too, another reading's.
    SafariTab(77, 3, run=safari).start()
    safari.front = (77, 3)
    assert not tab.in_front()


def test_the_same_page_open_in_the_front_tab_is_not_the_reading_s(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.open(77, 3, safari.page.url)
    safari.front = (77, 3)
    assert not tab.in_front()


def test_a_reading_whose_tab_moved_to_the_front_is_in_front(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.move(88, 1)
    safari.front = (88, 1)
    assert tab.in_front()


def test_a_page_reloaded_since_start_has_gone(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.page.reload()
    assert tab.tick(TickState(0)) == GONE


def test_another_readings_page_script_is_gone_to_this_one(safari: WebKitSafari) -> None:
    tab = started(safari)
    started(safari)
    assert tab.tick(TickState(0)) == GONE


def test_a_tab_moved_along_its_window_keeps_its_reading(safari: WebKitSafari) -> None:
    # Closing the tab before the reading's moves it one place to the left.
    tab = started(safari)
    safari.move(77, 1)
    safari.page.keyboard.press("Alt+ArrowRight")
    assert tab.tick(TickState(3)) == '[{"cmd":"next"}]'
    assert safari.places[-1] == (1, 77)
    assert lector_globals(safari.page) == ["object", 1]


def test_a_tab_found_again_is_asked_where_it_was_found(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.move(77, 1)
    tab.tick(TickState(3))
    listings, calls = safari.listings, len(safari.places)
    assert tab.tick(TickState(4)) == "[]"
    assert (safari.listings, safari.places[calls:]) == (listings, [(1, 77)])


def test_a_tab_whose_place_another_page_took_keeps_its_reading(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.move(77, 3)
    safari.open(77, 2, OTHER_PAGE)
    assert tab.tick(TickState(3)) == "[]"
    assert safari.places[-1] == (3, 77)


def test_a_tab_dragged_to_another_window_keeps_its_reading(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.move(88, 1)
    assert tab.tick(TickState(3)) == "[]"
    assert safari.places[-1] == (1, 88)


def test_of_two_tabs_showing_the_page_the_one_with_this_reading_is_found(
    safari: WebKitSafari,
) -> None:
    tab = started(safari)
    safari.move(77, 3)
    safari.open(77, 1, safari.page.url)
    assert tab.tick(TickState(3)) == "[]"
    assert safari.places[-2:] == [(1, 77), (3, 77)]


def test_a_moved_tab_is_looked_for_in_its_own_window_first(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.move(77, 3)
    safari.open(66, 1, safari.page.url)
    assert tab.tick(TickState(3)) == "[]"
    assert (1, 66) not in safari.places


def test_a_moved_tab_is_looked_for_only_in_tabs_showing_its_page(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.move(77, 3)
    safari.open(77, 1, OTHER_PAGE)
    assert tab.tick(TickState(3)) == "[]"
    assert (1, 77) not in safari.places


def test_a_moved_tab_is_found_after_the_page_went_to_a_fragment(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.page.evaluate("() => { location.hash = 'notes'; }")
    safari.move(77, 1)
    assert tab.tick(TickState(3)) == "[]"


def test_a_page_no_tab_shows_has_gone(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.tabs.clear()
    assert tab.tick(TickState(0)) == GONE


def test_destroy_reaches_a_moved_tab(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.move(88, 1)
    tab.destroy()
    assert lector_globals(safari.page) == ["undefined", 0]


def test_destroy_removes_the_page_script_once(safari: WebKitSafari) -> None:
    tab = started(safari)
    tab.destroy()
    assert lector_globals(safari.page) == ["undefined", 0]
    calls = len(safari.places)
    tab.destroy()
    assert len(safari.places) == calls


def test_destroy_leaves_another_readings_page_script(safari: WebKitSafari) -> None:
    tab = started(safari)
    started(safari)
    tab.destroy()
    assert lector_globals(safari.page) == ["object", 1]


def test_an_error_thrown_on_the_page_is_raised_with_its_message(safari: WebKitSafari) -> None:
    tab = started(safari)
    safari.page.evaluate("() => { window.__lector.tick = () => { throw new Error('broken'); }; }")
    with pytest.raises(SafariError, match="the page script failed: Error: broken"):
        tab.tick(TickState(0))


def test_a_page_script_that_does_not_load_is_an_error() -> None:
    tab = SafariTab(77, 2, run=lambda _: None)
    with pytest.raises(SafariError, match="the page script didn't load"):
        tab.start()


class Refusing:
    """Stands in for Safari when the tab is closed, or for any other error: every
    `do JavaScript` fails, and no tab is open."""

    def __init__(self, number: int) -> None:
        self.number = number
        self.calls = 0

    def __call__(self, source: str) -> str | None:
        self.calls += 1
        if source == LIST_TABS:
            return ""
        raise SafariError("Can’t get tab 2 of window id 77.", self.number)


def test_a_closed_tab_has_gone() -> None:
    assert SafariTab(77, 2, run=Refusing(NO_SUCH_OBJECT)).tick(TickState(0)) == GONE


def test_a_tab_that_answers_nothing_has_gone() -> None:
    # Safari's answer for a tab still closing, whose page runs no JavaScript.
    assert SafariTab(77, 2, run=lambda _: None).tick(TickState(0)) == GONE


def test_any_other_safari_error_is_raised() -> None:
    with pytest.raises(SafariError):
        SafariTab(77, 2, run=Refusing(-1743)).tick(TickState(0))


def test_destroying_a_closed_tab_does_nothing_and_asks_only_the_first_time() -> None:
    safari = Refusing(NO_SUCH_OBJECT)
    tab = SafariTab(77, 2, run=safari)
    tab.destroy()
    calls = safari.calls
    tab.destroy()
    assert safari.calls == calls


class Scripted:
    """Answers each AppleScript source with the next answer, recording the sources."""

    def __init__(self, *answers: str | SafariError) -> None:
        self.answers = list(answers)
        self.sources: list[str] = []

    def __call__(self, source: str) -> str | None:
        self.sources.append(source)
        answer = self.answers.pop(0)
        if isinstance(answer, SafariError):
            raise answer
        return answer


def test_front_finds_the_current_tab_of_the_front_window() -> None:
    safari = Scripted("true", "77 2", "[]")
    tab = SafariTab.front(run=safari)
    tab.tick(TickState(0))
    assert safari.sources[-1].endswith(" in tab 2 of window id 77")


def test_front_refuses_rather_than_launching_safari() -> None:
    safari = Scripted("false")
    with pytest.raises(SafariError, match="Safari isn't running"):
        SafariTab.front(run=safari)
    assert len(safari.sources) == 1
    assert "tell" not in safari.sources[0]


def test_in_front_refuses_rather_than_launching_safari() -> None:
    safari = Scripted("false")
    with pytest.raises(SafariError, match="Safari isn't running"):
        SafariTab(77, 2, run=safari).in_front()
    assert len(safari.sources) == 1
    assert "tell" not in safari.sources[0]


def test_front_says_when_safari_has_no_window() -> None:
    safari = Scripted("true", SafariError("Can’t get window 1.", NO_SUCH_OBJECT))
    with pytest.raises(SafariError, match="Safari has no window open"):
        SafariTab.front(run=safari)
