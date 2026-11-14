"""Every capture under data/corpus/ replays offline with the sentences read on the live page,
except one whose HTML the capture found reads back differently from the page. Skipped when
there are no captures: data/ is gitignored, so a fresh checkout has none."""

from pathlib import Path

import pytest
from corpus import captures, load, replay
from playwright.sync_api import Page
from test_page_script import init, inject

CAPTURED = captures()


@pytest.mark.skipif(not CAPTURED, reason="no captures in data/corpus")
@pytest.mark.parametrize("directory", CAPTURED, ids=[path.name for path in CAPTURED])
def test_a_capture_replays_with_the_sentences_read_live(page: Page, directory: Path) -> None:
    capture = load(directory)
    replay(page, capture.url, capture.html)
    inject(page)
    replayed = init(page)["sentences"]
    if capture.differs_at is not None and replayed != capture.sentences:
        pytest.skip(f"its HTML reads back differently from {capture.differs_at}")
    assert replayed == capture.sentences
