"""The messages Lector's app and its page script exchange, as JSON text.

Each type here has a twin in the page script's `page/contract.d.ts`, and the example
messages in `tests/contract/` are checked against both sides. A message from the page is
checked before it becomes a session value, so a malformed one raises `ContractError`
instead of reaching the session.
"""

import json
import math
from dataclasses import dataclass
from itertools import pairwise

from lector.core.session import (
    MAX_SPEED,
    MIN_SPEED,
    ChangeSpeed,
    Command,
    Jump,
    NextParagraph,
    NextSentence,
    PreviousParagraph,
    PreviousSentence,
    Sentence,
    SetSpeed,
    SetVoice,
    Toggle,
)

# The furthest one speed change can move: from one end of the range to the other.
MAX_SPEED_CHANGE = MAX_SPEED - MIN_SPEED
# The bridge's answer in place of the page's once the page has gone: reloaded, navigated
# away from, or closed.
GONE = "gone"


class ContractError(ValueError):
    """A message from the page that doesn't match the contract."""


@dataclass(frozen=True, slots=True)
class InitRequest:
    """What the page's `init` is given: a token unique to this reading."""

    token: str

    def to_json(self) -> str:
        return json.dumps({"token": self.token})


@dataclass(frozen=True, slots=True)
class InitAnswer:
    """What the page's `init` answers: the page's title, with whitespace collapsed (possibly
    empty), and the article's sentences in reading order."""

    title: str
    sentences: tuple[Sentence, ...]


@dataclass(frozen=True, slots=True)
class TickState:
    """What the page's `tick` is given: the sentence to highlight."""

    current: int

    def to_json(self) -> str:
        return json.dumps({"cur": self.current})


def parse_init(text: str) -> InitAnswer:
    """`init`'s answer: the page's title and its sentences."""
    fields = _fields(_load(text), "title", "sentences")
    title, items = fields["title"], fields["sentences"]
    if not isinstance(title, str):
        raise ContractError(f"title isn't text: {title!r}")
    if not isinstance(items, list):
        raise ContractError(f"sentences isn't a list: {items!r}")
    sentences = tuple(_sentence(item) for item in items)
    for before, after in pairwise(sentences):
        if after.paragraph < before.paragraph:
            raise ContractError(f"paragraph {after.paragraph} follows paragraph {before.paragraph}")
    return InitAnswer(title, sentences)


def parse_commands(text: str) -> tuple[Command, ...]:
    """The commands in `tick`'s answer, in the order they were given."""
    items = _load(text)
    if not isinstance(items, list):
        raise ContractError(f"commands aren't a list: {items!r}")
    return tuple(_command(item) for item in items)


def _sentence(item: object) -> Sentence:
    fields = _fields(item, "t", "p", optional=("unplaced", "marks", "breaks"))
    # An unplaced sentence isn't on the page, so the page highlights nothing while it is read.
    # Only the page acts on that, so the session isn't told.
    if "unplaced" in fields and fields["unplaced"] is not True:
        raise ContractError(f"unplaced isn't true: {fields['unplaced']!r}")
    text = _text(fields["t"])
    # The page counts in UTF-16 units, as JavaScript strings do; Python counts characters.
    at = _characters(text)
    marks = _marks(fields.get("marks", []), at)
    breaks = _breaks(fields.get("breaks", []), at, len(text))
    return Sentence(text, _index(fields["p"]), marks, breaks)


def _characters(text: str) -> dict[int, int]:
    """For each UTF-16 offset in the text that falls between two characters, the character
    offset there. An offset inside a character that takes two units, such as an emoji, isn't one."""
    at: dict[int, int] = {}
    units = 0
    for index, character in enumerate(text):
        at[units] = index
        units += 2 if ord(character) > 0xFFFF else 1
    at[units] = len(text)
    return at


def _offset(value: object, at: dict[int, int]) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value not in at:
        raise ContractError(f"not an offset in the sentence: {value!r}")
    return at[value]


def _marks(value: object, at: dict[int, int]) -> tuple[tuple[int, int], ...]:
    if not isinstance(value, list):
        raise ContractError(f"marks isn't a list: {value!r}")
    marks: list[tuple[int, int]] = []
    for mark in value:
        if not isinstance(mark, list) or len(mark) != 2:
            raise ContractError(f"a mark isn't a start and an end: {mark!r}")
        start, end = _offset(mark[0], at), _offset(mark[1], at)
        if start >= end or (marks and start < marks[-1][1]):
            raise ContractError(f"marks overlap or are out of order: {value!r}")
        marks.append((start, end))
    return tuple(marks)


def _breaks(value: object, at: dict[int, int], length: int) -> tuple[int, ...]:
    if not isinstance(value, list):
        raise ContractError(f"breaks isn't a list: {value!r}")
    breaks = tuple(_offset(point, at) for point in value)
    if any(not 0 < point < length for point in breaks) or list(breaks) != sorted(set(breaks)):
        raise ContractError(f"breaks aren't inside the sentence, in order: {value!r}")
    return breaks


def _command(item: object) -> Command:
    name = item.get("cmd") if isinstance(item, dict) else None
    match name:
        case "toggle":
            _fields(item, "cmd")
            return Toggle()
        case "next":
            _fields(item, "cmd")
            return NextSentence()
        case "prev":
            _fields(item, "cmd")
            return PreviousSentence()
        case "nextPara":
            _fields(item, "cmd")
            return NextParagraph()
        case "prevPara":
            _fields(item, "cmd")
            return PreviousParagraph()
        case "speed":
            delta = _fields(item, "cmd", "delta")["delta"]
            return ChangeSpeed(_number(delta, -MAX_SPEED_CHANGE, MAX_SPEED_CHANGE))
        case "setSpeed":
            value = _fields(item, "cmd", "value")["value"]
            return SetSpeed(_number(value, MIN_SPEED, MAX_SPEED))
        case "jump":
            return Jump(_index(_fields(item, "cmd", "i")["i"]))
        case "voice":
            return SetVoice(_text(_fields(item, "cmd", "voice")["voice"]))
        case _:
            raise ContractError(f"not a command: {item!r}")


def _load(text: str) -> object:
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise ContractError(f"not JSON: {error}") from error


def _fields(value: object, *names: str, optional: tuple[str, ...] = ()) -> dict[str, object]:
    """The object's fields, which must be exactly these, and any of the optional ones."""
    if not isinstance(value, dict) or not set(names) <= set(value) <= {*names, *optional}:
        raise ContractError(f"expected an object with {', '.join(names)}: {value!r}")
    return value


def _number(value: object, low: float, high: float) -> float:
    # bool is an int in Python, but true is not a number in JSON.
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ContractError(f"not a number: {value!r}")
    if not math.isfinite(value) or not low <= value <= high:
        raise ContractError(f"{value!r} is outside {low} to {high}")
    return float(value)


def _index(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ContractError(f"not an index: {value!r}")
    return value


def _text(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ContractError(f"not text: {value!r}")
    return value
