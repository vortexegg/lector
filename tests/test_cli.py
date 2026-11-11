import io
from dataclasses import replace

import pytest

from lector.cli import StatusLine, parse_args, status_line
from lector.core.session import Reading, ReadingSettings, Rendition, Sentence

SENTENCES = tuple(Sentence(f"Sentence {i}.", i) for i in range(307))
SETTINGS = ReadingSettings("af_heart", 1.1)


def playing(current: int = 11, settings: ReadingSettings = SETTINGS) -> Reading:
    loaded = Rendition(current, SETTINGS.voice, SETTINGS.speed)
    return Reading(SENTENCES, settings, current, "playing", loaded)


class Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_the_status_line_counts_sentences_from_one() -> None:
    assert status_line(playing()) == "sentence 12 of 307 · 1.10× · af_heart"


def test_the_status_line_says_when_the_reading_is_paused() -> None:
    reading = replace(playing(), status="paused")
    assert status_line(reading) == "sentence 12 of 307 · 1.10× · af_heart · paused"


def test_the_status_line_marks_a_speed_waiting_for_the_next_sentence() -> None:
    reading = playing(settings=replace(SETTINGS, speed=1.15))
    assert status_line(reading) == "sentence 12 of 307 · 1.10× → 1.15× · af_heart"


def test_the_status_line_marks_a_voice_waiting_for_the_next_sentence() -> None:
    reading = playing(settings=replace(SETTINGS, voice="bf_emma"))
    assert status_line(reading) == "sentence 12 of 307 · 1.10× · af_heart → bf_emma"


def test_nothing_is_pending_while_the_sentence_is_being_made() -> None:
    reading = replace(playing(settings=replace(SETTINGS, speed=1.15)), loaded=None)
    assert status_line(reading) == "sentence 12 of 307 · 1.15× · af_heart"


def test_the_status_line_is_redrawn_in_place_only_when_it_changes() -> None:
    out = Terminal()
    status = StatusLine(out)
    status.draw(playing(11))
    status.draw(playing(11))
    status.draw(playing(12))
    status.end()
    assert out.getvalue() == (
        "\r\x1b[Ksentence 12 of 307 · 1.10× · af_heart"
        "\r\x1b[Ksentence 13 of 307 · 1.10× · af_heart\n"
    )


def test_no_status_line_is_drawn_when_the_output_is_not_a_terminal() -> None:
    out = io.StringIO()
    status = StatusLine(out)
    status.draw(playing())
    status.end()
    assert out.getvalue() == ""


def test_read_takes_the_voice_the_speed_and_when_changes_apply() -> None:
    settings = parse_args(["read", "--voice", "bf_emma", "--speed", "1.25", "--changes", "now"])
    assert settings == ReadingSettings("bf_emma", 1.25, "now")


def test_read_has_defaults() -> None:
    assert parse_args(["read"]) == ReadingSettings("af_heart", 1.0, "next")


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["--voice", "jf_alpha"], "'jf_alpha' isn't an American (a…) or British (b…) English"),
        (["--speed", "2.5"], "2.5 is outside 0.5 to 2.0"),
        (["--speed", "nan"], "nan is outside 0.5 to 2.0"),
        (["--speed", "fast"], "'fast' isn't a number"),
        (["--changes", "later"], "invalid choice: 'later'"),
    ],
)
def test_read_refuses_what_it_cannot_use(
    arguments: list[str], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exited:
        parse_args(["read", *arguments])
    assert exited.value.code == 2
    assert message in capsys.readouterr().err
