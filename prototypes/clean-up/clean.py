"""The candidate clean-up rules, one at a time, for listening. Each takes a collected sentence
(collect.py's record: its text, and the page's footnote marks, joins and table heading) and
returns the text Kokoro would be given instead, or None when the rule doesn't apply.

A rule marked `listen_only` has no fix to try yet: its sentences are played as Kokoro says them
now, so the owner can say whether they need one.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

type Record = dict[str, Any]


@dataclass(frozen=True)
class Rule:
    name: str
    title: str
    # What the rule does, in a sentence, for the listening page.
    does: str
    # What finds a sentence the rule is about, as a pattern over its text, or None when the
    # page's own marks find it.
    finds: str | None
    apply: Callable[[Record], str | None]
    listen_only: bool = False


def _tidy(text: str) -> str:
    """Spaces left by a removal: none before punctuation, one at most between words."""
    text = re.sub(r"\s+([.,;:!?)\]”’])", r"\1", text)
    text = re.sub(r"\(\s*\)", "", text)
    return " ".join(text.split())


def footnotes(s: Record) -> str | None:
    marks = s.get("marks")
    if not marks:
        return None
    text = s["t"]
    for start, end in reversed(marks):
        # Keep a space where the marker stood between two words ("Informatics1 and").
        text = text[:start] + text[end:]
    return _tidy(text)


CITATION = r"\[(?:\d{1,3}[a-z]?(?:\s*[,–-]\s*\d{1,3}[a-z]?)*|citation needed|note \d+|[a-z])\]"


def citations(s: Record) -> str | None:
    if s.get("marks") or not re.search(CITATION, s["t"]):
        return None
    return _tidy(re.sub(CITATION, "", s["t"]))


URL = r"\b(?:https?://|www\.)[^\s<>()\"“”]+"


def _site(match: re.Match[str]) -> str:
    url = match.group(0).rstrip(".,;:!?)’”")
    host = re.sub(r"^(?:https?://)?(?:www\.)?", "", url).split("/")[0].split("?")[0]
    return host + match.group(0)[len(url) :]


def urls(s: Record) -> str | None:
    if not re.search(URL, s["t"]):
        return None
    return re.sub(URL, _site, s["t"])


def joins(s: Record) -> str | None:
    points = s.get("joins")
    if not points:
        return None
    text = s["t"]
    for at in reversed(points):
        # A drop cap is one letter in a box of its own: "S|everal" stays one word.
        drop_cap = text[at - 1].isalpha() and (at == 1 or text[at - 2] == " ")
        if drop_cap or not text[at - 1].isalnum():
            continue
        text = text[:at] + ", " + text[at:]
    return text if text != s["t"] else None


def table_heading(s: Record) -> str | None:
    heading = s.get("heading")
    if not heading or s.get("code"):
        return None
    return f"{heading}: {s['t']}"


TIME = r"(?<!:)\b(\d{1,2}):(\d\d)\b(?!:)(\s?[AaPp]\.?[Mm]\b\.?)?"


def _time(match: re.Match[str]) -> str:
    hour, minute = match.group(1).lstrip("0") or "12", match.group(2)
    meridiem = match.group(3) or ""
    if minute == "00":
        return f"{hour}{meridiem}" if meridiem else f"{hour} o'clock"
    if minute.startswith("0"):
        return f"{hour} oh {minute[1]}{meridiem}"
    return f"{hour} {minute}{meridiem}"


def times(s: Record) -> str | None:
    if not re.search(TIME, s["t"]):
        return None
    return re.sub(TIME, _time, s["t"])


MULTIPLIER = r"\b(\d+(?:\.\d+)?)\s?[×x](?=\W|$)"


def multipliers(s: Record) -> str | None:
    if not re.search(MULTIPLIER, s["t"]):
        return None
    return re.sub(MULTIPLIER, r"\1 times", s["t"])


RANGE = r"(?<![\w.-])(\d+)\s?[–-]\s?(\d+)(?![\w-])"


def ranges(s: Record) -> str | None:
    if not re.search(RANGE, s["t"]):
        return None
    return re.sub(RANGE, r"\1 to \2", s["t"])


LATIN = {"e.g.": "for example", "i.e.": "that is"}


def latin(s: Record) -> str | None:
    if not re.search(r"\b[eEiI]\.[gGeE]\.", s["t"]):
        return None

    def say(match: re.Match[str]) -> str:
        said = LATIN[match.group(0).lower()]
        return said.capitalize() if match.group(0)[0].isupper() else said

    return re.sub(r"\b(?:[eE]\.g\.|[iI]\.e\.)", say, s["t"])


NAME = r"(?<![\w/.-])\w+(?:_\w+)+(?![\w/.-])"


def names(s: Record) -> str | None:
    if not re.search(NAME, s["t"]):
        return None

    def say(match: re.Match[str]) -> str:
        parts = match.group(0).split("_")
        return " ".join(p.lower() if p.isupper() else p for p in parts if p)

    return re.sub(NAME, say, s["t"])


def tilde(s: Record) -> str | None:
    if not re.search(r"~\s?\d", s["t"]):
        return None
    return re.sub(r"~\s?(?=\d)", "roughly ", s["t"])


def number_sign(s: Record) -> str | None:
    if not re.search(r"(?<!\w)#\d", s["t"]):
        return None
    return re.sub(r"(?<!\w)#(?=\d)", "number ", s["t"])


def unchanged(_: Record) -> str | None:
    return None


RULES = [
    Rule("footnotes", "Footnote markers", "Drops a footnote or citation marker the page marks as one (a superscript, or a link to a note).", None, footnotes),
    Rule("citations", "Citation brackets in the text", "Drops a bracketed citation the page doesn't mark: [12], [3–5], [citation needed], [a].", CITATION, citations),
    Rule("urls", "Web addresses", "Says a web address as its site's name: https://forge.ed3d.net/… becomes forge.ed3d.net.", URL, urls),
    Rule("joins", "Words run together where two boxes meet", "Puts a pause (a comma) where two boxes on the page meet with no space between them: 4European, 1 of 5 stars2 of 5 stars.", None, joins),
    Rule("table-heading", "Table cells after their column heading", "Reads a table cell after its column's heading: Component: CLAUDE_CONFIG_DIR.", None, table_heading),
    Rule("times", "Times of day", "Says 5:00 as five o'clock, 9:05 as nine oh five and 3:35 as three thirty-five.", TIME, times),
    Rule("multipliers", "Multipliers", "Says 1.12× and 12x as 1.12 times and 12 times.", MULTIPLIER, multipliers),
    Rule("ranges", "Number ranges", "Says 1-3 and 15–18 as 1 to 3 and 15 to 18.", RANGE, ranges),
    Rule("latin", "e.g. and i.e.", "Says e.g. as for example and i.e. as that is.", r"\b[eEiI]\.[gGeE]\.", latin),
    Rule("names", "Names joined with underscores", "Says CLAUDE_CONFIG_DIR as claude config dir, and pg_expert as pg expert.", NAME, names),
    Rule("tilde", "A tilde before a number", "Says ~25 as roughly 25 (Kokoro says nothing for ~25 now).", r"~\s?\d", tilde),
    Rule("number-sign", "# before a number", "Says #1 as number 1 (Kokoro says just one now).", r"(?<!\w)#\d", number_sign),
    Rule("acronyms", "Acronyms", "No fix yet: how Kokoro says the corpus's commonest acronyms.", r"\b[A-Z]{2,}s?\b", unchanged, listen_only=True),
    Rule("abbreviations", "Other abbreviations", "No fix yet: U.S., etc., et al., Dr., St., No.", r"\b(?:U\.S|U\.K|etc|al|Dr|St|No|vs|cf|Fig|Inc|Mr|Mrs|Ms|Jr|Prof)\.", unchanged, listen_only=True),
    Rule("numbers", "Numbers", "No fix yet: years, decades, decimals, thousands, percentages, money, ordinals, fractions.", r"\$\d|\d%|\b\d{1,3}(?:,\d{3})+\b|\b\d+\.\d+\b|\b(?:1[5-9]|20)\d\ds?\b|[’']\d\ds\b|\b\d+(?:st|nd|rd|th)\b|\b\d+/\d+\b", unchanged, listen_only=True),
    Rule("symbols", "Symbols", "No fix yet: &, ±, →, /, · and |.", r"[&±→·|]|\b\w+/\w+\b", unchanged, listen_only=True),
    Rule("domains", "Site names and emails", "No fix yet: a bare site name or email address (kottke.org, crates.io).", r"\b[\w.+-]+@[\w-]+\.\w+|\b[a-z0-9-]+\.(?:com|org|net|io|ai|dev|gov|edu)\b", unchanged, listen_only=True),
]
