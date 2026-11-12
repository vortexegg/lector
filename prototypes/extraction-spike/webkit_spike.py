"""Throwaway spike: does a captured page replay offline with the same extraction? (S1)
Does Readability map to live blocks? (S2)  Playwright WebKit only."""

import json
import re
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

HERE = Path(__file__).parent
PAGE_SCRIPT = (Path(__file__).resolve().parents[2] / "src/lector/safari/page_script.js").read_text()
SPIKE = (HERE / "spike.js").read_text()
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)

FIXED = [
    "https://www.equator.org/articles/arundhati-roy-artificial-intelligence",
    "https://en.wikipedia.org/wiki/Lector",
    "https://paulgraham.com/greatwork.html",
]
# Front pages, and a pattern for an article link on each.
DISCOVER = [
    ("https://www.theguardian.com/international", r"https://www\.theguardian\.com/[a-z-]+/\d{4}/[a-z]{3}/\d{2}/[a-z0-9-]+$"),
    ("https://arstechnica.com/", r"https://arstechnica\.com/[a-z-]+/\d{4}/\d{2}/[a-z0-9-]+/$"),
    ("https://www.bbc.com/news", r"https://www\.bbc\.com/news/articles/[a-z0-9]+$"),
    ("https://www.npr.org/", r"https://www\.npr\.org/\d{4}/\d{2}/\d{2}/[a-z0-9-]+/[a-z0-9-]+$"),
]


def run(page: Page, script: str) -> object:
    return page.evaluate("script => (0, eval)(script)", script)


def heuristic(page: Page) -> list[dict[str, object]]:
    run(page, PAGE_SCRIPT)
    answer = page.evaluate("JSON.stringify(window.__lector.init({token: 'spike'}))")
    page.evaluate("window.__lector.destroy()")
    return json.loads(answer)["sentences"]


def discover(page: Page, front: str, pattern: str) -> str | None:
    page.goto(front, wait_until="domcontentloaded", timeout=45000)
    links = page.evaluate("[...document.querySelectorAll('a[href]')].map(a => a.href.split('#')[0].split('?')[0])")
    for link in links:
        if re.match(pattern, link):
            return link
    return None


def replay(browser, url: str, html: str) -> list[dict[str, object]]:
    context = browser.new_context()
    page = context.new_page()

    def route(r):
        if r.request.url.split("#")[0] == url and r.request.resource_type == "document":
            r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        else:
            r.abort()

    page.route("**/*", route)
    page.goto(url, wait_until="load", timeout=30000)
    sentences = heuristic(page)
    context.close()
    return sentences


def first_diff(a: list[dict[str, object]], b: list[dict[str, object]]) -> str:
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return f"#{i}: live={str(x['t'])[:60]!r} replay={str(y['t'])[:60]!r}"
    return f"lengths {len(a)} vs {len(b)}"


def main() -> None:
    with sync_playwright() as p:
        browser = p.webkit.launch()
        context = browser.new_context()
        page = context.new_page()
        urls = list(FIXED)
        for front, pattern in DISCOVER:
            try:
                found = discover(page, front, pattern)
                print(f"discovered {found} from {front}")
                if found:
                    urls.append(found)
            except Exception as error:
                print(f"discover failed {front}: {error}")
        results = []
        for n, url in enumerate(urls):
            try:
                page.goto(url, wait_until="load", timeout=45000)
                page.wait_for_timeout(3000)
                live = heuristic(page)
                run(page, SPIKE)
                plain = page.evaluate("__spike.capture('plain')")
                marked = page.evaluate("__spike.capture('marked')")
                rd = page.evaluate("__spike.readability()")
                (OUT / f"{n}-plain.html").write_text(plain)
                (OUT / f"{n}-marked.html").write_text(marked)
                (OUT / f"{n}-live.json").write_text(json.dumps(live, indent=1))
                (OUT / f"{n}-readability.json").write_text(json.dumps(rd, indent=1))
                rp = replay(browser, url, plain)
                rm = replay(browser, url, marked)
                live_words = sum(len(str(s["t"]).split()) for s in live)
                row = {
                    "url": url,
                    "live_sentences": len(live),
                    "live_words": live_words,
                    "plain_same": rp == live,
                    "plain_n": len(rp),
                    "marked_same": rm == live,
                    "marked_n": len(rm),
                    "rd_ok": rd["ok"],
                    "rd_raw_words": rd["rawWords"],
                    "rd_mapped_words": rd["mappedWords"],
                    "rd_blocks": len(rd["blocks"]),
                    "rd_ms": round(rd["ms"]),
                    "plain_diff": None if rp == live else first_diff(live, rp),
                    "marked_diff": None if rm == live else first_diff(live, rm),
                }
                results.append(row)
                print(json.dumps(row), flush=True)
            except Exception as error:
                print(f"FAILED {url}: {error}", file=sys.stderr, flush=True)
        (OUT / "results.json").write_text(json.dumps(results, indent=1))
        browser.close()


if __name__ == "__main__":
    main()
