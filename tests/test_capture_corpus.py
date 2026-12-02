"""scripts/capture_corpus.py: the sample drawn from a brickle library, and the Safari window
the capture runs in, against a small library of the test's own and a stand-in for Safari."""

import re
import sqlite3
from collections import Counter
from pathlib import Path

import corpus
import pytest
from capture_corpus import Bookmark, CaptureWindow, bookmarks, main, sample, site
from corpus import TabGone, Target, capture_all, load
from playwright.sync_api import Page

from lector.safari.bridge import NO_SUCH_OBJECT, SafariError, run_applescript

FIXTURES = Path(__file__).parent / "page" / "fixtures"

# The parts of brickle's schema the sample reads.
SCHEMA = """
CREATE TABLE item (id INTEGER PRIMARY KEY, url TEXT NOT NULL, title TEXT, type TEXT,
    banished_at DATETIME);
CREATE TABLE item_saved_date (id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL,
    saved_date DATE NOT NULL);
"""


def library(directory: Path, items: list[tuple], saved: list[tuple]) -> Path:
    """A brickle library holding the items (id, url, title, banished_at) and the dates they
    were saved (item_id, saved_date)."""
    # brickle's library sits in "Application Support", so the path has a space in it.
    path = directory / "Application Support" / "brickle.db"
    path.parent.mkdir()
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    connection.executemany(
        "INSERT INTO item (id, url, title, banished_at) VALUES (?, ?, ?, ?)", items
    )
    connection.executemany("INSERT INTO item_saved_date (item_id, saved_date) VALUES (?, ?)", saved)
    connection.commit()
    connection.close()
    return path


def test_bookmarks_are_the_readable_ones_with_their_earliest_saved_date(tmp_path: Path) -> None:
    path = library(
        tmp_path,
        items=[
            (1, "https://one.example/essay", "One", None),
            (2, "https://two.example/gone", "Two", "2025-01-01 00:00:00"),
            (4, "https://four.example/paper.PDF", "Four", None),
            (5, "https://five.example/story", None, None),
            (6, "https://six.example/undated", "Six", None),
            (7, "ftp://seven.example/file", "Seven", None),
        ],
        saved=[
            (1, "2019-05-01"),
            (1, "2018-03-02"),
            (2, "2020-01-01"),
            (4, "2020-01-01"),
            (5, "2021-02-03"),
            (7, "2020-01-01"),
        ],
    )
    assert bookmarks(path) == [
        Bookmark(1, "https://one.example/essay", "One", "2018-03-02"),
        Bookmark(5, "https://five.example/story", None, "2021-02-03"),
    ]


def marks(years: dict[int, int]) -> list[Bookmark]:
    """Bookmarks saved in each year, as many as given, each on a site of its own."""
    made = []
    for year, number in years.items():
        for n in range(number):
            item = len(made) + 1
            made.append(Bookmark(item, f"https://site{item}.example/{n}", None, f"{year}-06-01"))
    return made


def test_the_sample_takes_each_year_in_turn() -> None:
    chosen = sample(marks({2019: 10, 2020: 2, 2021: 10}), count=9)
    assert Counter(bookmark.year for bookmark in chosen) == {2019: 4, 2020: 2, 2021: 3}


def test_the_sample_takes_at_most_two_from_a_site() -> None:
    same = [
        Bookmark(100 + n, f"https://{'www.' if n % 2 else ''}same.example/{n}", None, "2020-01-01")
        for n in range(10)
    ]
    chosen = sample(same + marks({2020: 5}), count=50)
    assert len(chosen) == 7
    assert Counter(site(bookmark.url) for bookmark in chosen)["same.example"] == 2


def test_the_same_seed_gives_the_same_sample_and_a_smaller_one_is_its_start() -> None:
    every = marks({2018: 30, 2019: 30, 2020: 30})
    assert sample(every, count=20) == sample(list(reversed(every)), count=20)
    assert sample(every, count=5) == sample(every, count=20)[:5]
    assert sample(every, count=20, seed=1) != sample(every, count=20)


def test_a_dry_run_lists_the_sample(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = library(
        tmp_path,
        items=[(7, "https://www.seven.example/essay", "Seven Essays", None)],
        saved=[(7, "2022-04-05")],
    )
    assert main(["--dry-run", "--library", str(path)]) == 0
    assert capsys.readouterr().out == (
        "2022  brickle-7  seven.example  Seven Essays\n1 in the sample; Safari wasn't touched.\n"
    )


def test_a_dry_run_of_one_page_names_it(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--url", "https://news.example/story", "--id", "safari-story", "--dry-run"]) == 0
    assert capsys.readouterr().out == (
        "safari-story  https://news.example/story\n1 page; Safari wasn't touched.\n"
    )


def test_one_page_needs_the_name_to_keep_it_under(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["--url", "https://news.example/story", "--dry-run"])
    assert "--url needs --id" in capsys.readouterr().err


SET_URL = re.compile(
    r'tell application "Safari" to set URL of tab 1 of window id 7 to (".*")', re.S
)
DO_JAVASCRIPT = re.compile(
    r'tell application "Safari" to do JavaScript (".*") in tab 1 of window id 7', re.S
)


class WebKitSafari:
    """Stands in for Safari behind AppleScript, with one window, id 7, whose tab is a WebKit
    page. Real AppleScript reads each string back out of its literal."""

    def __init__(self, page: Page) -> None:
        self.page = page

    def __call__(self, source: str) -> str | None:
        if match := SET_URL.fullmatch(source):
            self.page.goto(str(run_applescript(f"return {match[1]}")), wait_until="commit")
            return None
        match = DO_JAVASCRIPT.fullmatch(source)
        assert match is not None, source
        script = run_applescript(f"return {match[1]}")
        answer = self.page.evaluate("script => (0, eval)(script)", script)
        return None if answer is None else str(answer)


def test_the_capture_window_captures_a_page(
    page: Page, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(corpus, "QUIET_S", 0.3)
    page.goto("about:blank")
    window = CaptureWindow(7, WebKitSafari(page))
    url = (FIXTURES / "article.html").as_uri()
    outcome = capture_all([Target("brickle-1", url)], window, "brickle", tmp_path)
    assert outcome.captured == ["brickle-1"]
    assert load(tmp_path / "brickle-1").title == "The Quiet Orchard"


def test_opening_answers_the_new_windows_id() -> None:
    sources: list[str] = []

    def safari(source: str) -> str | None:
        sources.append(source)
        return "4242"

    assert CaptureWindow.open(safari).id == 4242
    assert 'make new document with properties {URL:"about:blank"}' in sources[0]


def test_a_closed_window_has_gone_and_other_errors_are_raised() -> None:
    def refusing(number: int):
        def safari(source: str) -> str | None:
            raise SafariError("refused", number)

        return safari

    with pytest.raises(TabGone):
        CaptureWindow(7, refusing(NO_SUCH_OBJECT)).javascript("1")
    with pytest.raises(SafariError):
        CaptureWindow(7, refusing(-1743)).load("https://example.com/")
