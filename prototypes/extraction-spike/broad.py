"""Throwaway: run the three candidates over the broad sample and save outlines for judging."""

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
PAGE_SCRIPT = (Path(__file__).resolve().parents[2] / "src/lector/safari/page_script.js").read_text()
SPIKE = (HERE / "spike.js").read_text()
OUT = HERE / "broad"
OUT.mkdir(exist_ok=True)
SAMPLE = json.loads((HERE / "sample.json").read_text())
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/27.2 Safari/605.1.15"


def main() -> None:
    with sync_playwright() as p:
        browser = p.webkit.launch()
        for n, item in enumerate(SAMPLE):
            target = OUT / f"{n:02d}.json"
            if target.exists():
                continue
            context = browser.new_context(user_agent=UA, viewport={"width": 1280, "height": 900})
            page = context.new_page()
            try:
                page.goto(item["url"], wait_until="load", timeout=40000)
            except Exception as error:
                if "Timeout" not in str(error):
                    print(f"{n:02d} FAILED load {item['url']}: {str(error)[:120]}", flush=True)
                    context.close()
                    continue
            try:
                page.wait_for_timeout(3000)
                page.evaluate("s => (0, eval)(s)", PAGE_SCRIPT)
                sentences = json.loads(page.evaluate("JSON.stringify(window.__lector.init({token: 'x'}))"))["sentences"]
                page.evaluate("window.__lector.destroy()")
                page.evaluate("s => (0, eval)(s)", SPIKE)
                result = page.evaluate("t => __spike.compare(t)", [s["t"] for s in sentences])
                capture = page.evaluate("__spike.capture('marked')")
                (OUT / f"{n:02d}.html").write_text(capture)
                result.update(n=n, source=item["source"], url=page.url, heuristic_sentences=len(sentences))
                target.write_text(json.dumps(result, ensure_ascii=False, indent=1))
                words = lambda key: sum(l["words"] for l in result["lines"] if l[key])
                print(
                    f"{n:02d} {item['source']:14} H {words('h'):5} R {words('r'):5} X {words('x'):5}"
                    f" lines {len(result['lines']):4} located {result['located']} {page.url[:70]}",
                    flush=True,
                )
            except Exception as error:
                print(f"{n:02d} FAILED extract {item['url']}: {str(error)[:160]}", flush=True)
            finally:
                context.close()
        browser.close()


if __name__ == "__main__":
    sys.exit(main())
