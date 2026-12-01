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


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (
            "said Bruce Damer (opens a new tab), a Santa Cruz biochemist",
            "said Bruce Damer, a Santa Cruz biochemist",
        ),
        ("Listen on Spotify (opens a new tab) or TuneIn.", "Listen on Spotify or TuneIn."),
        (
            "Damer views their “hot spring hypothesis (opens a new tab)” as an extension.",
            "Damer views their “hot spring hypothesis” as an extension.",
        ),
        (
            "A 2010 analysis suggested (Opens in a new window) that it fails.",
            "A 2010 analysis suggested that it fails.",
        ),
        ("Read the report (opens in new tab).", "Read the report."),
        # Not a note in brackets: a link's own title is read.
        ("https://tmsnrt.rs/38VTUvK, opens new tab", "tmsnrt dot rs slash 38VTUvK, opens new tab"),
    ],
)
def test_a_new_tab_note_is_not_spoken(text: str, said: str) -> None:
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


# Numbers


def test_what_a_rule_says_instead_stands_for_what_it_replaced() -> None:
    sentence = Sentence("Meet at 5:00 today.", 0)
    result = spoken(sentence)
    assert result.text == "Meet at 5 o'clock today."
    # The "5" both share keeps its own span; the rest stands for ":00".
    assert result.source[8] == (8, 9)
    assert set(result.source[9:17]) == {(9, 12)}
    assert result.source[-6:] == tuple((i, i + 1) for i in range(13, 19))


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("Jul 13, 2023 9:00 AM", "Jul 13, 2023 9 AM"),
        ("October 16, 2024 at 6:05 a.m.", "October 16, 2024 at 6 oh 5 a.m."),
        ("It starts at 5:00, then stops.", "It starts at 5 o'clock, then stops."),
        ("Nov 12, 2026 at 3:35 PM EST", "Nov 12, 2026 at 3 35 PM EST"),
        ("05:51", "5 51"),
        # A clock time to the second isn't a time of day said this way.
        ("Logged 12:30:45 exactly.", "Logged 12:30:45 exactly."),
    ],
)
def test_a_time_is_said_as_people_say_one(text: str, said: str) -> None:
    assert say(text) == said


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (
            "A post-tax income of $100k/yr in 1969.",
            "A post-tax income of $100 thousand a year in 1969.",
        ),
        ('"$5.2M/yr", via a link', '"$5.2 million a year", via a link'),
        ("From $16-40M down to less.", "From $16 to 40 million down to less."),
        ("He owns more than 870m shares.", "He owns more than 870 million shares."),
        ("wiping $180bn (£135bn) off", "wiping $180 billion (£135 billion) off"),
        ("This post is 30k words long.", "This post is 30 thousand words long."),
        ("Qwen 3.8 27B on my laptop", "Qwen 3.8 27 billion on my laptop"),
        ("valuing the company at $4tn.", "valuing the company at $4 trillion."),
        ("a market cap of $5tn at one point", "a market cap of $5 trillion at one point"),
        # A resolution keeps its letter, and a model's name isn't a number.
        ("Around 20 minutes of 4K video.", "Around 20 minutes of 4K video."),
        ('"qwen/qwen3.5-397b-a17b"', '"qwen/qwen3.5-397b-a17b"'),
    ],
)
def test_k_m_and_b_are_said_as_thousand_million_and_billion(text: str, said: str) -> None:
    assert say(text) == said


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("Showing 1-50 of 51", "Showing 1 to 50 of 51"),
        ("It took about 6-9 months.", "It took about 6 to 9 months."),
        ("From 15–18 October.", "From 15 to 18 October."),
        ("(c) 2011-2026", "(c) 2011 to 2026"),
        # A date isn't a range.
        ("Measured 2026-11-12.", "Measured 2026-11-12."),
    ],
)
def test_a_range_is_said_with_to(text: str, said: str) -> None:
    assert say(text) == said


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("n = 24, p < 0.001).", "n = 24, p less than 0.001)."),
        ("Disk capacity (>= 2GB) and", "Disk capacity (greater than or equal to 2GB) and"),
        ("With <= 20 employees.", "With less than or equal to 20 employees."),
        ("Customers ≥ $100K revenue", "Customers greater than or equal to $100 thousand revenue"),
        ("A >10% chance of it.", "A greater than 10% chance of it."),
        (">11,900", "greater than 11,900"),
        # The words before it already say it.
        ("For more than >5 minutes at once.", "For more than 5 minutes at once."),
        # Not before a number: code.
        ("if (x < y) return", "if (x < y) return"),
    ],
)
def test_a_comparison_sign_is_said_in_words(text: str, said: str) -> None:
    assert say(text) == said


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("It was 18x faster.", "It was 18 times faster."),
        ("Slower: 1.12× the time on x64.", "Slower: 1.12 times the time on x64."),
        ("About 2.1x the cost.", "About 2.1 times the cost."),
        ("Yield: 3 to 4 servings 1x", "Yield: 3 to 4 servings 1 time"),
        ('"5826298 x 5826899 x 582697 in"', '"5826298 times 5826899 times 582697 in"'),
        ("16.5 × 16 cm on the monitor.", "16.5 times 16 cm on the monitor."),
        (">12x", "greater than 12 times"),
        # Not a multiplier: hexadecimal, and an x before a number.
        ("The value 0x1F on x64.", "The value 0x1F on x64."),
    ],
)
def test_a_multiplier_is_said_as_times(text: str, said: str) -> None:
    assert say(text) == said


def test_a_number_sign_before_a_number_is_said_as_number() -> None:
    assert say("A case that result #10 is fine, #hashtag.") == (
        "A case that result number 10 is fine, #hashtag."
    )


# Words


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("Identical to e.g. contamination.", "Identical to for example contamination."),
        ("Processes (e.g., infection), trauma.", "Processes (for example, infection), trauma."),
        ("Were “congruent,” i.e., matched.", "Were “congruent,” that is, matched."),
        ("E.g. this one.", "For example this one."),
    ],
)
def test_e_g_and_i_e_are_said_in_english(text: str, said: str) -> None:
    assert say(text) == said


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("CHAPTER II: COMPLEXITY", "CHAPTER 2: COMPLEXITY"),
        ("Roots in World War II.", "Roots in World War 2."),
        ("Detected on a lead II electrocardiogram.", "Detected on a lead 2 electrocardiogram."),
        ("Final Fantasy XIV has, at last,", "Final Fantasy 14 has, at last,"),
        ("Main sections—Bureau IV, under", "Main sections—Bureau 4, under"),
        (
            "The “lost king” Richard III from England",
            "The “lost king” Richard the Third from England",
        ),
        ("Electing Pope Leo XIV, but", "Electing Pope Leo the Fourteenth, but"),
        ("Greater VI values indicate it.", "Greater 6 values indicate it."),
        # Not after a capitalised word, or not a numeral of two letters or more.
        ("If so, IV fluid should be changed.", "If so, IV fluid should be changed."),
        ("Generation X, the first punk band", "Generation X, the first punk band"),
    ],
)
def test_a_roman_numeral_is_said_as_a_number(text: str, said: str) -> None:
    assert say(text) == said


@pytest.mark.parametrize(
    "text",
    [
        "One survey among 2,212 U.S. adults, etc., in 2022.",
        "Smith et al. found that AI, SEO and the FBI cost $1.5 billion, 5% more.",
        "Data & Society, and/or the ’90s, ± 3.",
    ],
)
def test_what_kokoro_says_well_is_left_as_it_is(text: str) -> None:
    assert say(text) == text
