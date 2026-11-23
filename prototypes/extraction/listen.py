"""Reads an article aloud as the prototype extracts it, so the owner can judge code blocks by
ear. It plays sound, so the owner runs it.

    cd prototypes/extraction
    ../../.venv/bin/python -I listen.py brickle-12142 --code read       # code read as written
    ../../.venv/bin/python -I listen.py brickle-12142 --code skip       # code left out
    ../../.venv/bin/python -I listen.py brickle-12142 --code announce   # "Code block." instead

--from N starts at sentence N (the numbers it prints). Ctrl-C stops it.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "data" / "extraction"


def sentences(capture_id: str, code: str) -> list[tuple[str, bool]]:
    """The article's sentences as they'd be spoken, each marked when it comes from code."""
    result = json.loads((OUT / f"{capture_id}.json").read_text(encoding="utf-8"))
    out: list[tuple[str, bool]] = []
    for sentence in result["sentences"]:
        if not sentence["code"]:
            out.append((sentence["text"], False))
        elif code == "read":
            out.append((sentence["text"], True))
        elif code == "announce" and not (out and out[-1] == ("Code block.", True)):
            # One announcement for a run of code, however many blocks it holds.
            out.append(("Code block.", True))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("id")
    parser.add_argument("--code", choices=["read", "skip", "announce"], required=True)
    parser.add_argument("--from", dest="start", type=int, default=1)
    parser.add_argument("--voice", default="af_heart")
    parser.add_argument("--speed", type=float, default=1.0)
    args = parser.parse_args()
    spoken = sentences(args.id, args.code)
    texts = [text for text, _ in spoken]
    print(f"{args.id}, code {args.code}: {len(texts)} sentences, {sum(c for _, c in spoken)} from code")

    # The engine reads HF_HUB_OFFLINE as it loads, so nothing here touches the network.
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from lector.core.engine import Engine, KokoroSynth
    from lector.core.player import Player, output
    from lector.core.session import READ_AHEAD, Rendition, Synthesize

    synth = KokoroSynth(args.voice)

    def rendition(index: int) -> Rendition:
        return Rendition(index, args.voice, args.speed)

    player = Player()
    with Engine(synth, texts) as engine, output(player):
        for i in range(max(0, args.start - 1), len(texts)):
            last = min(i + READ_AHEAD, len(texts) - 1)
            engine.request(Synthesize(rendition(i), tuple(rendition(j) for j in range(i + 1, last + 1))))
            while (speech := engine.get(rendition(i))) is None:
                time.sleep(0.01)
            mark = "  [code]" if spoken[i][1] else ""
            print(f"{i + 1}/{len(texts)}{mark}  {texts[i]}", flush=True)
            player.play(rendition(i), speech)
            while player.finished is None:
                time.sleep(0.01)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
