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

# Pages read differently from their verdicts, on purpose. The owner kept brickle-7134's verdict
# as saved, unsure what is right for a book on the Internet Archive, and brickle-9594, an
# Amazon book page, reads its ratings and product details as well, which the roadmap's
# extraction gaps pin for later.
KNOWN = {
    "brickle-7134": "kept as saved",
    "brickle-9594": "a store page, pinned in the roadmap",
    # Gaps the roadmap's "Known gaps in page extraction" numbers, and costs it records as
    # accepted.
    "brickle-4253": "the section label 'Fake Friends' isn't read (an accepted cost)",
    "public-16": "the author box after the article isn't read (gap 3)",
    "public-17": "the author box after the article isn't read (gap 3)",
    "public-27": "the 'Authors' label above the names isn't read (an accepted cost)",
    "public-28": "the authors after the article and the hero's caption aren't read (gap 3)",
    "public-29": "the authors after the article aren't read (gap 3)",
    "public-30": "a short standfirst isn't read, a promo and a credit are (gaps 9 and 4)",
    "public-31": "a promo and an image credit after the article are read (gap 4)",
    "public-42": "the site's name is read as the headline, the closing date isn't (gaps 6, 4)",
    "public-46": "Readability takes the sidebar for the post (gap 1)",
    "public-47": "Readability takes the sidebar for the post (gap 1)",
    "public-64": "the links to other sessions after the article are read (gap 2)",
    "public-68": "a sticky box's details aren't read (an accepted cost), nor the headline (gap 8)",
    "public-70": "a player's 'Listen to article' is read (gap 10)",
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
