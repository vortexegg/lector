"""Every rule the listening session settled, applied together in one order, for hearing a
sentence as the app would make it. The order matters where rules overlap: web addresses before
underscored names, K/M/B before ranges ("$16-40M"), and the page's own marks first, since they
are offsets into the page's text.
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import clean  # noqa: E402
import render2  # noqa: E402
import render3  # noqa: E402

VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
ORDINALS = ["", "First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth", "Tenth", "Eleventh", "Twelfth", "Thirteenth", "Fourteenth", "Fifteenth", "Sixteenth"]
# Words a numeral after them is a plain number for; after any other capitalised word, a name's.
CARDINAL_AFTER = {"War", "Part", "Chapter", "CHAPTER", "Volume", "Vol", "Book", "Act", "Phase", "Stage", "Type", "Class", "Level", "Bureau", "Fantasy", "Cosmopolitics", "Agalma", "Section", "Article", "Title", "Episode", "Season", "Round", "Grade"}
NAMES_AFTER = {"Richard", "Henry", "Elizabeth", "George", "Louis", "Edward", "Charles", "James", "William", "Leo", "Pius", "John", "Paul", "Benedict", "Gregory", "Federico", "Carter"}


def roman_value(numeral: str) -> int:
    total = 0
    for i, letter in enumerate(numeral):
        value = VALUES[letter]
        total += -value if i + 1 < len(numeral) and VALUES[numeral[i + 1]] > value else value
    return total


ROMAN = r"(\b[A-Za-z][\w”“’]*)? ?\b((?=[IVX]{2,}\b)X{0,3}(?:IX|IV|V?I{0,3}))\b"


def roman(text: str) -> str:
    def say(m: re.Match[str]) -> str:
        before, numeral = m.group(1), m.group(2)
        anywhere = numeral in ("II", "III")
        after_capital = before is not None and before[0].isupper()
        if not (anywhere or after_capital):
            return m.group(0)
        value = roman_value(numeral)
        prefix = (before + " ") if before else ""
        if before in NAMES_AFTER and value < len(ORDINALS):
            return f"{prefix}the {ORDINALS[value]}"
        return f"{prefix}{value}"

    return re.sub(ROMAN, say, text)


REDUNDANT = r"(?:(?:more|greater|fewer|less) than|at (?:least|most)|over|under|above|below)\s*$"


def signs(text: str) -> str:
    def say(m: re.Match[str]) -> str:
        if re.search(REDUNDANT, text[: m.start()]):
            return ""
        return render3.SIGNS[m.group(1)] + " "

    return re.sub(render3.SIGN, say, text)


def scale(text: str) -> str:
    def say(m: re.Match[str]) -> str:
        sign, number, upper, letter = m.groups()
        # A screen resolution keeps its letter: "4K video", said "four kay".
        if not sign and not upper and letter == "K" and re.fullmatch(r"\d", number):
            return m.group(0)
        span = f"{number} to {upper}" if upper else number
        return f"{sign}{span} {render3.SCALE[letter.lower()]}"

    return re.sub(r"/yr\b", " a year", re.sub(render3.SCALED, say, text))


def on_text(rule, text: str) -> str:  # type: ignore[no-untyped-def]
    """A round 1 rule takes a sentence record and answers None when it doesn't apply."""
    out = rule({"t": text})
    return text if out is None else out


def all_rules(record: dict) -> str:
    text = render3.settled(record)  # footnote markers, the pause where boxes meet, the tilde
    text = on_text(clean.citations, text)
    text = render2.url_full(text)
    text = render2.domains_full(text)
    text = on_text(clean.names, text)
    text = on_text(clean.times, text)
    text = scale(text)
    text = on_text(clean.ranges, text)
    text = signs(text)
    text = on_text(clean.multipliers, text)
    text = re.sub(r"\b1 times\b", "1 time", text)
    text = on_text(clean.latin, text)
    text = on_text(clean.number_sign, text)
    return roman(text)
