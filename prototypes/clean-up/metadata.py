"""Loads each public page live, runs the real page script, and records which sentences are read
with nothing on the page to highlight (a byline or date taken from the page's metadata) beside
what the page's JSON-LD and meta tags say, so a byline that names a site can be seen across many
pages. The captures can't show this: a capture has its scripts removed, JSON-LD included.

    uv run python prototypes/clean-up/metadata.py        # ~10 s a page; writes data/clean-up/metadata.json

It makes ordinary requests to the public pages in scripts/public_corpus.json, with no cookies.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from playwright.sync_api import sync_playwright  # noqa: E402

from lector.safari import page_script  # noqa: E402

OUT = ROOT / "data" / "clean-up" / "metadata.json"

FACTS = """() => {
  const text = document.body.innerText || "";
  const ld = [];
  for (const el of document.querySelectorAll('script[type="application/ld+json"]')) {
    try { ld.push(JSON.parse(el.textContent)); } catch (e) {}
  }
  const flat = ld.flatMap((x) => Array.isArray(x) ? x : (x["@graph"] ?? [x]));
  const names = (a) => [a].flat().filter(Boolean).map((x) => typeof x === "string" ? x : x.name).filter(Boolean);
  const meta = (n) => document.querySelector(`meta[name="${n}"], meta[property="${n}"]`)?.content ?? null;
  return {
    ldAuthors: [...new Set(flat.flatMap((x) => names(x.author)))],
    ldAuthorTypes: [...new Set(flat.flatMap((x) => [x.author].flat().filter(Boolean).map((a) => a["@type"] ?? "string")))],
    ldDates: [...new Set(flat.map((x) => x.datePublished).filter(Boolean))],
    metaAuthor: meta("author") ?? meta("article:author"),
    metaDate: meta("article:published_time") ?? meta("date") ?? meta("og:article:published_time"),
    visibleHas: (s) => text.includes(s),
    text,
  };
}"""


def main() -> None:
    urls = json.loads((ROOT / "scripts" / "public_corpus.json").read_text(encoding="utf-8"))
    rows = []
    with sync_playwright() as playwright:
        browser = playwright.webkit.launch()
        for index, entry in enumerate(urls):
            context = browser.new_context()
            page = context.new_page()
            row = {"id": f"public-{index:02d}", "url": entry["url"]}
            try:
                page.goto(entry["url"], wait_until="load", timeout=30_000)
                page.wait_for_timeout(2500)
                page.evaluate("script => (0, eval)(script)", page_script())
                answer = page.evaluate("() => window.__lector.init({ token: 'survey' })")
                facts = page.evaluate(
                    """() => { const f = (%s)(); const text = f.text; delete f.text; delete f.visibleHas; f.visible = text; return f; }""" % FACTS
                )
                visible = facts.pop("visible")
                row["unplaced"] = [s["t"] for s in answer["sentences"] if s.get("unplaced")]
                row["sentences"] = len(answer["sentences"])
                row["title"] = page.title()
                row.update(facts)
                row["unplaced_visible"] = [t for t in row["unplaced"] if t in visible]
            except Exception as error:  # a page that won't load is a gap in the survey, not a result
                row["error"] = f"{type(error).__name__}: {str(error)[:100]}"
            finally:
                context.close()
            rows.append(row)
            print(row["id"], len(row.get("unplaced", [])), row.get("error", ""), flush=True)
        browser.close()
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
