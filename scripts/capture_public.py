"""Capture the public part of the extraction corpus in Playwright's WebKit.

    uv run scripts/capture_public.py

Loads each page listed in public_corpus.json (two articles from each of 30 sites' feeds and
20 from Hacker News's front page, drawn on 2026-11-12), waits for it to settle, and keeps
its capture as data/corpus/public-NN/. A page captured in an earlier run is kept, so a rerun
only fills the gaps; delete a capture's directory to take it again. Pages change and
disappear, so a capture is the page as it was that day.
"""

import json
import sys
from pathlib import Path

from corpus import PlaywrightTab, Target, capture_all
from playwright.sync_api import sync_playwright

PAGES = Path(__file__).with_name("public_corpus.json")


def targets() -> list[Target]:
    pages = json.loads(PAGES.read_text(encoding="utf-8"))
    return [Target(f"public-{number:02d}", page["url"]) for number, page in enumerate(pages)]


def main() -> int:
    with sync_playwright() as playwright:
        browser = playwright.webkit.launch()
        try:
            outcome = capture_all(targets(), PlaywrightTab(browser), "public")
        finally:
            browser.close()
    print(outcome.summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
