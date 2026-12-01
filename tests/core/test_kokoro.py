"""Real Kokoro, loaded from the local cache with every network connection blocked.

Skipped when the weights haven't been downloaded.
"""

import socket
from collections.abc import Iterator

import numpy as np
import pytest

from lector.core.engine import KokoroNotDownloaded, KokoroSynth, Speech
from lector.core.session import Sentence
from lector.core.spoken import spoken

# Over Kokoro's 510-phoneme limit, so it arrives in two chunks.
LONG = (
    "When the committee finally gathered in the long hall after a winter of postponed meetings,"
    " unanswered letters and quietly abandoned proposals, its members found that the questions"
    " they had come to settle, about the budget, the library, the bridge over the river and the"
    " future of the old school on the hill, had grown into a tangle so dense that no single"
    " evening, however patient the chair and however generous the coffee, could hope to unpick"
    " more than a few of its knots before the lamps were turned down and everyone walked home"
    " through the snow, still arguing."
)


@pytest.fixture(scope="module")
def connections() -> Iterator[list[object]]:
    """Every network connection or name lookup attempted while the module's tests run."""
    attempts: list[object] = []

    def refuse_connection(_: socket.socket, address: object) -> None:
        attempts.append(address)
        raise OSError("network access is blocked in this test")

    def refuse_lookup(host: object, *_: object, **__: object) -> None:
        attempts.append(host)
        raise OSError("network access is blocked in this test")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket.socket, "connect", refuse_connection)
        patch.setattr(socket.socket, "connect_ex", refuse_connection)
        patch.setattr(socket, "getaddrinfo", refuse_lookup)
        yield attempts


@pytest.fixture(scope="module")
def kokoro(connections: list[object]) -> KokoroSynth:
    try:
        return KokoroSynth("af_heart")
    except KokoroNotDownloaded as missing:
        pytest.skip(str(missing))


def speak(kokoro: KokoroSynth, text: str, speed: float = 1.0) -> Speech:
    return kokoro.synthesize(text, "af_heart", speed)


def test_kokoro_loads_and_speaks_without_the_network(
    kokoro: KokoroSynth, connections: list[object]
) -> None:
    import huggingface_hub.constants

    speech = speak(kokoro, "The quick brown fox jumps over the lazy dog.")
    assert speech.audio.dtype == np.float32
    assert 2.0 < speech.duration_s < 5.0
    assert 0.1 < np.abs(speech.audio).max() <= 1.0
    assert [t.text for t in speech.tokens][:4] == ["The", "quick", "brown", "fox"]
    assert connections == []
    assert huggingface_hub.constants.HF_HUB_OFFLINE


def test_a_faster_speed_is_shorter(kokoro: KokoroSynth) -> None:
    text = "The quick brown fox jumps over the lazy dog."
    assert speak(kokoro, text, 1.5).duration_s < 0.8 * speak(kokoro, text).duration_s


def test_a_long_sentence_is_joined_from_its_chunks(kokoro: KokoroSynth) -> None:
    speech = speak(kokoro, LONG)
    starts = [t.start_s for t in speech.tokens]
    assert starts == sorted(starts)
    assert all(t.start_s <= t.end_s for t in speech.tokens)
    assert speech.tokens[-1].text == "."
    assert speech.duration_s - 0.5 < speech.tokens[-1].end_s <= speech.duration_s


def test_a_line_break_inside_a_sentence_reads_as_a_space(kokoro: KokoroSynth) -> None:
    speech = speak(kokoro, "Hello\nworld, this sentence\n\nhas line breaks.")
    assert [t.text for t in speech.tokens] == [
        "Hello",
        "world",
        ",",
        "this",
        "sentence",
        "has",
        "line",
        "breaks",
        ".",
    ]


def test_text_with_nothing_to_say_gives_no_audio(kokoro: KokoroSynth) -> None:
    speech = speak(kokoro, "***")
    assert (len(speech.audio), speech.tokens) == (0, ())


def test_tokens_kokoro_left_untimed_are_dropped(kokoro: KokoroSynth) -> None:
    # Kokoro gives this closing bracket no timing.
    assert [t.text for t in speak(kokoro, "[3]").tokens] == ["[3"]


def test_a_sentence_is_spoken_as_clean_up_says(kokoro: KokoroSynth) -> None:
    text = spoken(Sentence("It raised $5.2M at 5:00, e.g. from CLAUDE_CONFIG_DIR.[3]", 0)).text
    words = [t.text for t in speak(kokoro, text).tokens]
    assert words == [
        "It",
        "raised",
        "5.2",
        "million",
        "at",
        "5",
        "o'clock",
        ",",
        "for",
        "example",
        "from",
        "claude",
        "config",
        "dir",
        ".",
    ]


def test_a_voice_that_isnt_downloaded_says_how_to_get_it(kokoro: KokoroSynth) -> None:
    with pytest.raises(KokoroNotDownloaded, match="uv run hf download hexgrad/Kokoro-82M"):
        kokoro.synthesize("Hello.", "af_nonexistent", 1.0)
