"""What Kokoro is given for a sentence, and the map from it back to the page text. The cases
are from the corpus the rules were chosen on by ear."""

import pytest

from lector.core.session import Sentence
from lector.core.spoken import Spoken, spoken


def assert_maps_into(sentence: Sentence, result: Spoken) -> None:
    """Every spoken character stands for a span of the sentence, in the sentence's order."""
    assert len(result.source) == len(result.text)
    assert all(0 <= start <= end <= len(sentence.text) for start, end in result.source)
    starts = [start for start, _ in result.source]
    assert starts == sorted(starts)


def say(text: str, marks: tuple[tuple[int, int], ...] = (), breaks: tuple[int, ...] = ()) -> str:
    """The sentence as spoken, its map checked on the way."""
    sentence = Sentence(text, 0, marks, breaks)
    result = spoken(sentence)
    assert_maps_into(sentence, result)
    return result.text


# The map


def test_a_sentence_with_nothing_to_change_is_spoken_as_on_the_page() -> None:
    sentence = Sentence("Dr. Ada Park walked the rows at dawn.", 0)
    result = spoken(sentence)
    assert result.text == sentence.text
    assert result.source == tuple((i, i + 1) for i in range(len(sentence.text)))


def test_a_pause_stands_for_the_empty_span_where_it_was_put() -> None:
    sentence = Sentence("40trees still bear fruit.", 0, breaks=(2,))
    result = spoken(sentence)
    assert result.text == "40, trees still bear fruit."
    assert result.source[2:4] == ((2, 2), (2, 2))
    assert result.source[4] == (2, 3)
    assert_maps_into(sentence, result)


def test_text_after_a_dropped_marker_keeps_its_own_spans() -> None:
    sentence = Sentence("A crate.1 Then nine.", 0, marks=((8, 9),))
    result = spoken(sentence)
    assert result.text == "A crate. Then nine."
    assert result.source[9:13] == ((10, 11), (11, 12), (12, 13), (13, 14))
    assert_maps_into(sentence, result)


# What only the page can tell


@pytest.mark.parametrize(
    ("text", "marks", "said"),
    [
        (
            "The first harvest filled a single crate.1 The second filled nine.",
            ((40, 41),),
            "The first harvest filled a single crate. The second filled nine.",
        ),
        (
            "Literature, and Informatics1 and more.",
            ((27, 28),),
            "Literature, and Informatics and more.",
        ),
        ("Stengers studied chemistry.[2]", ((27, 30),), "Stengers studied chemistry."),
        ("Mellitus (DM).1,2 Veterinarians", ((14, 17),), "Mellitus (DM). Veterinarians"),
        ("Ball 1", ((5, 6),), "Ball"),
        ("2]", ((0, 2),), ""),
    ],
)
def test_footnote_markers_are_not_spoken(
    text: str, marks: tuple[tuple[int, int], ...], said: str
) -> None:
    assert say(text, marks=marks) == said


@pytest.mark.parametrize(
    ("text", "breaks", "said"),
    [
        ("list 1 of 4European diplomats", (11,), "list 1 of 4, European diplomats"),
        ("1 of 5 stars2 of 5 stars", (12,), "1 of 5 stars, 2 of 5 stars"),
        ("85%Employees in key functions", (3,), "85%, Employees in key functions"),
        # Punctuation is already a pause.
        ("The short link 38VTUvK, opens new tab", (22,), "The short link 38VTUvK, opens new tab"),
        # A drop cap is a letter in a box of its own, the rest of its word in the next.
        ("Several rows of trees", (1,), "Several rows of trees"),
        ("In S everal", (4,), "In S everal"),
    ],
)
def test_a_pause_goes_where_two_boxes_meet(text: str, breaks: tuple[int, ...], said: str) -> None:
    assert say(text, breaks=breaks) == said


def test_no_pause_goes_inside_or_beside_a_dropped_marker() -> None:
    assert say("Revenue1Growth", marks=((7, 8),), breaks=(7, 8)) == "RevenueGrowth"


# Dropped


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("Stengers studied chemistry.[2] She taught.", "Stengers studied chemistry. She taught."),
        (
            "[1][2] A countercultural movement expresses it.",
            "A countercultural movement expresses it.",
        ),
        ("It was true [3–5], and [citation needed] known.", "It was true, and known."),
        ("A letter note [a] here.", "A letter note here."),
        ("[1]", ""),
        # A bracketed year isn't a citation.
        ("Google Chrome for FREE [2023]", "Google Chrome for FREE [2023]"),
    ],
)
def test_citation_brackets_are_not_spoken(text: str, said: str) -> None:
    assert say(text) == said


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("So I wrote ~25 lines of SQL.", "So I wrote 25 lines of SQL."),
        ("A ~50% chance of it.", "A 50% chance of it."),
        ("rustc + Cargo~3 minbuild", "rustc + Cargo 3 minbuild"),
        # Not before a number: a path in a home folder.
        ("Create ~/.claude-zai first.", "Create ~/.claude-zai first."),
    ],
)
def test_a_tilde_before_a_number_is_not_spoken(text: str, said: str) -> None:
    assert say(text) == said


# Addresses and names


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (
            "Forked from: https://forge.ed3d.net/ed3dnet/snippets/notes.md",
            "Forked from: forge dot ed3d dot net slash ed3dnet slash snippets slash notes dot md",
        ),
        (
            "It is here: https://www.amazon.com/dp/1609184963/.",
            "It is here: amazon dot com slash dp slash 1609184963.",
        ),
        (
            "Published: https://doi.org/10.1038/s41598-023-40125-5",
            "Published: doi dot org slash 10 dot 1038 slash s41598-023-40125-5",
        ),
        ("See www.reddit.com/r/rust today.", "See reddit dot com slash r slash rust today."),
    ],
)
def test_a_web_address_is_said_in_full_as_people_say_one(text: str, said: str) -> None:
    assert say(text) == said


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("(c) Copyright skillsyouneed.com", "(c) Copyright skills you need dot com"),
        (
            "It’s as easy as thispersondoesnotexist.com.",
            "It’s as easy as this person does not exist dot com.",
        ),
        ("forum.defcon.org", "forum dot defcon dot org"),
        (
            "Track it via techpolicytracker.org, where",
            "Track it via tech policy tracker dot org, where",
        ),
        # A name the dictionary can't split, or a short one, stays whole.
        (
            "Read it on newyorker.com and reddit.com.",
            "Read it on newyorker dot com and reddit dot com.",
        ),
        (
            "Damien Williams, damien.p.williams@charlotte.edu, is",
            "Damien Williams, damien dot p dot williams at charlotte dot edu, is",
        ),
        ("Wood mw337@kent.ac.uk, Karen", "Wood mw337 at kent dot ac dot uk, Karen"),
    ],
)
def test_a_site_or_email_is_said_with_dot_and_at_and_its_words_apart(text: str, said: str) -> None:
    assert say(text) == said


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("Even when CLAUDE_CONFIG_DIR is set.", "Even when claude config dir is set."),
        (
            "Five tables: zines, zine_products and orders.",
            "Five tables: zines, zine products and orders.",
        ),
        ("SELECT 1337, pg_typeof(1337);", "SELECT 1337, pg typeof(1337);"),
        ("Box::into_raw_with_allocator", "Box::into raw with allocator"),
        ("Ends with CLAUDE_CONFIG_DIR.", "Ends with claude config dir."),
        ("Edit parse_all.rs first.", "Edit parse_all.rs first."),
        ("The __asm__ line is there.", "The asm line is there."),
        ("I said ___.", "I said ___."),
        # Not inside a path: the path is read as written.
        ("See main/2026-02-18_z-ai notes.", "See main/2026-02-18_z-ai notes."),
    ],
)
def test_a_name_joined_with_underscores_is_said_as_words(text: str, said: str) -> None:
    assert say(text) == said
