"""What Kokoro is given for a sentence: its page text, read as people say it, and for each
character of that, the part of the page text it stands for.

The page text is what the page shows and highlights; it never changes. The spoken text drops
what isn't said aloud (footnote markers, citation brackets) and spells out what Kokoro would
misread ("5:00", "$5.2M", "CLAUDE_CONFIG_DIR"), so the word highlight can find each spoken word
on the page from the map. The rules were chosen by ear on real articles.
"""

import functools
import importlib.resources
import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from lector.core.session import Sentence


@dataclass(frozen=True, slots=True)
class Spoken:
    """A sentence as spoken. Each character of `text` has a span [start, end) of the page text
    it stands for: its own character when it is the page's, the whole of what it replaced
    otherwise, and an empty span where it was put in, such as a pause."""

    text: str
    source: tuple[tuple[int, int], ...]


def spoken(sentence: Sentence) -> Spoken:
    draft = _Draft(sentence.text)
    _page_marks(draft, sentence)
    for rule in _RULES:
        rule(draft)
    draft.sub(r"\s+", " ")
    draft.sub(r"^ | $", "")
    return Spoken(draft.text, tuple(draft.source))


# Punctuation Kokoro already pauses at.
PAUSES = ",;:.!?"
# What may follow a dropped piece of text for the space before it to go too.
DROPS_SPACE = " .,;:!?)]”’"


class _Draft:
    """The spoken text as the rules make it, with the page span behind each character."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.source = [(i, i + 1) for i in range(len(text))]

    def replace(self, start: int, end: int, new: str) -> None:
        """Replace text[start:end] with new. The characters both share at either end keep
        their own spans; the rest stand for the whole of what they replace."""
        old = self.text[start:end]
        while old and new and old[0] == new[0]:
            old, new, start = old[1:], new[1:], start + 1
        while old and new and old[-1] == new[-1]:
            old, new, end = old[:-1], new[:-1], end - 1
        if start < end:
            span = (self.source[start][0], self.source[end - 1][1])
        else:
            at = self.source[start - 1][1] if start > 0 else 0
            span = (at, at)
        self.text = self.text[:start] + new + self.text[end:]
        self.source[start:end] = [span] * len(new)

    def drop(self, start: int, end: int) -> None:
        """Leave out text[start:end], and the space before it when a space or punctuation
        follows ("a word [12] then", "a crate.1 The"), and the brackets left empty around it."""
        text = self.text
        followed = end == len(text) or text[end] in DROPS_SPACE
        while start > 0 and text[start - 1] == " " and followed:
            start -= 1
        if start > 0 and end < len(text) and text[start - 1] == "(" and text[end] == ")":
            start, end = start - 1, end + 1
            while start > 0 and text[start - 1] == " ":
                start -= 1
        self.replace(start, end, "")

    def sub(self, pattern: str, replacement: str | Callable[[re.Match[str]], str]) -> None:
        """Replace every match, as `re.sub` would, keeping each character's span."""
        for match in reversed(list(re.finditer(pattern, self.text))):
            new = replacement(match) if callable(replacement) else match.expand(replacement)
            if new != match.group(0):
                self.replace(match.start(), match.end(), new)


# --- What only the page can tell ---------------------------------------------------------------


def _page_marks(draft: _Draft, sentence: Sentence) -> None:
    """Drop the footnote markers and pause where two boxes meet, while the draft is still the
    page text the offsets count in. A pause isn't put beside punctuation, which is one, or
    after a drop cap: a letter in a box of its own at the start of a word ("S" and "everal")."""
    text = sentence.text
    edits: list[tuple[int, int, str | None]] = [(start, end, None) for start, end in sentence.marks]
    for at in sentence.breaks:
        drop_cap = text[at - 1].isalpha() and (at == 1 or text[at - 2] == " ")
        marked = any(start <= at <= end for start, end in sentence.marks)
        beside_punctuation = text[at - 1] in PAUSES or text[at] in PAUSES
        if not drop_cap and not marked and not beside_punctuation:
            edits.append((at, at, ", "))
    for start, end, new in sorted(edits, key=lambda edit: edit[0], reverse=True):
        if new is None:
            draft.drop(start, end)
        else:
            draft.replace(start, end, new)


# --- Dropped ------------------------------------------------------------------------------------

CITATION = r"\[(?:\d{1,3}[a-z]?(?:\s*[,–-]\s*\d{1,3}[a-z]?)*|citation needed|note \d+|[a-z])\]"


def _citations(draft: _Draft) -> None:
    """A bracketed citation the page doesn't mark: "[12]", "[3–5]", "[citation needed]",
    "[a]". A bracketed year ("[2023]") isn't one."""
    for match in reversed(list(re.finditer(CITATION, draft.text))):
        draft.drop(match.start(), match.end())


# A link's note for screen readers: pages hold it in text nobody sees, so it isn't spoken.
NEW_TAB = r"(?i:\(opens (?:in )?(?:a )?new (?:tab|window)\))"


def _new_tab_notes(draft: _Draft) -> None:
    """A link's "(opens a new tab)" note, which a page keeps for screen readers and nobody
    sees, left out."""
    for match in reversed(list(re.finditer(NEW_TAB, draft.text))):
        draft.drop(match.start(), match.end())


def _tilde(draft: _Draft) -> None:
    """ "~25" is said as "25": "roughly" is a word the author didn't write. Between a word and a
    number ("Cargo~3 min") it becomes a space."""
    draft.sub(r"(?<!\w)~\s?(?=\d)", "")
    draft.sub(r"(?<=\w)~(?=\d)", " ")


# --- Addresses and names --------------------------------------------------------------------------

URL = r"\b(?:https?://|www\.)[^\s<>()\"“”]+"
TLD = r"(?:com|org|net|edu|gov|io|ai|dev|app|co|uk|us|ca|au|de|fr|me|rs|tv|fm|info|xyz)"
DOMAIN = rf"(?<![@/\w.-])(?:[a-z0-9-]+\.)+{TLD}\b(?![\w/@-])"
EMAIL = r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"
# Punctuation that ends a sentence or a clause after an address, not part of it.
TRAILING = ".,;:!?)’”"


def _web_addresses(draft: _Draft) -> None:
    """A web address in full as people say one: without "https" or "www", with "dot" and
    "slash" ("forge dot ed3d dot net slash snippets")."""

    def say(match: re.Match[str]) -> str:
        whole = match.group(0)
        url = whole.rstrip(TRAILING)
        bare = re.sub(r"^(?:https?://)?(?:www\.)?", "", url)
        host, _, path = bare.partition("/")
        parts = [_host(host)] + [part.replace(".", " dot ") for part in path.split("/") if part]
        return " slash ".join(parts) + whole[len(url) :]

    draft.sub(URL, say)


def _sites_and_emails(draft: _Draft) -> None:
    """A site's name or an email address with "dot" and "at", the run-together words of each
    part split where the dictionary finds them ("skills you need dot com")."""

    def email(match: re.Match[str]) -> str:
        local, domain = match.group(0).split("@", 1)
        return " dot ".join(local.split(".")) + " at " + _host(domain)

    draft.sub(EMAIL, email)
    draft.sub(DOMAIN, lambda match: _host(match.group(0)))


def _host(host: str) -> str:
    labels = host.lower().removeprefix("www.").split(".")
    return " dot ".join(" ".join(_words(label)) for label in labels)


# Not inside a path or a file name ("main/2026_notes", "parse_all.rs"), but before a full stop.
NAME = r"(?<![\w/.-])\w+(?:_\w+)+(?![\w/-]|\.\w)"


def _underscored_names(draft: _Draft) -> None:
    """A name joined with underscores as words, an all-capitals part in lower case:
    "CLAUDE_CONFIG_DIR" as "claude config dir"."""

    def say(match: re.Match[str]) -> str:
        parts = [part for part in match.group(0).split("_") if part]
        if not parts:  # a blank to fill in ("I said ___.")
            return match.group(0)
        return " ".join(part.lower() if part.isupper() else part for part in parts)

    draft.sub(NAME, say)


# --- Splitting run-together words -----------------------------------------------------------------

# Short words a split may use however short; other pieces of two letters or fewer aren't words.
COMMON_SHORT = frozenset(
    {
        "a",
        "i",
        "an",
        "as",
        "at",
        "be",
        "by",
        "do",
        "go",
        "he",
        "if",
        "in",
        "is",
        "it",
        "me",
        "my",
        "no",
        "of",
        "on",
        "or",
        "so",
        "to",
        "up",
        "us",
        "we",
        "you",
        "the",
        "and",
        "for",
        "not",
        "are",
        "was",
        "can",
        "but",
        "our",
        "new",
        "all",
        "one",
        "two",
        "ten",
        "get",
        "how",
        "why",
        "who",
        "out",
        "off",
        "now",
        "day",
        "way",
        "big",
        "top",
        "art",
        "law",
        "web",
        "dev",
        "pro",
        "hub",
        "ink",
        "age",
        "air",
        "sun",
        "sea",
        "man",
        "men",
        "war",
        "end",
    }
)
# A run shorter than this is left whole: short names ("reddit", "github") are more often a name
# than words run together.
SPLIT_LENGTH = 8


@functools.cache
def _lexicon() -> tuple[frozenset[str], frozenset[str]]:
    """Kokoro's own pronunciation dictionaries (misaki's): the words it is surest of, and the
    rest."""
    data = importlib.resources.files("misaki").joinpath("data")

    def words(name: str) -> frozenset[str]:
        entries = json.loads(data.joinpath(name).read_text(encoding="utf-8"))
        return frozenset(word.lower() for word in entries if word.isalpha())

    gold = words("us_gold.json")
    return gold, words("us_silver.json") - gold


def _words(run: str) -> list[str]:
    """The words a run of letters is made of ("skillsyouneed" as "skills you need"), or the run
    whole when it is short, is a word itself, or doesn't split into words cheaply."""
    text = run.lower()
    gold, silver = _lexicon()
    if len(text) < SPLIT_LENGTH or not text.isalpha() or text in gold:
        return [run]

    def cost(piece: str) -> float | None:
        if piece not in gold and piece not in silver:
            return None
        if len(piece) <= 2 and piece not in COMMON_SHORT:
            return None
        extra = 2 if len(piece) == 3 and piece not in COMMON_SHORT else 0
        return (1.0 if piece in gold else 2.5) + extra

    @functools.cache
    def best(i: int) -> tuple[float, tuple[str, ...]] | None:
        if i == len(text):
            return 0.0, ()
        found: tuple[float, tuple[str, ...]] | None = None
        for j in range(i + 1, len(text) + 1):
            piece_cost = cost(text[i:j])
            rest = best(j) if piece_cost is not None else None
            if piece_cost is not None and rest is not None:
                total = piece_cost + rest[0]
                if found is None or total < found[0]:
                    found = (total, (text[i:j], *rest[1]))
        return found

    found = best(0)
    # A split whose pieces cost much more than a common word each was guessed, not found.
    if found is None or len(found[1]) < 2 or found[0] > 1.6 * len(found[1]):
        return [run]
    return list(found[1])


# --- Numbers ----------------------------------------------------------------------------------

TIME = r"(?<!:)\b(\d{1,2}):(\d\d)\b(?!:)(\s?[AaPp]\.?[Mm]\b\.?)?"


def _times(draft: _Draft) -> None:
    """ "5:00" as "5 o'clock", "9:05" as "9 oh 5", "3:35" as "3 35", "9:00 AM" as "9 AM"."""

    def say(match: re.Match[str]) -> str:
        hour = match.group(1).lstrip("0") or "12"
        minute, meridiem = match.group(2), match.group(3) or ""
        if minute == "00":
            return f"{hour}{meridiem}" if meridiem else f"{hour} o'clock"
        if minute.startswith("0"):
            return f"{hour} oh {minute[1]}{meridiem}"
        return f"{hour} {minute}{meridiem}"

    draft.sub(TIME, say)


SCALE = {"k": "thousand", "m": "million", "b": "billion", "bn": "billion", "tn": "trillion"}
SCALED = r"(?<![\w.-])([$£€]?)(\d[\d.,]*)(?:\s?[–-]\s?(\d[\d.,]*))?\s?(bn|tn|[kKmMbB])\b(?!-)"


def _scales(draft: _Draft) -> None:
    """K, M, B and tn after a number as thousand, million, billion and trillion ("$5.2M",
    "870m shares", "$16-40M", "$4tn"), and "/yr" as "a year". A screen resolution keeps its
    letter ("4K")."""

    def say(match: re.Match[str]) -> str:
        sign, number, upper, letter = match.groups()
        if not sign and not upper and letter == "K" and re.fullmatch(r"\d", number):
            return match.group(0)
        span = f"{number} to {upper}" if upper else number
        return f"{sign}{span} {SCALE[letter.lower()]}"

    draft.sub(SCALED, say)
    draft.sub(r"/yr\b", " a year")


RANGE = r"(?<![\w.-])(\d+)\s?[–-]\s?(\d+)(?![\w-])"


def _ranges(draft: _Draft) -> None:
    """ "1-3" and "15–18" as "1 to 3" and "15 to 18". A date ("2026-11-12") isn't a range."""
    draft.sub(RANGE, r"\1 to \2")


SIGNS = {
    ">=": "greater than or equal to",
    "<=": "less than or equal to",
    "≥": "greater than or equal to",
    "≤": "less than or equal to",
    ">": "greater than",
    "<": "less than",
}
SIGN = r"(?<![\w<>=-])(>=|<=|≥|≤|>|<)\s?(?=[$£€]?\d)"
# Words just before a sign that already say it ("more than >5 minutes").
ALREADY_SAID = r"(?:(?:more|greater|fewer|less) than|at (?:least|most)|over|under|above|below)\s*$"


def _comparisons(draft: _Draft) -> None:
    """A comparison sign before a number in words, or dropped where the words before it
    already say it. Kokoro says nothing for > and <."""

    def say(match: re.Match[str]) -> str:
        if re.search(ALREADY_SAID, draft.text[: match.start()]):
            return ""
        return SIGNS[match.group(1)] + " "

    draft.sub(SIGN, say)


MULTIPLIER = r"\b(\d+(?:\.\d+)?)\s?[×x](?=\W|$)"


def _multipliers(draft: _Draft) -> None:
    """An x or × after a number as "times" ("12x faster", "5826298 x 5826899"), "time" after 1."""
    draft.sub(MULTIPLIER, lambda m: f"{m.group(1)} {'time' if m.group(1) == '1' else 'times'}")


def _number_signs(draft: _Draft) -> None:
    """ "#1" as "number 1"."""
    draft.sub(r"(?<!\w)#(?=\d)", "number ")


# --- Words ------------------------------------------------------------------------------------

LATIN = {"e.g.": "for example", "i.e.": "that is"}


def _latin(draft: _Draft) -> None:
    """ "e.g." and "i.e." as "for example" and "that is"."""

    def say(match: re.Match[str]) -> str:
        said = LATIN[match.group(0).lower()]
        return said.capitalize() if match.group(0)[0].isupper() else said

    draft.sub(r"\b(?:[eE]\.g\.|[iI]\.e\.)", say)


ROMAN = r"(\b[A-Za-z][\w”“’]*)? ?\b((?=[IVX]{2,}\b)X{0,3}(?:IX|IV|V?I{0,3}))\b"
NUMERALS = {"I": 1, "V": 5, "X": 10}
ORDINALS = (
    "",
    "First",
    "Second",
    "Third",
    "Fourth",
    "Fifth",
    "Sixth",
    "Seventh",
    "Eighth",
    "Ninth",
    "Tenth",
    "Eleventh",
    "Twelfth",
    "Thirteenth",
    "Fourteenth",
    "Fifteenth",
)
# Names whose numeral is an ordinal: "Richard III" is "Richard the Third". After any other word
# the numeral is a plain number: "World War II", "Part II", "Final Fantasy XIV".
REGNAL = frozenset(
    {
        "Richard",
        "Henry",
        "Elizabeth",
        "George",
        "Edward",
        "Charles",
        "James",
        "William",
        "Mary",
        "Louis",
        "Philip",
        "Leo",
        "Pius",
        "John",
        "Paul",
        "Benedict",
        "Gregory",
        "Innocent",
        "Clement",
        "Federico",
        "Carter",
        "Frederick",
        "Peter",
        "Ivan",
    }
)


def _roman_numerals(draft: _Draft) -> None:
    """II and III anywhere, and IV to XXXIX after a capitalised word, as numbers; after a name,
    as an ordinal."""

    def say(match: re.Match[str]) -> str:
        before, numeral = match.group(1), match.group(2)
        if numeral not in ("II", "III") and (before is None or not before[0].isupper()):
            return match.group(0)
        value = _roman_value(numeral)
        prefix = f"{before} " if before else ""
        if before in REGNAL and value < len(ORDINALS):
            return f"{prefix}the {ORDINALS[value]}"
        return f"{prefix}{value}"

    draft.sub(ROMAN, say)


def _roman_value(numeral: str) -> int:
    total = 0
    for i, letter in enumerate(numeral):
        value = NUMERALS[letter]
        following = NUMERALS[numeral[i + 1]] if i + 1 < len(numeral) else 0
        total += -value if following > value else value
    return total


# The rules that change the text, in the order they run: a web address before the names inside
# it, a scale before a range ("$16-40M"), and a range before a comparison or a multiplier reads
# its numbers.
_RULES: tuple[Callable[[_Draft], None], ...] = (
    _citations,
    _new_tab_notes,
    _tilde,
    _web_addresses,
    _sites_and_emails,
    _underscored_names,
    _times,
    _scales,
    _ranges,
    _comparisons,
    _multipliers,
    _number_signs,
    _latin,
    _roman_numerals,
)
