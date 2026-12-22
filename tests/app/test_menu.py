"""The menu's model: what it shows for each state of the app."""

from dataclasses import replace

from lector.app.menu import (
    LONGEST,
    SHORTCUTS,
    Choice,
    Chord,
    Entry,
    Item,
    Line,
    Separator,
    State,
    menu,
)
from lector.core.session import Reading, ReadingSettings, Rendition, Sentence

SENTENCES = tuple(Sentence(f"Sentence {i}.", i) for i in range(307))
SETTINGS = ReadingSettings("af_heart", 1.1)
TITLE = "The Quiet Orchard"


def playing(settings: ReadingSettings = SETTINGS) -> Reading:
    loaded = Rendition(11, SETTINGS.voice, SETTINGS.speed)
    return Reading(SENTENCES, settings, 11, "playing", loaded)


def lines(entries: tuple[Entry, ...]) -> list[str]:
    return [entry.text for entry in entries if isinstance(entry, Line)]


def item(entries: tuple[Entry, ...], choice: Choice) -> Item:
    (found,) = [entry for entry in entries if isinstance(entry, Item) and entry.choice == choice]
    return found


def enabled(entries: tuple[Entry, ...]) -> set[Choice]:
    return {entry.choice for entry in entries if isinstance(entry, Item) and entry.enabled}


def test_with_nothing_reading_the_menu_offers_to_read_the_page_and_quit() -> None:
    assert menu(State("ready")) == (
        Line("Not reading"),
        Separator(),
        Item("Read page", "read", chord=SHORTCUTS["read"]),
        Item("Pause", "pause", enabled=False, chord=SHORTCUTS["pause"]),
        Item("Stop reading", "stop", enabled=False, chord=SHORTCUTS["stop"]),
        Item("Next sentence", "next", enabled=False, chord=SHORTCUTS["next"]),
        Item("Previous sentence", "previous", enabled=False, chord=SHORTCUTS["previous"]),
        Separator(),
        Item("Quit Lector", "quit"),
    )


def test_while_the_voice_loads_the_menu_says_so_and_a_reading_can_still_be_asked_for() -> None:
    entries = menu(State("loading"))
    assert lines(entries) == ["Not reading", "Loading the voice…"]
    assert enabled(entries) == {"read", "quit"}


def test_a_reading_waiting_for_the_voice_can_be_stopped_or_replaced() -> None:
    entries = menu(State("loading", title=TITLE))
    assert lines(entries) == [TITLE, "Loading the voice…"]
    assert enabled(entries) == {"read", "stop", "quit"}


def test_a_reading_shows_its_title_and_where_it_is() -> None:
    entries = menu(State("ready", title=TITLE, reading=playing()))
    assert lines(entries) == [TITLE, "Sentence 12 of 307 · 1.10× · af_heart"]
    assert item(entries, "pause") == Item("Pause", "pause", chord=SHORTCUTS["pause"])
    assert enabled(entries) == {"read", "pause", "stop", "next", "previous", "quit"}


def test_a_paused_reading_says_so_and_offers_to_resume() -> None:
    entries = menu(State("ready", title=TITLE, reading=replace(playing(), status="paused")))
    assert lines(entries)[1] == "Sentence 12 of 307 · 1.10× · af_heart · paused"
    assert item(entries, "pause") == Item("Resume", "pause", chord=SHORTCUTS["pause"])


def test_the_shortcuts_are_shown_beside_the_items_they_choose_whatever_their_titles() -> None:
    for state in (
        State("ready"),
        State("ready", title=TITLE, reading=playing()),
        State("ready", title=TITLE, reading=replace(playing(), status="paused")),
    ):
        entries = menu(state)
        chords = {entry.choice: entry.chord for entry in entries if isinstance(entry, Item)}
        assert {choice: chord.label for choice, chord in chords.items() if chord} == {
            "read": "⌃⌥L",
            "pause": "⌃⌥R",
            "stop": "⌃⌥S",
            "next": "⌃⌥]",
            "previous": "⌃⌥[",
        }


def test_no_two_shortcuts_are_alike() -> None:
    assert len(set(SHORTCUTS.values())) == len(SHORTCUTS)


def test_no_shortcut_is_a_key_an_open_menu_takes_as_navigation() -> None:
    # Control-P and Control-N move an open menu's highlight, the Emacs-style previous and
    # next line, before the menu tries a key equivalent (the owner's walk, 2026-12-21).
    assert {chord.key for chord in SHORTCUTS.values()}.isdisjoint({"p", "n"})


def test_a_chord_is_labelled_with_its_modifiers_in_apple_s_order() -> None:
    chord = Chord("l", frozenset({"command", "shift", "option", "control"}))
    assert chord.label == "⌃⌥⇧⌘L"


def test_a_speed_waiting_for_the_next_sentence_is_marked() -> None:
    reading = playing(replace(SETTINGS, speed=1.15))
    entries = menu(State("ready", title=TITLE, reading=reading))
    assert lines(entries)[1] == "Sentence 12 of 307 · 1.10× → 1.15× · af_heart"


def test_the_last_message_is_a_line_below_the_reading() -> None:
    entries = menu(State("ready", message="Nothing to read on this page."))
    assert lines(entries) == ["Not reading", "Nothing to read on this page."]


def test_a_voice_that_failed_to_load_leaves_nothing_to_start() -> None:
    message = "Kokoro isn't fully downloaded."
    entries = menu(State("failed", message=message))
    assert lines(entries) == ["Not reading", message]
    assert enabled(entries) == {"quit"}


def test_a_long_title_is_cut_short() -> None:
    title = "When a Walmart closes, what happens to the town it leaves behind? " * 2
    (line, *_) = lines(menu(State("ready", title=title)))
    assert len(line) == LONGEST
    assert line == title[: LONGEST - 1].rstrip() + "…"


def test_a_page_with_no_title_is_named_as_such() -> None:
    assert lines(menu(State("loading", title="")))[0] == "Untitled page"
