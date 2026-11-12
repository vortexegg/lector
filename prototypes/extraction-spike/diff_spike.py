"""Throwaway: where the heuristic and Readability disagree, replayed offline from captures."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
PAGE_SCRIPT = (Path(__file__).resolve().parents[2] / "src/lector/safari/page_script.js").read_text()
SPIKE = (HERE / "spike.js").read_text()
URLS = [r["url"] for r in json.loads((HERE / "out" / "results.json").read_text())]
CAPTURES = [("equator", "out-safari/0-marked.html"), ("wikipedia", "out-safari/1-marked.html"),
            ("paulgraham", "out/2-plain.html"), ("guardian", "out/3-plain.html"),
            ("ars", "out-safari/2-marked.html"), ("bbc", "out-safari/3-marked.html")]
def serve(html):
    def route(r):
        if r.request.resource_type == "document":
            r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        else:
            r.abort()
    return route
norm = lambda t: " ".join(t.split())
with sync_playwright() as p:
    b = p.webkit.launch()
    for (name, path), url in zip(CAPTURES, [URLS[0], URLS[1], URLS[2], URLS[3], URLS[4], URLS[5]]):
        ctx = b.new_context(); page = ctx.new_page()
        html = (HERE / path).read_text()
        page.route("**/*", serve(html))
        page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(1500)
        page.evaluate("s => (0, eval)(s)", PAGE_SCRIPT)
        sents = json.loads(page.evaluate("JSON.stringify(__lector.init({token:'x'}))"))["sentences"]
        page.evaluate("__lector.destroy()")
        blocks = {}
        for s in sents: blocks.setdefault(s["p"], []).append(s["t"])
        heur = [norm(" ".join(v)) for v in blocks.values()]
        page.evaluate("s => (0, eval)(s)", SPIKE)
        rd = [norm(t) for t in page.evaluate("__spike.readabilityAligned()")["texts"]]
        rdj, hj = " ".join(rd), " ".join(heur)
        only_h = [t for t in heur if t not in rdj]
        only_r = [t for t in rd if t not in hj]
        print(f"\n=== {name}: heuristic {len(heur)} blocks, readability {len(rd)} blocks")
        print("  ONLY HEURISTIC:"); [print("   -", t[:110]) for t in only_h[:12]]
        print("  ONLY READABILITY:"); [print("   +", t[:110]) for t in only_r[:12]]
        ctx.close()
    b.close()
