"""Capture a page from the owner's Safari at the moment the owner says, not when it settles.
Run by the owner:

    uv run python prototypes/misbehaving/capture_when_seen.py

The Guardian's "support us" ask arrives inside the article text at a random time after the
page has loaded, so the corpus script's capture (taken 2 s after the text stops changing)
has never held it. This loads the page in a Safari window of its own, brought to the front,
waits for it to settle as the corpus script does, then waits for the owner to press Enter
once they can see the ask, and captures the page then, as data/corpus/<id>/. It composes
the corpus script's own capture: only the moment of the copy differs. Like that script, it
never closes its window.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))

import capture_corpus  # noqa: E402
import corpus  # noqa: E402

from lector.safari.bridge import run_applescript  # noqa: E402

GUARDIAN = "https://www.theguardian.com/technology/2026/nov/12/nvidia-ceo-jensen-huang-resigns"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--url", default=GUARDIAN)
    parser.add_argument("--id", default="safari-guardian-seen")
    args = parser.parse_args()
    if (corpus.CORPUS / args.id / "meta.json").exists():
        print(f"data/corpus/{args.id} exists already: delete it to take it again.")
        return 1
    if run_applescript('return (application "Safari" is running) as text') != "true":
        print("Safari isn't running: open it, then run this again.", file=sys.stderr)
        return 1

    settle = corpus.settle

    def settle_then_wait(*given, **named) -> bool:
        started = time.monotonic()
        settled = settle(*given, **named)
        waited = time.monotonic() - started
        print(f"The page {'settled' if settled else 'was still changing'} after {waited:.1f} s.")
        print('Watch the page in the window titled with the article\'s headline. When the "support us"')
        print("ask shows inside the article's text, come back here and press Enter to capture the page.")
        print("If it hasn't shown after a few minutes, type n and press Enter to capture it anyway.")
        seen = input(">>> ").strip().lower() != "n"
        print(f"Capturing {time.monotonic() - started:.1f} s after the load"
              f" ({'the ask was seen' if seen else 'the ask was not seen'}).", flush=True)
        return settled

    # The corpus script's capture_one waits through `settle` before it copies the page.
    corpus.settle = settle_then_wait
    window = capture_corpus.CaptureWindow.open()
    run_applescript(f'tell application "Safari"\nactivate\nset index of window id {window.id} to 1\nend tell')
    print("A Safari window has opened in front for the capture; leave it open until this finishes.")
    outcome = corpus.capture_all([corpus.Target(args.id, args.url)], window, "safari")
    print(outcome.summary())
    print("Close the capture window when you're ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
