"""What Lector's menu shows, as a pure function of the app's state, so AppKit only draws it.

Its first lines say what is being read and where the reading is, then the last message;
below them are the reading's controls, then Quit. A control that doesn't apply now is
disabled; nothing that isn't built yet is shown. The global shortcuts are shown beside the
items they choose.
"""

from dataclasses import dataclass
from typing import Literal

from lector.core.session import Reading

# What choosing a menu item asks the app to do.
type Choice = Literal["listen", "read", "pause", "stop", "next", "previous", "instead", "quit"]
# Whether Kokoro is still loading, loaded, or failed to load.
type Voice = Literal["loading", "ready", "failed"]
type Modifier = Literal["control", "option", "shift", "command"]

# Each modifier's symbol, in the order macOS shows them.
_SYMBOLS: dict[Modifier, str] = {"control": "⌃", "option": "⌥", "shift": "⇧", "command": "⌘"}

# The longest line the menu shows; a longer one is cut short with an ellipsis, so a long
# title or message doesn't stretch the menu across the screen.
LONGEST = 60


@dataclass(frozen=True, slots=True)
class State:
    voice: Voice
    # The title of the page being read, or waiting for the voice to load; None with neither.
    title: str | None = None
    # The reading, once it has started.
    reading: Reading | None = None
    # The last message, kept until the next reading starts.
    message: str | None = None


@dataclass(frozen=True, slots=True)
class Chord:
    """A key pressed with modifiers, such as ⌃⌥L."""

    # The key's character, in lower case.
    key: str
    modifiers: frozenset[Modifier]

    @property
    def label(self) -> str:
        symbols = (symbol for modifier, symbol in _SYMBOLS.items() if modifier in self.modifiers)
        return "".join(symbols) + self.key.upper()


# The global shortcuts, built in until they can be changed, and what each chooses.
SHORTCUTS: dict[Choice, Chord] = {
    "listen": Chord("l", frozenset({"control", "option"})),
    "instead": Chord("l", frozenset({"control", "option", "command"})),
}


@dataclass(frozen=True, slots=True)
class Line:
    """A line that only shows something."""

    text: str


@dataclass(frozen=True, slots=True)
class Item:
    """Something to choose."""

    title: str
    choice: Choice
    enabled: bool = True
    # The shortcut shown beside it, which makes the same choice from any app.
    chord: Chord | None = None


@dataclass(frozen=True, slots=True)
class Separator:
    pass


type Entry = Line | Item | Separator


def menu(state: State) -> tuple[Entry, ...]:
    reading = state.reading
    waiting = state.title is not None and reading is None
    lines = [Line(_short(_title(state.title)))]
    if reading is not None:
        lines.append(Line(_short(_capitalized(status_line(reading)))))
    elif state.voice == "loading":
        lines.append(Line("Loading the voice…"))
    if state.message is not None:
        lines.append(Line(_short(state.message)))
    can_start = state.voice != "failed"
    chord = SHORTCUTS["listen"]
    if reading is None:
        listen = Item("Listen to front Safari tab", "listen", can_start and not waiting, chord)
    elif reading.status == "paused":
        listen = Item("Resume", "listen", chord=chord)
    else:
        listen = Item("Pause", "listen", chord=chord)
    return (
        *lines,
        Separator(),
        listen,
        Item("Stop reading", "stop", state.title is not None),
        Item("Next sentence", "next", reading is not None),
        Item("Previous sentence", "previous", reading is not None),
        Item("Read front tab instead", "instead", can_start, SHORTCUTS["instead"]),
        Separator(),
        Item("Quit Lector", "quit"),
    )


def status_line(reading: Reading) -> str:
    """For example `sentence 12 of 307 · 1.10× → 1.15× · af_heart · paused`, where the
    arrow marks a speed that waits for the next sentence. The menu shows it, and so does
    `lector read`'s status line in the terminal."""
    settings, loaded = reading.settings, reading.loaded
    speed = f"{settings.speed:.2f}×"
    voice = settings.voice
    if loaded is not None and loaded.speed != settings.speed:
        speed = f"{loaded.speed:.2f}× → {speed}"
    if loaded is not None and loaded.voice != settings.voice:
        voice = f"{loaded.voice} → {voice}"
    parts = [f"sentence {reading.current + 1} of {len(reading.sentences)}", speed, voice]
    if reading.status == "paused":
        parts.append("paused")
    return " · ".join(parts)


def _title(title: str | None) -> str:
    if title is None:
        return "Not reading"
    return title or "Untitled page"


def _capitalized(text: str) -> str:
    return text[:1].upper() + text[1:]


def _short(text: str) -> str:
    return text if len(text) <= LONGEST else text[: LONGEST - 1].rstrip() + "…"
