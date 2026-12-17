import time

import numpy as np
import numpy.typing as npt
import pytest

from lector.core.engine import SAMPLE_RATE, FakeSynth, Speech
from lector.core.player import BLOCK_FRAMES, Player, PlayerError, describe_output, output
from lector.core.session import Rendition

FIRST = Rendition(0, "af_heart", 1.0)
SECOND = Rendition(1, "af_heart", 1.0)


def speech(frames: int, first: int = 1) -> Speech:
    """Audio whose every sample differs, so a test can see which ones were written."""
    return Speech(np.arange(first, first + frames, dtype=np.float32), ())


def block(player: Player, frames: int = BLOCK_FRAMES) -> npt.NDArray[np.float32]:
    """Ask the player for one block, as the audio device would."""
    # NaN shows any sample the callback forgot to write.
    out = np.full((frames, 1), np.nan, np.float32)
    player.callback(out, frames, None, None)
    return out[:, 0]


def test_an_idle_player_writes_silence() -> None:
    player = Player()
    assert np.array_equal(block(player), np.zeros(BLOCK_FRAMES, np.float32))
    assert player.position_s == 0.0
    assert player.finished is None


def test_playing_writes_the_audio_and_advances_the_position() -> None:
    player = Player()
    audio = speech(3 * BLOCK_FRAMES)
    player.play(FIRST, audio)
    assert np.array_equal(block(player), audio.audio[:BLOCK_FRAMES])
    assert np.array_equal(block(player), audio.audio[BLOCK_FRAMES : 2 * BLOCK_FRAMES])
    assert player.position_s == 2 * BLOCK_FRAMES / SAMPLE_RATE
    assert player.finished is None


def test_a_block_that_straddles_the_end_writes_the_rest_then_silence() -> None:
    player = Player()
    audio = speech(BLOCK_FRAMES + 100)
    player.play(FIRST, audio)
    block(player)
    out = block(player)
    assert np.array_equal(out[:100], audio.audio[BLOCK_FRAMES:])
    assert np.array_equal(out[100:], np.zeros(BLOCK_FRAMES - 100, np.float32))
    assert player.finished == FIRST
    assert player.position_s == audio.duration_s


def test_finished_only_once_the_last_sample_is_written() -> None:
    player = Player()
    player.play(FIRST, speech(2 * BLOCK_FRAMES))
    block(player)
    assert player.finished is None
    block(player)
    assert player.finished == FIRST


def test_a_finished_sentence_stays_finished_and_writes_silence() -> None:
    player = Player()
    player.play(FIRST, speech(BLOCK_FRAMES))
    block(player)
    assert np.array_equal(block(player), np.zeros(BLOCK_FRAMES, np.float32))
    assert player.finished == FIRST


def test_pausing_writes_silence_and_holds_the_position() -> None:
    player = Player()
    audio = speech(3 * BLOCK_FRAMES)
    player.play(FIRST, audio)
    block(player)
    player.pause()
    assert np.array_equal(block(player), np.zeros(BLOCK_FRAMES, np.float32))
    assert player.position_s == BLOCK_FRAMES / SAMPLE_RATE
    player.resume()
    assert np.array_equal(block(player), audio.audio[BLOCK_FRAMES : 2 * BLOCK_FRAMES])


def test_a_paused_player_stays_paused_when_new_audio_is_loaded() -> None:
    player = Player()
    player.pause()
    player.play(FIRST, speech(BLOCK_FRAMES))
    assert np.array_equal(block(player), np.zeros(BLOCK_FRAMES, np.float32))
    assert player.position_s == 0.0
    assert player.finished is None


def test_empty_audio_finishes_on_the_first_block() -> None:
    player = Player()
    player.play(FIRST, speech(0))
    assert player.finished is None
    assert np.array_equal(block(player), np.zeros(BLOCK_FRAMES, np.float32))
    assert player.finished == FIRST


def test_empty_audio_waits_for_a_resume_to_finish() -> None:
    player = Player()
    player.pause()
    player.play(FIRST, speech(0))
    block(player)
    assert player.finished is None
    player.resume()
    block(player)
    assert player.finished == FIRST


def test_stop_silences_and_drops_the_audio() -> None:
    player = Player()
    player.play(FIRST, speech(3 * BLOCK_FRAMES))
    block(player)
    player.stop()
    assert np.array_equal(block(player), np.zeros(BLOCK_FRAMES, np.float32))
    assert player.position_s == 0.0
    assert player.finished is None


def test_playing_again_starts_from_the_beginning_unfinished() -> None:
    player = Player()
    audio = speech(BLOCK_FRAMES)
    player.play(FIRST, audio)
    block(player)
    assert player.finished == FIRST
    player.play(FIRST, audio)
    assert player.finished is None
    assert player.position_s == 0.0
    assert np.array_equal(block(player), audio.audio)


def test_the_next_sentence_replaces_the_one_playing() -> None:
    player = Player()
    first, second = speech(3 * BLOCK_FRAMES), speech(2 * BLOCK_FRAMES, first=10_000)
    player.play(FIRST, first)
    block(player)
    player.play(SECOND, second)
    assert np.array_equal(block(player), second.audio[:BLOCK_FRAMES])
    assert player.position_s == BLOCK_FRAMES / SAMPLE_RATE


def test_a_failing_callback_writes_silence_and_raises_on_the_next_read() -> None:
    player = Player()
    player.play(FIRST, speech(BLOCK_FRAMES))
    # A buffer without a channel axis, which the callback can't index.
    out = np.full(BLOCK_FRAMES, np.nan, np.float32)
    player.callback(out, BLOCK_FRAMES, None, None)
    assert np.array_equal(out, np.zeros(BLOCK_FRAMES, np.float32))
    with pytest.raises(PlayerError) as raised:
        _ = player.finished
    assert isinstance(raised.value.__cause__, IndexError)
    with pytest.raises(PlayerError):
        _ = player.position_s
    assert np.array_equal(block(player), np.zeros(BLOCK_FRAMES, np.float32))


def test_plays_silence_through_the_default_output_device() -> None:
    sounddevice = pytest.importorskip("sounddevice")
    try:
        sounddevice.query_devices(kind="output")
    except sounddevice.PortAudioError:
        pytest.skip("no audio output device")
    player = Player()
    silence = FakeSynth().synthesize("Two words.", "af_heart", 1.0)
    with output(player):
        player.play(FIRST, silence)
        deadline = time.monotonic() + 5
        while player.finished is None:
            assert time.monotonic() < deadline, "the device never asked for the audio"
            time.sleep(0.01)
    assert player.position_s == silence.duration_s == 0.2


def test_the_output_described_is_the_default_one_with_the_outputs_known(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sounddevice = pytest.importorskip("sounddevice")
    speakers = {"name": "MacBook Pro Speakers", "max_output_channels": 2}
    headphones = {"name": "Headphones", "max_output_channels": 2}
    microphone = {"name": "MacBook Pro Microphone", "max_output_channels": 0}

    def query_devices(device: None = None, kind: str | None = None) -> object:
        return headphones if kind == "output" else [microphone, speakers, headphones]

    monkeypatch.setattr(sounddevice, "query_devices", query_devices)
    assert describe_output() == (
        "Headphones (PortAudio knows of: MacBook Pro Speakers, Headphones)"
    )


def test_no_output_device_is_described_as_such(monkeypatch: pytest.MonkeyPatch) -> None:
    sounddevice = pytest.importorskip("sounddevice")

    def query_devices(device: None = None, kind: str | None = None) -> object:
        raise sounddevice.PortAudioError("Error querying device -1")

    monkeypatch.setattr(sounddevice, "query_devices", query_devices)
    assert describe_output() == "no audio output (Error querying device -1)"
