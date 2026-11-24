"""Each of the owner's captures that they judged an article reads every piece of body their
verdict reads, in order. Text read besides it (the header, captions, reference lists) isn't
checked here. Skipped when there are no verdicts: data/ is gitignored."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from corpus import captures, load, replay
from playwright.sync_api import Page
from test_page_script import init, inject, texts

# The owner kept this verdict as saved, though the extractor reads it differently, since they
# weren't sure what is right for a book on the Internet Archive.
KEPT_AS_SAVED = {"brickle-7134"}


def verdict(directory: Path) -> Any:
    return json.loads((directory / "verdict.json").read_text(encoding="utf-8"))


ARTICLES = [
    pytest.param(
        directory,
        id=directory.name,
        marks=[pytest.mark.xfail(strict=True, reason="kept as saved")]
        if directory.name in KEPT_AS_SAVED
        else [],
    )
    for directory in captures()
    if (directory / "verdict.json").exists() and verdict(directory)["article"]
]


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text)


def find(run: list[str], within: list[str], start: int) -> int:
    """Where the run of words first occurs in `within` at or after start, or -1."""
    for at in range(start, len(within) - len(run) + 1):
        if within[at : at + len(run)] == run:
            return at
    return -1


@pytest.mark.skipif(not ARTICLES, reason="no verdicts in data/corpus")
@pytest.mark.parametrize("directory", ARTICLES)
def test_a_capture_reads_the_body_its_verdict_reads(page: Page, directory: Path) -> None:
    capture = load(directory)
    replay(page, capture.url, capture.html)
    inject(page)
    read = words(" ".join(texts(init(page))))
    unread: list[str] = []
    position = 0
    for item in verdict(directory)["read"]:
        if item["role"] != "body":
            continue
        run = words(item["text"])
        at = find(run, read, position)
        if at < 0:
            unread.append(item["text"][:80])
        else:
            position = at + len(run)
    assert unread == []
