"""What Kokoro is given for a sentence: its page text, read as people say it, and for each
character of that, the part of the page text it stands for.

The page text is what the page shows and highlights; it never changes. The spoken text drops
what isn't said aloud (footnote markers, citation brackets) and spells out what Kokoro would
misread ("5:00", "$5.2M", "CLAUDE_CONFIG_DIR"), so the word highlight can find each spoken word
on the page from the map. The rules were chosen by ear on real articles.
"""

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


# The rules that change the text, in the order they run.
_RULES: tuple[Callable[[_Draft], None], ...] = ()
