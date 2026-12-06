"""Each of the owner's captures that they judged an article reads exactly what their verdict
reads, in order: the header and the body, word for word. A verdict saying the page isn't an
article isn't checked, since Lector reads any page as Readability finds it. Skipped when there
are no verdicts: data/ is gitignored."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
from corpus import captures, load, replay
from playwright.sync_api import Page
from test_page_script import init, inject, texts

# Read differently from their verdicts until the header and page-structure rules land: each rule
# takes the pages it puts right off the list below.
PENDING = "waits for the header and page-structure rules"

# Pages read differently from their verdicts, on purpose. The owner kept brickle-7134's verdict
# as saved, unsure what is right for a book on the Internet Archive, and brickle-9594, an
# Amazon book page, reads its ratings and product details as well, which the roadmap's
# extraction gaps pin for later.
KNOWN = {
    "brickle-7134": "kept as saved",
    "brickle-9594": "a store page, pinned in the roadmap",
    "brickle-1286": PENDING,
    "brickle-4332": PENDING,
    "brickle-4437": PENDING,
    "public-11": PENDING,
    "public-16": PENDING,
    "public-17": PENDING,
    "public-20": PENDING,
    "public-24": PENDING,
    "public-25": PENDING,
    "public-27": PENDING,
    "public-28": PENDING,
    "public-29": PENDING,
    "public-30": PENDING,
    "public-31": PENDING,
    "public-32": PENDING,
    "public-40": PENDING,
    "public-41": PENDING,
    "public-42": PENDING,
    "public-45": PENDING,
    "public-46": PENDING,
    "public-47": PENDING,
    "public-58": PENDING,
    "public-59": PENDING,
    "public-64": PENDING,
    "public-67": PENDING,
    "public-68": PENDING,
    "public-70": PENDING,
    "public-74": PENDING,
    "public-75": PENDING,
}


def verdict(directory: Path) -> Any:
    return json.loads((directory / "verdict.json").read_text(encoding="utf-8"))


ARTICLES = [
    pytest.param(
        directory,
        id=directory.name,
        marks=[pytest.mark.xfail(strict=True, reason=KNOWN[directory.name])]
        if directory.name in KNOWN
        else [],
    )
    for directory in captures()
    if (directory / "verdict.json").exists() and verdict(directory)["article"]
]


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text)


@pytest.mark.skipif(not ARTICLES, reason="no verdicts in data/corpus")
@pytest.mark.parametrize("directory", ARTICLES)
def test_a_capture_reads_what_its_verdict_reads(page: Page, directory: Path) -> None:
    capture = load(directory)
    replay(page, capture.url, capture.html)
    inject(page)
    read = " ".join(words(" ".join(texts(init(page)))))
    expected = " ".join(words(" ".join(item["text"] for item in verdict(directory)["read"])))
    assert read == expected
