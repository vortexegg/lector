"""Capture a sample of the owner's brickle bookmarks from their own Safari, for the extraction
corpus. Only the owner runs this: it reads the brickle library and drives their Safari.

    uv run scripts/capture_corpus.py --dry-run    # list the sample; Safari isn't touched
    uv run scripts/capture_corpus.py              # capture it
    uv run scripts/capture_corpus.py --url URL --id NAME   # capture one page, as data/corpus/NAME/

The sample is 50 bookmarks, taken in turn from each year they were saved, at most two from
any one site, drawn with a fixed seed so every run picks the same ones. Banished bookmarks
and links to PDFs are left out. The library is opened read-only.

It opens one Safari window and loads each bookmark in it in turn, waits for the page to
settle, and keeps its capture as data/corpus/brickle-<item id>/. It never closes a window:
close the capture window yourself when it's done. Leave that window alone while it runs;
other windows and other apps are fine. If a dialog appears in it, dismiss it. A bookmark
captured in an earlier run is kept, so a rerun after a stop fills only the gaps.

Needs Safari running, with Develop ▸ Allow JavaScript from Apple Events on.
"""

import argparse
import random
import sqlite3
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Self
from urllib.parse import urlsplit

from corpus import TabGone, Target, capture_all, captures

from lector.safari.bridge import NO_SUCH_OBJECT, Run, SafariError, literal, run_applescript

BRICKLE = Path.home() / "Library" / "Application Support" / "brickle" / "brickle.db"
COUNT = 50
PER_SITE = 2
SEED = 20261113

# Each bookmark with the earliest date it was saved, leaving out banished ones. The library
# records no type for any of them, so there is nothing else to filter on.
QUERY = """
SELECT item.id, item.url, item.title, MIN(item_saved_date.saved_date)
FROM item
JOIN item_saved_date ON item_saved_date.item_id = item.id
WHERE item.banished_at IS NULL
    AND (item.url LIKE 'http://%' OR item.url LIKE 'https://%')
GROUP BY item.id
ORDER BY item.id
"""

# Opens an empty window and answers its id, found as the one id that wasn't there before:
# Safari keeps a closed window in its scripting model for a while.
OPEN = """tell application "Safari"
set earlier to id of every window
make new document with properties {URL:"about:blank"}
repeat with opened in windows
if earlier does not contain {id of opened} then return id of opened as text
end repeat
end tell"""


@dataclass(frozen=True)
class Bookmark:
    item: int
    url: str
    title: str | None
    # The earliest date it was saved, as YYYY-MM-DD.
    saved: str

    @property
    def year(self) -> int:
        return int(self.saved[:4])


def bookmarks(library: Path) -> list[Bookmark]:
    """Every bookmark in the brickle library the sample can draw on, in item order."""
    connection = sqlite3.connect(f"{library.as_uri()}?mode=ro", uri=True)
    try:
        rows = connection.execute(QUERY).fetchall()
    finally:
        connection.close()
    return [Bookmark(*row) for row in rows if not urlsplit(row[1]).path.lower().endswith(".pdf")]


def site(url: str) -> str:
    return (urlsplit(url).hostname or "").removeprefix("www.")


def sample(
    candidates: list[Bookmark], count: int = COUNT, per_site: int = PER_SITE, seed: int = SEED
) -> list[Bookmark]:
    """Up to `count` bookmarks, taken from each year saved in turn, with at most `per_site`
    from any one site. The same seed always gives the same sample, and a smaller count gives
    the start of a larger one's."""
    shuffled = sorted(candidates, key=lambda bookmark: bookmark.item)
    random.Random(seed).shuffle(shuffled)
    by_year: dict[int, list[Bookmark]] = {}
    for bookmark in shuffled:
        by_year.setdefault(bookmark.year, []).append(bookmark)
    queues = [by_year[year] for year in sorted(by_year)]
    taken: list[Bookmark] = []
    from_site: Counter[str] = Counter()
    while len(taken) < count and any(queues):
        for queue in queues:
            while queue and len(taken) < count:
                bookmark = queue.pop(0)
                if from_site[site(bookmark.url)] < per_site:
                    from_site[site(bookmark.url)] += 1
                    taken.append(bookmark)
                    break
    return taken


class CaptureWindow:
    """The one Safari window the capture runs in, addressed by its id. Nothing here closes
    it: scripts that closed a Safari window of their own have closed the owner's other
    windows too, for reasons not yet known."""

    def __init__(self, window_id: int, run: Run = run_applescript) -> None:
        self.id = window_id
        self._run = run

    @classmethod
    def open(cls, run: Run = run_applescript) -> Self:
        answer = run(OPEN)
        if answer is None:
            raise SafariError("Safari didn't open a new window")
        return cls(int(answer), run)

    def load(self, url: str) -> None:
        self._tell(f"set URL of tab 1 of window id {self.id} to {literal(url)}")

    def javascript(self, script: str) -> str | None:
        return self._tell(f"do JavaScript {literal(script)} in tab 1 of window id {self.id}")

    def _tell(self, command: str) -> str | None:
        try:
            return self._run(f'tell application "Safari" to {command}')
        except SafariError as error:
            if error.number == NO_SUCH_OBJECT:
                raise TabGone from error
            raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture a sample of brickle bookmarks.")
    parser.add_argument("--dry-run", action="store_true", help="list the sample only")
    parser.add_argument("--count", type=int, default=COUNT)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--library", type=Path, default=BRICKLE)
    parser.add_argument("--url", help="capture this one page instead of the sample")
    parser.add_argument("--id", help="with --url, the name its capture is kept under")
    args = parser.parse_args(argv)
    if args.url is not None:
        # One page, as the owner's Safari shows it; the library isn't opened.
        if args.id is None:
            parser.error("--url needs --id, the name its capture is kept under")
        if args.dry_run:
            print(f"{args.id}  {args.url}\n1 page; Safari wasn't touched.")
            return 0
        targets, source = [Target(args.id, args.url)], "safari"
    else:
        chosen = sample(bookmarks(args.library), args.count, seed=args.seed)
        if args.dry_run:
            for bookmark in chosen:
                title = bookmark.title or bookmark.url
                print(f"{bookmark.year}  brickle-{bookmark.item}  {site(bookmark.url)}  {title}")
            print(f"{len(chosen)} in the sample; Safari wasn't touched.")
            return 0
        targets = [Target(f"brickle-{bookmark.item}", bookmark.url) for bookmark in chosen]
        source = "brickle"
    if {target.id for target in targets} <= {directory.name for directory in captures()}:
        print("Every page asked for has been captured: delete its directory to take it again.")
        return 0
    if run_applescript('return (application "Safari" is running) as text') != "true":
        print("Safari isn't running: open it, then run this again.", file=sys.stderr)
        return 1
    window = CaptureWindow.open()
    try:
        outcome = capture_all(targets, window, source)
    except TabGone:
        print("The capture window was closed, so the run stopped. Run it again to carry on.")
        return 1
    print(outcome.summary())
    print("Close the capture window when you're ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
