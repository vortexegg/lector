import json
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page

from lector.safari import page_script
from lector.safari.contract import parse_init

FIXTURES = Path(__file__).parent / "fixtures"
CONTRACT = Path(__file__).parents[1] / "contract"
TOKEN = "3f9c2d71e8a64b05"


def example(name: str) -> Any:
    return json.loads((CONTRACT / f"{name}.json").read_text(encoding="utf-8"))


def open_fixture(page: Page, name: str) -> None:
    page.goto((FIXTURES / name).as_uri())


def inject(page: Page) -> object:
    """Runs the page script as the app does, as a script whose completion value comes back."""
    return page.evaluate("script => (0, eval)(script)", page_script())


def init(page: Page) -> Any:
    return page.evaluate("request => window.__lector.init(request)", {"token": TOKEN})


def texts(answer: Any) -> list[str]:
    return [sentence["t"] for sentence in answer["sentences"]]


def test_injecting_defines_the_page_and_completes_with_ok(page: Page) -> None:
    open_fixture(page, "article.html")
    assert inject(page) == "ok"
    assert page.evaluate("typeof window.__lector.init") == "function"
    assert page.evaluate("window.__lector.token") is None


def test_init_on_the_article_gives_its_contract_example(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    answer = page.evaluate("request => window.__lector.init(request)", example("init-request"))
    assert answer == example("init-answer")
    assert page.evaluate("window.__lector.token") == TOKEN


@pytest.mark.parametrize(("fixture", "count"), [("article.html", 16), ("no-article.html", 6)])
def test_init_answers_meet_the_python_contract(page: Page, fixture: str, count: int) -> None:
    open_fixture(page, fixture)
    inject(page)
    assert len(parse_init(json.dumps(init(page)))) == count


def test_without_an_article_the_densest_parent_is_read(page: Page) -> None:
    open_fixture(page, "no-article.html")
    inject(page)
    assert texts(init(page)) == [
        "Notes on Rain",
        "Rain in the valley comes from the west.",
        "It arrives in the afternoon, mostly.",
        "Farmers here read the clouds over the ridge.",
        "A grey ridge means a wet evening.",
        "Nobody trusts the forecast on the radio.",
    ]


def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
    page.set_content(
        "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
        "It was 3 p.m. in the U.S. then.</p>"
    )
    inject(page)
    assert texts(init(page)) == [
        "Dr. Smith met Mrs. Jones and Prof. Okafor.",
        "They talked.",
        "It was 3 p.m. in the U.S. then.",
    ]


def test_a_line_break_inside_a_sentence_does_not_end_it(page: Page) -> None:
    page.set_content("<p>One sentence\nover two lines. And a\u2028second.</p>")
    inject(page)
    assert texts(init(page)) == ["One sentence\nover two lines.", "And a\u2028second."]


def test_injecting_again_replaces_the_earlier_page(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    inject(page)
    assert page.evaluate("window.__lector.token") is None


def test_destroy_removes_the_global(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    page.evaluate("window.__lector.destroy()")
    assert page.evaluate("'__lector' in window") is False
