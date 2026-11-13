import json
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page

from lector.core.session import (
    ChangeSpeed,
    NextParagraph,
    NextSentence,
    PreviousParagraph,
    PreviousSentence,
    Toggle,
)
from lector.safari import page_script
from lector.safari.contract import parse_commands, parse_init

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


def tick(page: Page, state: Any) -> Any:
    return page.evaluate("state => window.__lector.tick(state)", state)


def texts(answer: Any) -> list[str]:
    return [sentence["t"] for sentence in answer["sentences"]]


def highlighted(page: Page) -> list[str] | None:
    """The text of each range in Lector's highlight, or None when there's no highlight."""
    return page.evaluate(
        """() => {
            const highlight = CSS.highlights.get("lector-sentence");
            return highlight === undefined ? null : [...highlight].map((range) => range.toString());
        }"""
    )


# The ⌥-keys, in the order of the commands in the tick-answer example.
ALT_KEYS = [
    "Alt+Space",
    "Alt+ArrowRight",
    "Alt+ArrowLeft",
    "Alt+ArrowDown",
    "Alt+ArrowUp",
    "Alt+Equal",
    "Alt+Minus",
]


# What a page script could leave behind: the DOM, adopted style sheets, highlights, globals.
SNAPSHOT = """() => ({
    html: document.documentElement.outerHTML,
    sheets: document.adoptedStyleSheets.length,
    highlights: CSS.highlights.size,
    globals: Object.getOwnPropertyNames(window).sort(),
})"""

# Records every event listener added and not yet removed, as window.__liveListeners().
LISTENER_SPY = """() => {
    const live = [];
    const add = EventTarget.prototype.addEventListener;
    const remove = EventTarget.prototype.removeEventListener;
    const capture = (options) => typeof options === "boolean" ? options : Boolean(options?.capture);
    EventTarget.prototype.addEventListener = function (type, listener, options) {
        live.push({ target: this, type, listener, capture: capture(options) });
        return add.call(this, type, listener, options);
    };
    EventTarget.prototype.removeEventListener = function (type, listener, options) {
        const index = live.findIndex((entry) =>
            entry.target === this && entry.type === type && entry.listener === listener
            && entry.capture === capture(options));
        if (index >= 0) live.splice(index, 1);
        return remove.call(this, type, listener, options);
    };
    window.__liveListeners = () => live.map((entry) => entry.type);
}"""


def test_injecting_defines_the_page_and_completes_with_ok(page: Page) -> None:
    open_fixture(page, "article.html")
    assert inject(page) == "ok"
    assert page.evaluate("typeof window.__lector.init") == "function"
    assert page.evaluate("window.__lector.token") is None


def test_run_as_a_classic_script_it_adds_no_global_but_lector(page: Page) -> None:
    """Safari runs the page script as a classic script, where a declaration at its top level
    becomes a global. The other tests inject it as strict eval code, which keeps such a
    declaration local, so this one runs it as Safari does."""
    open_fixture(page, "article.html")
    before = set(page.evaluate("Object.getOwnPropertyNames(window)"))
    page.add_script_tag(content=page_script())
    after = set(page.evaluate("Object.getOwnPropertyNames(window)"))
    assert after - before == {"__lector"}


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


def test_tick_highlights_the_sentence_in_the_contract_example(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    tick(page, example("tick-state"))
    assert highlighted(page) == ["She counted forty trees that still bore fruit."]


def test_each_sentence_highlights_exactly_its_text(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    sentences = texts(init(page))
    for index, text in enumerate(sentences):
        tick(page, {"cur": index})
        assert highlighted(page) == [text]


def test_a_current_sentence_outside_the_article_clears_the_highlight(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    tick(page, {"cur": 2})
    tick(page, {"cur": 16})
    assert highlighted(page) == []
    tick(page, {"cur": 2})
    tick(page, {"cur": -1})
    assert highlighted(page) == []


# Safari repaints a highlight whose ranges change, but not one replaced or deleted in the
# registry, so the highlight must stay the same object and be emptied before it goes.
def test_the_highlight_is_one_object_for_the_whole_reading(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    tick(page, {"cur": 2})
    page.evaluate("() => { window.__first = CSS.highlights.get('lector-sentence'); }")
    for cur in (5, 16, 0):
        tick(page, {"cur": cur})
    assert page.evaluate("() => CSS.highlights.get('lector-sentence') === window.__first")
    assert highlighted(page) == ["The Quiet Orchard"]


def test_destroy_empties_the_highlight_before_removing_it(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    tick(page, {"cur": 3})
    page.evaluate("() => { window.__shown = CSS.highlights.get('lector-sentence'); }")
    page.evaluate("window.__lector.destroy()")
    assert page.evaluate("() => window.__shown.size") == 0


def test_tick_answers_no_commands_when_none_were_given(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    assert tick(page, {"cur": 0}) == []


@pytest.mark.parametrize("injections", [1, 2])
def test_the_page_is_left_as_it_was(page: Page, injections: int) -> None:
    open_fixture(page, "article.html")
    page.evaluate(LISTENER_SPY)
    before = page.evaluate(SNAPSHOT)
    for _ in range(injections):
        inject(page)
        init(page)
        tick(page, {"cur": 3})
    during = page.evaluate(SNAPSHOT)
    assert during["html"] == before["html"]
    assert (during["sheets"], during["highlights"]) == (before["sheets"] + 1, 1)
    page.evaluate("window.__lector.destroy()")
    assert page.evaluate(SNAPSHOT) == before
    assert page.evaluate("window.__liveListeners()") == []


def test_the_alt_keys_give_the_commands_in_the_contract_example(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    for key in ALT_KEYS:
        page.keyboard.press(key)
    answer = tick(page, {"cur": 0})
    assert answer == example("tick-answer")
    assert parse_commands(json.dumps(answer)) == (
        Toggle(),
        NextSentence(),
        PreviousSentence(),
        NextParagraph(),
        PreviousParagraph(),
        ChangeSpeed(0.05),
        ChangeSpeed(-0.05),
    )


def test_tick_hands_each_command_over_once(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    page.keyboard.press("Alt+ArrowRight")
    assert tick(page, {"cur": 0}) == [{"cmd": "next"}]
    assert tick(page, {"cur": 0}) == []


@pytest.mark.parametrize(
    "key",
    [
        "ArrowRight",
        "Alt+Shift+ArrowRight",
        "Alt+Meta+ArrowRight",
        "Alt+Control+ArrowRight",
        "Alt+KeyA",
    ],
)
def test_other_keys_give_no_command(page: Page, key: str) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    page.keyboard.press(key)
    assert tick(page, {"cur": 0}) == []


@pytest.mark.parametrize("field", ["input", "textarea", "select", "[contenteditable]"])
def test_alt_keys_in_a_text_field_give_no_command(page: Page, field: str) -> None:
    page.set_content(
        "<p>Text to read.</p><input><textarea></textarea>"
        "<select><option>One</option></select><div contenteditable>Editable.</div>"
    )
    inject(page)
    init(page)
    page.focus(field)
    page.keyboard.press("Alt+ArrowRight")
    assert tick(page, {"cur": 0}) == []


def test_holding_an_alt_key_gives_one_command(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    page.keyboard.down("Alt")
    for _ in range(3):
        page.keyboard.down("ArrowRight")
    page.keyboard.up("ArrowRight")
    page.keyboard.up("Alt")
    assert tick(page, {"cur": 0}) == [{"cmd": "next"}]


def test_an_alt_key_reaches_the_page_with_its_default_prevented(page: Page) -> None:
    # Prevented, so Safari doesn't also scroll the page on ⌥↓; not stopped, so the page's
    # own listeners still see the key.
    open_fixture(page, "article.html")
    page.evaluate(
        "window.addEventListener('keydown', (event) => {"
        " window.prevented = event.defaultPrevented; })"
    )
    inject(page)
    init(page)
    page.keyboard.press("Alt+ArrowDown")
    assert page.evaluate("window.prevented") is True
    page.keyboard.press("Alt+KeyA")
    assert page.evaluate("window.prevented") is False
