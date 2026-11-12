"""Throwaway: a broad random-ish sample of article URLs from RSS/Atom feeds and Hacker News."""

import json
import random
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

FEEDS = {
    "guardian": "https://www.theguardian.com/international/rss",
    "bbc": "https://feeds.bbci.co.uk/news/rss.xml",
    "npr": "https://feeds.npr.org/1001/rss.xml",
    "aljazeera": "https://www.aljazeera.com/xml/rss/all.xml",
    "atlantic": "https://www.theatlantic.com/feed/all/",
    "newyorker": "https://www.newyorker.com/feed/everything",
    "vox": "https://www.vox.com/rss/index.xml",
    "wired": "https://www.wired.com/feed/rss",
    "ars": "https://feeds.arstechnica.com/arstechnica/index",
    "verge": "https://www.theverge.com/rss/index.xml",
    "slate": "https://slate.com/feeds/all.rss",
    "propublica": "https://www.propublica.org/feeds/propublica/main",
    "aeon": "https://aeon.co/feed.rss",
    "quanta": "https://www.quantamagazine.org/feed/",
    "conversation": "https://theconversation.com/us/articles.atom",
    "nautilus": "https://nautil.us/feed/",
    "smithsonian": "https://www.smithsonianmag.com/rss/latest_articles/",
    "nytimes": "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",
    "washpost": "https://feeds.washingtonpost.com/rss/world",
    "danluu": "https://danluu.com/atom.xml",
    "jvns": "https://jvns.ca/atom.xml",
    "simonwillison": "https://simonwillison.net/atom/everything/",
    "daringfireball": "https://daringfireball.net/feeds/main",
    "kottke": "https://kottke.org/index.xml",
    "acx": "https://www.astralcodexten.com/feed",
    "noahpinion": "https://www.noahpinion.blog/feed",
    "fowler": "https://martinfowler.com/feed.atom",
    "medium": "https://medium.com/feed/tag/programming",
    "marginalrev": "https://marginalrevolution.com/feed",
    "pg": "http://www.aaronsw.com/2002/feeds/pgessays.rss",
}
PER_FEED = 2
HN = 20
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15"}


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as response:
        return response.read()


def feed_links(xml: bytes) -> list[str]:
    root = ET.fromstring(xml)
    links = []
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "item":
            link = next((c.text for c in element if c.tag.rsplit("}", 1)[-1] == "link" and c.text), None)
            if link:
                links.append(link.strip())
        elif tag == "entry":
            for c in element:
                if c.tag.rsplit("}", 1)[-1] == "link" and c.get("rel", "alternate") == "alternate" and c.get("href"):
                    links.append(c.get("href"))
                    break
    return links


def main() -> None:
    random.seed(20261112)
    chosen = []
    for name, url in FEEDS.items():
        try:
            links = [l for l in feed_links(fetch(url)) if l.startswith("http")]
            picks = random.sample(links[:25], min(PER_FEED, len(links[:25])))
            chosen += [{"source": name, "url": l} for l in picks]
            print(f"{name}: {len(links)} links, picked {len(picks)}")
        except Exception as error:
            print(f"{name}: FAILED {error}")
    try:
        html = fetch("https://news.ycombinator.com/").decode("utf-8", "replace")
        links = re.findall(r'<span class="titleline"><a href="(https?://[^"]+)"', html)
        links = [l for l in links if not re.search(r"github\.com|youtube\.com|\.pdf$|twitter\.com|x\.com/|arxiv\.org", l)]
        chosen += [{"source": "hn", "url": l} for l in links[:HN]]
        print(f"hn: picked {min(HN, len(links))}")
    except Exception as error:
        print(f"hn: FAILED {error}")
    Path(__file__).with_name("sample.json").write_text(json.dumps(chosen, indent=1))
    print(f"total {len(chosen)}")


if __name__ == "__main__":
    main()
