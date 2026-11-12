"""Throwaway spike, round 2: visibility fidelity per format, page stability, aligned Readability."""

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
PAGE_SCRIPT = (Path(__file__).resolve().parents[2] / "src/lector/safari/page_script.js").read_text()
SPIKE = (HERE / "spike.js").read_text()
OUT = HERE / "out"
URLS = [r["url"] for r in json.loads((OUT / "results.json").read_text())]


def run(page, script):
    return page.evaluate("script => (0, eval)(script)", script)


def heuristic(page):
    run(page, PAGE_SCRIPT)
    answer = page.evaluate("JSON.stringify(window.__lector.init({token: 'spike'}))")
    page.evaluate("window.__lector.destroy()")
    return json.loads(answer)["sentences"]


def replay(browser, url, html):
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
    run(page, SPIKE)
    visibility = page.evaluate("__spike.blockVisibility()")
    context.close()
    return sentences, visibility


def main():
    with sync_playwright() as p:
        browser = p.webkit.launch()
        page = browser.new_context().new_page()
        for url in URLS:
            try:
                page.goto(url, wait_until="load", timeout=45000)
                page.wait_for_timeout(5000)
                run(page, SPIKE)
                captures = {m: page.evaluate(f"__spike.capture('{m}')") for m in ("plain", "marked-noscript-only", "marked")}
                live_vis = page.evaluate("__spike.blockVisibility()")
                live = heuristic(page)
                live_again = heuristic(page)
                aligned = page.evaluate("__spike.readabilityAligned()")
                row = {"url": url[:70], "stable": live == live_again, "live_n": len(live)}
                for mode, html in captures.items():
                    sentences, vis = replay(browser, url, html)
                    flips = sum(a != b for a, b in zip(live_vis, vis))
                    row[mode] = {
                        "same": sentences == live,
                        "n": len(sentences),
                        "blocks": f"{len(vis)} vs live {len(live_vis)}",
                        "visibility_flips": flips,
                    }
                row["aligned"] = {k: aligned[k] for k in ("blocks", "found", "words", "foundWords", "rangesMatch", "ms")}
                row["aligned_missed"] = aligned["missed"][:3]
                print(json.dumps(row, ensure_ascii=False), flush=True)
            except Exception as error:
                print(f"FAILED {url}: {error}", file=sys.stderr, flush=True)
        browser.close()


if __name__ == "__main__":
    main()
