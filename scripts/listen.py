"""Speak text through the engine to the default output device, as a listening check.

    uv run --with sounddevice scripts/listen.py
    uv run --with sounddevice scripts/listen.py "Your own text. More of it." --voice af_bella

With no text it reads a sample whose middle sentence is long enough for Kokoro to split
into chunks. `--with` supplies sounddevice until the player adds it to the project.
"""

import argparse
import re
import time

import sounddevice as sd

from lector.core.engine import SAMPLE_RATE, Engine, KokoroSynth
from lector.core.session import READ_AHEAD, Rendition, Synthesize

SAMPLE = (
    "Lector reads the article in front of you, one sentence at a time."
    " When the committee finally gathered in the long hall after a winter of postponed meetings,"
    " unanswered letters and quietly abandoned proposals, its members found that the questions"
    " they had come to settle, about the budget, the library, the bridge over the river and the"
    " future of the old school on the hill, had grown into a tangle so dense that no single"
    " evening, however patient the chair and however generous the coffee, could hope to unpick"
    " more than a few of its knots before the lamps were turned down and everyone walked home"
    " through the snow, still arguing."
    " Then it stops, and waits for the next page."
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Speak text through the engine.")
    parser.add_argument("text", nargs="?", default=SAMPLE)
    parser.add_argument("--voice", default="af_heart")
    parser.add_argument("--speed", type=float, default=1.0)
    args = parser.parse_args()
    sentences = re.split(r"(?<=[.!?])\s+", args.text.strip())

    started = time.perf_counter()
    synth = KokoroSynth(args.voice)
    print(f"Kokoro loaded in {time.perf_counter() - started:.1f} s")

    def rendition(index: int) -> Rendition:
        return Rendition(index, args.voice, args.speed)

    with Engine(synth, sentences) as engine:
        for i, text in enumerate(sentences):
            last = min(i + READ_AHEAD, len(sentences) - 1)
            ahead = tuple(rendition(j) for j in range(i + 1, last + 1))
            engine.request(Synthesize(rendition(i), ahead))
            asked = time.perf_counter()
            while (speech := engine.get(rendition(i))) is None:
                time.sleep(0.01)
            waited = time.perf_counter() - asked
            print(f"{i + 1}/{len(sentences)}  after {waited:.2f} s, {speech.duration_s:.1f} s:")
            print(f"    {text}")
            sd.play(speech.audio, SAMPLE_RATE)
            sd.wait()


if __name__ == "__main__":
    main()
