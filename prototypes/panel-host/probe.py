"""Does a page keep an element Lector adds after it has loaded? Adds a
host under <html> and another under <body>, each with a shadow root holding a fixed panel
at the top right, scrolls for 15 s, then checks each host is still in the page, unchanged
by the page's CSS, and on top at its panel's centre."""

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

URLS = [
    "https://www.theguardian.com/technology/2026/nov/12/nvidia-ceo-jensen-huang-resigns",
    "https://www.bbc.co.uk/news/articles/cm20v66jq611o",
    "https://www.npr.org/2026/11/12/g-s1-153219/the-deliberate-sinking-of-the-ss-united-states",
    "https://www.theatlantic.com/international/2026/11/netanyahu-election-denial-israel/689386/",
    "https://www.newyorker.com/news/the-political-scene/how-the-2026-midterm-results-will-change-america",
    "https://www.vox.com/climate/509065/rota-cconservationmariana-crow-super-typhoon-bavi",
    "https://www.wired.com/story/synchron-pauses-trials-of-its-brain-implant-due-to-performance-issues/",
    "https://arstechnica.com/gadgets/2026/11/apple-is-shuttering-its-28-year-old-online-community-forum/",
    "https://www.theverge.com/ai-artificial-intelligence/1032069/jensen-huang-resignation-affair-chips-smuggling",
    "https://slate.com/advice/2026/11/sex-advice-fitness-libido-arousal.html",
    "https://www.propublica.org/article/generic-prescription-drug-supply-fda-explained",
    "https://www.quantamagazine.org/the-case-for-a-bubble-at-lifes-start-20261110/",
    "https://theconversation.com/when-a-walmart-closes-what-happens-to-nearby-stores-294847",
    "https://nautil.us/whats-all-that-coffee-doing-to-your-gut-1286572/",
    "https://www.smithsonianmag.com/smart-news/octopuses-are-the-ultimate-escape-artists-now-scientists-know-how-the-creatures-contort-themselves-to-squeeze-through-tiny-holes-180989846/",
    "https://www.washingtonpost.com/world/2026/11/11/pope-leo-returns-peru-his-adopted-homeland/",
    "https://www.ycombinator.com/library/Tq-jensen-huang-the-mindset-that-built-nvidia",
    "https://www.astralcodexten.com/p/your-book-review-orality-and-literacy",
    "https://www.noahpinion.blog/p/there-is-no-indian-question",
    "https://medium.com/@izzetcansorna/spurious-correlations-and-shortcut-learning-does-the-model-learn-the-cow-or-the-grass-863fc6d3f68e",
    "https://apnews.com/article/nvidia-megaspeed-china-singapore-huang-5403f152a601cf82ce939f1d24fffa0f",
    "https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-hydrogen/",
    "https://antigravity.google/blog/gemini-4-hydrogen-in-google-antigravity/",
    "https://developer.apple.com/foundation-models-framework/",
    "https://www.nature.com/articles/s40494-026-02958-x",
    "https://ipo.anthropic.com/us/",
]

ADD = """
() => {
  const t0 = performance.now();
  window.__hp = { removed: [] };
  function host(name, parent) {
    const h = document.createElement(name);
    const root = h.attachShadow({ mode: 'open' });
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(':host { all: initial; position: fixed; top: 12px; right: 12px; z-index: 2147483647; }'
      + ' .panel { width: 200px; height: 80px; background: #222; color: #fff; font: 13px -apple-system, sans-serif; }');
    root.adoptedStyleSheets = [sheet];
    const p = document.createElement('div'); p.className = 'panel'; p.textContent = name; root.append(p);
    parent.append(h);
    return h;
  }
  window.__hp.html = host('lector-ui', document.documentElement);
  window.__hp.body = host('lector-ui-body', document.body);
  new MutationObserver((ms) => { for (const m of ms) for (const n of m.removedNodes)
    if (n === window.__hp.html || n === window.__hp.body) window.__hp.removed.push([n.tagName.toLowerCase(), Math.round(performance.now() - t0)]);
  }).observe(document.documentElement, { childList: true, subtree: true });
  const s = getComputedStyle(document.documentElement), b = getComputedStyle(document.body);
  return { htmlTransform: s.transform, htmlFilter: s.filter, bodyTransform: b.transform, bodyFilter: b.filter,
           bodyContain: b.contain, bodyOverflow: b.overflow };
}
"""

CHECK = """
() => {
  const out = {};
  for (const k of ['html', 'body']) {
    const h = window.__hp[k];
    const p = h.shadowRoot.querySelector('.panel');
    const r = p.getBoundingClientRect();
    const s = getComputedStyle(h);
    const at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    out[k] = { connected: h.isConnected, parent: h.parentNode && h.parentNode.nodeName,
      rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
      position: s.position, display: s.display, opacity: s.opacity, zIndex: s.zIndex,
      onTop: at === h, topElement: at ? at.tagName.toLowerCase() + '.' + (at.getAttribute('class') || '').slice(0, 30) : null };
  }
  out.removed = window.__hp.removed;
  out.innerWidth = innerWidth;
  return out;
}
"""


def main() -> None:
    results = []
    with sync_playwright() as p:
        browser = p.webkit.launch()
        for url in URLS:
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            r = {"url": url}
            try:
                page.goto(url, wait_until="load", timeout=45000)
                time.sleep(4)
                r["page"] = page.evaluate(ADD)
                for _ in range(10):
                    page.mouse.wheel(0, 900)
                    time.sleep(1.5)
                r["after"] = page.evaluate(CHECK)
            except Exception as e:  # noqa: BLE001
                r["error"] = repr(e)[:200]
            results.append(r)
            ctx.close()
            print(json.dumps(r), flush=True)
        browser.close()
    (Path(__file__).parent / "hostprobe.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
    sys.exit(0)
