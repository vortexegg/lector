"""scripts/corpus.py: keeping captures on disk, waiting for a page to settle, and capturing a
list of pages."""

import json
from pathlib import Path

import corpus
import pytest
from corpus import (
    Capture,
    PlaywrightTab,
    TabGone,
    Target,
    capture_all,
    captures,
    load,
    save,
    settle,
)
from playwright.sync_api import Browser

FIXTURES = Path(__file__).parent / "page" / "fixtures"
CAPTURE = Capture(
    id="public-07",
    source="public",
    requested="https://example.com/story",
    url="https://example.com/story/",
    title="A Story",
    captured_at="2026-11-13T09:30:00+00:00",
    settled=True,
    differs_at=None,
    html="<!DOCTYPE html><html><body><p>Words.</p></body></html>",
)


def test_a_saved_capture_loads_as_it_was(tmp_path: Path) -> None:
    directory = save(CAPTURE, tmp_path)
    assert directory == tmp_path / "public-07"
    assert sorted(path.name for path in directory.iterdir()) == ["meta.json", "page.html"]
    assert load(directory) == CAPTURE


def test_a_capture_saved_with_what_was_read_live_loads_without_it(tmp_path: Path) -> None:
    """Captures taken before the page script's reading stopped being kept still hold it."""
    directory = save(CAPTURE, tmp_path)
    (directory / "sentences.json").write_text('[{"t": "Words.", "p": 0}]\n')
    assert load(directory) == CAPTURE


def test_only_finished_captures_are_listed(tmp_path: Path) -> None:
    save(CAPTURE, tmp_path)
    # A run stopped part way through a save leaves a directory with no meta.json.
    (tmp_path / "public-08").mkdir()
    (tmp_path / "public-08" / "page.html").write_text("<p>Half.</p>")
    assert captures(tmp_path) == [tmp_path / "public-07"]
    assert captures(tmp_path / "absent") == []


class Clock:
    """Time that passes only when the code under test sleeps."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class Probed:
    """A tab that answers the settle probe from a list, one answer per probe, repeating the
    last, and any other script with "ok"."""

    def __init__(self, *answers: tuple[float, str, str, int]) -> None:
        self.answers = list(answers)

    def load(self, url: str) -> None:
        pass

    def javascript(self, script: str) -> str | None:
        if script != corpus.PROBE:
            return "ok"
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return json.dumps(answer)


def test_a_new_page_has_settled_once_its_text_stops_changing() -> None:
    clock = Clock()
    tab = Probed(
        (1.0, "complete", "https://old.example/", 900),
        (2.0, "loading", "https://new.example/", 0),
        (2.0, "complete", "https://new.example/", 400),
        (2.0, "complete", "https://new.example/", 650),
    )
    assert settle(tab, previous=1.0, clock=clock, sleep=clock.sleep)
    # The text stopped changing at the fourth probe, and stayed the same for QUIET_S.
    assert clock.now == pytest.approx(3 * corpus.POLL_S + corpus.QUIET_S)


def test_a_page_whose_text_keeps_changing_has_not_settled_by_the_limit() -> None:
    clock = Clock()
    lengths = range(1, 1000)
    tab = Probed(*[(2.0, "complete", "https://new.example/", n) for n in lengths])
    assert not settle(tab, previous=1.0, clock=clock, sleep=clock.sleep)
    assert clock.now == pytest.approx(corpus.LIMIT_S)


def test_the_old_page_and_a_blank_page_are_not_the_new_page() -> None:
    for answer in [
        (1.0, "complete", "https://old.example/", 900),
        (2.0, "complete", "about:blank", 0),
    ]:
        clock = Clock()
        assert not settle(Probed(answer), previous=1.0, clock=clock, sleep=clock.sleep)


def test_a_probe_that_fails_while_the_page_changes_is_asked_again() -> None:
    class Navigating(Probed):
        def __init__(self) -> None:
            super().__init__((2.0, "complete", "https://new.example/", 400))
            self.failures = 2

        def javascript(self, script: str) -> str | None:
            if script == corpus.PROBE and self.failures > 0:
                self.failures -= 1
                raise RuntimeError("Execution context was destroyed")
            return super().javascript(script)

    clock = Clock()
    assert settle(Navigating(), previous=1.0, clock=clock, sleep=clock.sleep)


def test_a_page_safari_could_not_load_is_a_failure_and_is_not_saved(
    tmp_path: Path, quick: None
) -> None:
    class Unloaded(Probed):
        def javascript(self, script: str) -> str | None:
            if "location.href, document.title" in script:
                return json.dumps(["safari-resource:/ErrorPage.html", "Error"])
            return super().javascript(script)

    tab = Unloaded(
        (1.0, "complete", "https://old.example/", 900),
        (2.0, "complete", "safari-resource:/ErrorPage.html", 300),
    )
    outcome = capture_all([Target("a", "https://a.example/")], tab, "brickle", tmp_path)
    assert [name for name, _ in outcome.failed] == ["a"]
    assert "safari-resource:/ErrorPage.html" in outcome.failed[0][1]
    assert captures(tmp_path) == []


def test_a_tab_still_blank_is_a_failure_and_is_not_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(corpus, "LIMIT_S", 0.5)

    class Blank(Probed):
        def javascript(self, script: str) -> str | None:
            if "location.href, document.title" in script:
                return json.dumps(["about:blank", ""])
            return super().javascript(script)

    tab = Blank((1.0, "complete", "about:blank", 0))
    outcome = capture_all([Target("a", "https://a.example/")], tab, "brickle", tmp_path)
    assert outcome.failed == [("a", "the page never loaded: the tab is still blank")]
    assert captures(tmp_path) == []


@pytest.fixture
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    """A page counts as settled after a short quiet spell, so the tests run quickly."""
    monkeypatch.setattr(corpus, "QUIET_S", 0.3)


def test_capturing_saves_each_page(browser: Browser, tmp_path: Path, quick: None) -> None:
    targets = [
        Target("fixture-article", (FIXTURES / "article.html").as_uri()),
        Target("fixture-styled", (FIXTURES / "styled.html").as_uri()),
    ]
    tab = PlaywrightTab(browser)
    outcome = capture_all(targets, tab, "public", tmp_path)
    assert outcome.captured == ["fixture-article", "fixture-styled"]
    article = load(tmp_path / "fixture-article")
    assert article.title == "The Quiet Orchard"
    assert article.url == article.requested == targets[0].url
    assert article.settled
    assert article.differs_at is None
    assert "data-lector-shown" in article.html


def test_a_page_captured_before_is_kept(browser: Browser, tmp_path: Path, quick: None) -> None:
    save(CAPTURE, tmp_path)
    targets = [Target("public-07", (FIXTURES / "article.html").as_uri())]
    outcome = capture_all(targets, PlaywrightTab(browser), "public", tmp_path)
    assert outcome.kept == ["public-07"]
    assert load(tmp_path / "public-07") == CAPTURE


def test_a_page_that_fails_is_reported_and_the_rest_are_captured(
    browser: Browser, tmp_path: Path, quick: None, capsys: pytest.CaptureFixture[str]
) -> None:
    targets = [
        Target("fixture-missing", (FIXTURES / "missing.html").as_uri()),
        Target("fixture-article", (FIXTURES / "article.html").as_uri()),
    ]
    outcome = capture_all(targets, PlaywrightTab(browser), "public", tmp_path)
    assert [name for name, _ in outcome.failed] == ["fixture-missing"]
    assert outcome.captured == ["fixture-article"]
    assert captures(tmp_path) == [tmp_path / "fixture-article"]
    assert "fixture-missing: failed" in capsys.readouterr().out
    assert outcome.summary() == (
        "1 captured, 0 kept from an earlier run, 1 failed; run it again to retry the failures"
    )


def test_a_tab_that_has_gone_stops_the_run(tmp_path: Path) -> None:
    class Gone(Probed):
        def javascript(self, script: str) -> str | None:
            raise TabGone

    with pytest.raises(TabGone):
        capture_all([Target("a", "https://a.example/")], Gone(), "public", tmp_path)
