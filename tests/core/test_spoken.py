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
