import json
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page, Request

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


def paragraphs(answer: Any) -> list[str]:
    """The text read, one string to a block: its sentences joined with spaces."""
    blocks: dict[int, list[str]] = {}
    for sentence in answer["sentences"]:
        blocks.setdefault(sentence["p"], []).append(sentence["t"])
    return [" ".join(sentences) for sentences in blocks.values()]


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


@pytest.mark.parametrize(("fixture", "count"), [("article.html", 16), ("no-article.html", 7)])
def test_init_answers_meet_the_python_contract(page: Page, fixture: str, count: int) -> None:
    open_fixture(page, fixture)
    inject(page)
    assert len(parse_init(json.dumps(init(page))).sentences) == count


def test_init_answers_the_page_s_title_with_its_whitespace_collapsed(page: Page) -> None:
    open_fixture(page, "article.html")
    page.evaluate("document.title = '  The Quiet\\n\\t Orchard '")
    inject(page)
    assert init(page)["title"] == "The Quiet Orchard"


def test_a_page_with_no_article_element_is_read(page: Page) -> None:
    open_fixture(page, "no-article.html")
    inject(page)
    assert texts(init(page)) == [
        "Notes on Rain",
        "Rain in the valley comes from the west.",
        "It arrives in the afternoon, mostly.",
        "Farmers here read the clouds over the ridge.",
        "A grey ridge means a wet evening.",
        "Nobody trusts the forecast on the radio.",
        "Most read this week.",
    ]


def test_text_split_by_line_breaks_is_read_as_paragraphs(page: Page) -> None:
    """Paul Graham's essays are text in a table cell, split into paragraphs by <br>s."""
    open_fixture(page, "essay.html")
    inject(page)
    assert paragraphs(init(page)) == [
        "November 2026",
        "The best time to plant a tree was twenty years ago. The second best time is now, and"
        " most people who say so have never planted one themselves.",
        "Start with the hole. It should be twice as wide as the roots and no deeper than they"
        " are, because a tree planted too deep slowly drowns.",
        "Then water it every week for a year. Nobody remembers this part, and it is the part"
        " that decides whether the tree lives.",
    ]


def test_a_list_items_own_text_is_read_above_its_sub_list(page: Page) -> None:
    open_fixture(page, "nested-list.html")
    inject(page)
    assert paragraphs(init(page))[2:7] == [
        "Batteries would get cheap enough to change how houses are heated.",
        "Right about the price, wrong about the houses.",
        "Heat pumps did more than batteries did.",
        "Nobody would read long articles any more.",
        "Wrong, and you are reading one.",
    ]


def test_each_piece_is_placed_in_order_not_at_its_first_match(page: Page) -> None:
    """Readability keeps a teaser the page's style sheet hides, and the page shows the same
    words again after the article. Placing each piece at its first match after the one before
    would put the teaser there and lose every paragraph after it."""
    open_fixture(page, "repeated.html")
    inject(page)
    assert paragraphs(init(page)) == [
        "The ferry to the island runs twice a day in summer and once a day in winter, when the"
        " crossing can take twice as long as the timetable says.",
        "Most of the passengers are islanders coming back from the market on the mainland,"
        " carrying more than the ferry company allows.",
        "The captain has run the crossing for thirty years and has never once turned back,"
        " though he has waited out a storm at the pier more than once.",
    ]


def test_init_fetches_nothing(page: Page) -> None:
    """Readability reads a copy of the page and gives lazy images their real address in it,
    which must not load them."""
    page.set_content(
        "<article><p>The orchard was planted in 1961 and still bears fruit every autumn, though"
        " nobody has pruned it for thirty years.</p>"
        '<img src="data:," data-src="https://lector.invalid/lazy.jpg"></article>'
    )
    requested: list[str] = []

    def record(request: Request) -> None:
        requested.append(request.url)

    page.on("request", record)
    inject(page)
    init(page)
    assert requested == []


def test_a_sentence_with_emoji_highlights_exactly_its_text(page: Page) -> None:
    """Offsets count UTF-16 units, in which an emoji is two."""
    page.set_content("<p>Apples 🍎 grow in the valley. Pears grow along the wall 🍐</p>")
    inject(page)
    sentences = texts(init(page))
    assert sentences == ["Apples 🍎 grow in the valley.", "Pears grow along the wall 🍐"]
    for index, text in enumerate(sentences):
        tick(page, {"cur": index})
        assert highlighted(page) == [text]


def test_a_page_with_no_text_answers_no_sentences(page: Page) -> None:
    page.set_content("<p>   </p>")
    inject(page)
    assert init(page)["sentences"] == []


def test_a_paragraph_readability_cut_into_is_read_whole_from_the_page(page: Page) -> None:
    """Readability deletes any element whose class says "comment", which took Wikipedia's
    pronunciation out of an opening paragraph."""
    open_fixture(page, "cut.html")
    inject(page)
    assert paragraphs(init(page))[0] == (
        "Ada Park (say AY-da) is a botanist who has spent thirty years bringing old orchards"
        " back into fruit."
    )


def test_a_cut_paragraph_holding_math_is_not_read(page: Page) -> None:
    """Rendered math comes with a hidden copy for screen readers, so both would be read."""
    open_fixture(page, "cut.html")
    inject(page)
    assert not any(text.startswith("She measured") for text in paragraphs(init(page)))


def test_a_cut_piece_is_not_read_across_a_piece_the_page_hides(page: Page) -> None:
    """The reference's own text, cut into, would be read from its list item, but the list item
    also holds a note the page hides, which Readability kept as a piece of its own."""
    open_fixture(page, "cut.html")
    inject(page)
    assert not any(text.startswith("Park, A.") for text in paragraphs(init(page)))


def test_an_article_in_a_wrapper_readability_deletes_is_read(page: Page) -> None:
    """The wrapper's class says "header", so Readability deletes it and reads the teasers."""
    open_fixture(page, "wrapper.html")
    inject(page)
    read = paragraphs(init(page))
    assert read[1].startswith("Ten years ago the orchard on the hill")
    assert not any(text.startswith("More from the valley") for text in read)


def test_a_line_opening_with_a_separator_the_page_hides_is_read(page: Page) -> None:
    """The comma between the name and the role is in a span the page hides."""
    open_fixture(page, "separator.html")
    inject(page)
    assert paragraphs(init(page))[2:4] == ["Ada Park", "Keeper of the orchard"]


def test_the_description_is_read_when_readability_chose_no_prose(page: Page) -> None:
    """arXiv's abstract is in a blockquote, which Readability doesn't score, so it chose the
    table of subjects and citations instead."""
    open_fixture(page, "described.html")
    inject(page)
    assert paragraphs(init(page)) == [
        "Orchard recovery on tired soil",
        "We show that orchards planted on soil farmers call tired recover within a decade when"
        " the trees are watered weekly in their first year.",
    ]


def test_a_body_split_over_containers_is_read_whole(page: Page) -> None:
    """The story's three chunks each sit in containers of their own with ads between them,
    and Readability took only the first. The tag list in a fourth container like them holds no
    prose, and the box beside the article isn't read either."""
    open_fixture(page, "continued.html")
    inject(page)
    read = paragraphs(init(page))
    assert [text[:30] for text in read] == [
        "The ferry to the island runs t",
        "Most of the passengers are isl",
        "The captain has run the crossi",
        "He says the sea has changed mo",
        "The island's school has eleven",
        "Without the ferry none of them",
        "Next year the company plans a ",
    ]


def test_headings_readability_dropped_are_read(page: Page) -> None:
    """Substack's headings have a class saying "header", so Readability drops them. A repeat
    of the title, a heading that is a link to another page, and one with a share bar between it
    and the text stay unread."""
    open_fixture(page, "headings.html")
    inject(page)
    assert [text[:30] for text in paragraphs(init(page))] == [
        "The Quiet Orchard",
        "Dr. Ada Park walked the rows a",
        "Where the trees came from",
        "Mr. Lee had planted them in 19",
        "Most of his neighbours sold up",
        "Russets and Bramleys, mostly, ",
    ]


def test_the_skip_rules_leave_only_the_article(page: Page) -> None:
    """Readability keeps a breadcrumb trail, Wikipedia's tagline, a caption and a photo credit,
    a recommendation, an infobox, a newsletter box, two calls to action, share buttons, a
    table of contents and a block of site information, and none of them is read."""
    open_fixture(page, "skipped.html")
    inject(page)
    assert [text[:30] for text in paragraphs(init(page))] == [
        "The orchard on the hill was pl",
        "Nobody pruned the trees for th",
        "The first winter's work was cu",
        "By the third autumn the orchar",
    ]


def test_a_page_the_skip_rules_empty_answers_no_sentences(page: Page) -> None:
    """A subscriber wall's prompts are calls to action, and nothing else is on the page."""
    page.set_content(
        "<main><p>Subscribe to keep reading this essay and every other essay in the archive.</p>"
        "<p>Sign in if you already have an account with the orchard trust.</p></main>"
    )
    inject(page)
    assert init(page)["sentences"] == []


def test_a_box_fixed_to_the_window_is_not_read(page: Page) -> None:
    open_fixture(page, "overlaid.html")
    inject(page)
    read = paragraphs(init(page))
    assert read[-1] == (
        "The log is now in the town museum, open at the page for the night of the great storm."
    )
    assert not any("give what you can" in text for text in read)


def test_an_article_inside_a_fixed_layer_is_read(page: Page) -> None:
    """The layer holds the whole article, as a reader view's does."""
    open_fixture(page, "fixed-page.html")
    inject(page)
    assert [text[:24] for text in paragraphs(init(page))] == [
        "The night ferry",
        "The night ferry leaves a",
        "Most of the passengers s",
    ]


def test_sections_after_the_article_are_skipped(page: Page) -> None:
    """References, a journal's back matter, links to see, names and addresses of the authors,
    comments and a reference list aren't read. Acknowledgements, prose after the links, and an
    author section that is a bio are."""
    open_fixture(page, "sections.html")
    inject(page)
    assert [text[:30] for text in paragraphs(init(page))] == [
        "Orchards left unpruned for a g",
        "The survey's volunteers measur",
        "Acknowledgements",
        "We thank the landowners who le",
        "The survey will be repeated in",
        "Contributors",
        "Ada Park has spent thirty year",
    ]


def test_the_header_outside_the_article_is_read_before_it(page: Page) -> None:
    """The headline, standfirst, byline and date sit above the article element, and the
    section label above the headline isn't read."""
    open_fixture(page, "header.html")
    inject(page)
    assert paragraphs(init(page))[:4] == [
        "The orchard that came back",
        "Forty old trees, a team of volunteers and three hard winters.",
        "Mina Okafor Orchards reporter",
        "12 November 2026",
    ]


def test_a_byline_over_two_lines_is_a_sentence_a_line_in_one_paragraph(page: Page) -> None:
    """The name and the job are in boxes of their own, with nothing between them in the page's
    text, so read as one they would run together as "OkaforOrchards"."""
    open_fixture(page, "header.html")
    inject(page)
    sentences = init(page)["sentences"]
    assert [(s["t"], s["p"]) for s in sentences[2:4]] == [
        ("Mina Okafor", 2),
        ("Orchards reporter", 2),
    ]


def test_a_byline_and_date_above_the_headline_are_read_after_it(page: Page) -> None:
    open_fixture(page, "header-above.html")
    inject(page)
    assert paragraphs(init(page))[:3] == [
        "Pears on the valley wall",
        "By Ada Park",
        "March 3, 2026",
    ]


def test_a_title_the_page_does_not_show_is_not_read(page: Page) -> None:
    """Paul Graham's essays show their title only as an image, so only the metadata has it."""
    open_fixture(page, "essay.html")
    inject(page)
    assert init(page)["sentences"][0] == {"t": "November 2026", "p": 0}


def test_a_byline_and_date_only_in_the_metadata_are_not_read(page: Page) -> None:
    """The fixture's meta tags name an author and a date that the page doesn't show."""
    open_fixture(page, "article.html")
    inject(page)
    sentences = init(page)["sentences"]
    assert sentences[:2] == [
        {"t": "The Quiet Orchard", "p": 0},
        {"t": "How an old orchard came back", "p": 1},
    ]
    assert not any(sentence.get("unplaced") for sentence in sentences)


def test_a_line_naming_the_author_is_read_as_the_byline(page: Page) -> None:
    """No class marks the line as a byline: the metadata's author says whose name to look for,
    and the line on the page is what's read."""
    open_fixture(page, "byline.html")
    inject(page)
    assert paragraphs(init(page))[:2] == [
        "The pear that crossed the sea",
        "Mina Okafor · Orchards desk",
    ]


def test_initials_are_not_read_as_the_byline(page: Page) -> None:
    """An avatar's initials sit in the author box before the byline."""
    open_fixture(page, "initials.html")
    inject(page)
    assert paragraphs(init(page))[:2] == ["Counting the pears", "By Mina Okafor"]


def test_an_authors_label_is_not_read_and_the_names_after_it_are(page: Page) -> None:
    open_fixture(page, "authors.html")
    inject(page)
    assert paragraphs(init(page))[:2] == ["Two keepers of the orchard", "Mina Okafor Ada Park"]


def test_an_author_line_among_the_first_short_pieces_is_read(page: Page) -> None:
    """Readability drops the author's box, and the article opens with four short pieces before
    its first prose, so the header runs on past the first of them."""
    open_fixture(page, "late-byline.html")
    inject(page)
    assert paragraphs(init(page))[:4] == [
        "A new kind of ladder",
        "6 min read",
        "Picking pears, safely.",
        "Mina Okafor",
    ]


def test_a_short_line_above_the_headline_is_a_section_label(page: Page) -> None:
    """Neither a link nor a class says so: a short line right above the headline that isn't a
    sentence or a date is the site's filing."""
    open_fixture(page, "label.html")
    inject(page)
    assert paragraphs(init(page))[0] == "The frost came early"


def test_a_figure_that_holds_the_headline_is_the_header(page: Page) -> None:
    """The hero image, the headline and the date share one figure."""
    open_fixture(page, "figure-header.html")
    inject(page)
    assert paragraphs(init(page))[:2] == ["A wall of pears", "Published: November 12, 2026"]


def test_a_standfirst_of_up_to_60_words_after_the_headline_is_read(page: Page) -> None:
    open_fixture(page, "long-dek.html")
    inject(page)
    assert paragraphs(init(page))[1].startswith("After three hard winters, a new hedge")


def test_a_table_is_read_a_row_to_a_paragraph_and_a_cell_to_a_sentence(page: Page) -> None:
    open_fixture(page, "table.html")
    inject(page)
    sentences = init(page)["sentences"]
    assert [(s["t"], s["p"]) for s in sentences[2:8]] == [
        ("Setting", 2),
        ("Purpose", 2),
        ("LOG_DIR", 3),
        ("Where each day's counts are kept", 3),
        ("LOG_TREES", 4),
        ("The trees counted, by row and number", 4),
    ]


def test_code_is_read_as_written(page: Page) -> None:
    open_fixture(page, "table.html")
    inject(page)
    assert "cd ~/orchard orchard-log --date 2026-11-12" in texts(init(page))


def test_a_file_name_that_starts_with_a_date_is_not_read_as_a_date(page: Page) -> None:
    """A gist shows its file's name under its description, and the name's prefix is a date
    only by chance. The description is read as the headline, as any title is, and the name
    is not read at all."""
    open_fixture(page, "file-view.html")
    inject(page)
    assert [text[:30] for text in paragraphs(init(page))] == [
        "Notes on orchard pruning",
        "Pruning an old orchard",
        "Start with the dead wood, whic",
        "Leave the big limbs alone for ",
    ]


def test_footnote_markers_and_boxes_that_meet_are_marked(page: Page) -> None:
    """A marker is a superscript, a link to a note, or a box named for one, holding short text:
    a superscript "th" isn't one. Bold text inside a paragraph is in the paragraph's box, a
    flex box's items are boxes of their own, and so is a floated drop cap."""
    open_fixture(page, "marked.html")
    inject(page)
    assert init(page)["sentences"][1:] == [
        {"t": "Stengers studied chemistry.[2]", "p": 1, "marks": [[27, 30]]},
        {"t": "She taught in Brussels for many years.", "p": 1},
        {"t": "It was set in the 19th century, as the notes say.3", "p": 2, "marks": [[49, 50]]},
        {"t": "A boldword inside one box stays a single word when it is read.", "p": 3},
        {"t": ">12xRevenue growth since the year before", "p": 4, "breaks": [4]},
        {"t": "Several rows of trees still stand by the old wall.", "p": 5, "breaks": [1]},
    ]


def test_a_citation_cut_inside_its_brackets_stays_with_its_sentence(page: Page) -> None:
    """WebKit's segmenter ends a sentence inside "chemistry.[2] She", after the "[", and on a
    page whose citations close a paragraph that leaves a sentence of only "2]"."""
    page.set_content(
        "<article><p>Stengers studied chemistry at the university.[2] She taught in Brussels.[3]"
        "</p><p>Prigogine won the Nobel prize for chemistry in the year 1977.[4][5]</p></article>"
    )
    inject(page)
    assert texts(init(page)) == [
        "Stengers studied chemistry at the university.[2]",
        "She taught in Brussels.[3]",
        "Prigogine won the Nobel prize for chemistry in the year 1977.[4][5]",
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
    assert texts(init(page)) == ["One sentence over two lines.", "And a second."]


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
    state = example("tick-state")
    tick(page, state)
    assert highlighted(page) == [example("init-answer")["sentences"][state["cur"]]["t"]]


def test_each_sentence_highlights_exactly_its_text(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    for index, sentence in enumerate(init(page)["sentences"]):
        tick(page, {"cur": index})
        expected = [] if sentence.get("unplaced") else [sentence["t"]]
        assert [" ".join(shown.split()) for shown in highlighted(page) or []] == expected


def test_a_current_sentence_outside_the_article_clears_the_highlight(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    count = len(init(page)["sentences"])
    tick(page, {"cur": 2})
    tick(page, {"cur": count})
    assert highlighted(page) == []
    tick(page, {"cur": 2})
    tick(page, {"cur": -1})
    assert highlighted(page) == []


# Safari repaints a highlight whose ranges change, but not one replaced or deleted in the
# registry, so the highlight must stay the same object and be emptied before it goes.
def test_the_highlight_is_one_object_for_the_whole_reading(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    first = texts(init(page))[0]
    tick(page, {"cur": 2})
    page.evaluate("() => { window.__first = CSS.highlights.get('lector-sentence'); }")
    for cur in (5, 17, 0):
        tick(page, {"cur": cur})
    assert page.evaluate("() => CSS.highlights.get('lector-sentence') === window.__first")
    assert highlighted(page) == [first]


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
