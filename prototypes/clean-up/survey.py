"""Counts, for each kind of text clean-up might touch, how many sentences hold one and on how
many pages, from data/clean-up/sentences.json (collect.py). Code sentences are counted apart.

    uv run python prototypes/clean-up/survey.py [--examples N] [--kind NAME]
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SENTENCES = ROOT / "data" / "clean-up" / "sentences.json"

TLD = r"(?:com|org|net|io|ai|dev|co|uk|gov|edu|app|me|info|ly|so|xyz|us|de|fr|ca|au|nz)"
ABBREVIATIONS = (
    r"e\.g|i\.e|etc|vs|cf|approx|ca|Dr|Mr|Mrs|Ms|St|No|Nos|Fig|Figs|Jr|Sr|Prof|Gen|Gov|Sen|Rep|"
    r"Lt|Col|Capt|Sgt|Inc|Ltd|Co|Corp|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|"
    r"Mon|Tue|Wed|Thu|Fri|Sat|Sun|vol|pp|p|ed|eds|al|U\.S|U\.K|U\.N|a\.m|p\.m|Ph\.D|Mt|Ave|Rd"
)

# Each kind is a pattern over a sentence's text; a match is one occurrence.
KINDS: dict[str, str] = {
    "citation bracket": r"\[(?:\d+[a-z]?(?:\s*[,–-]\s*\d+[a-z]?)*|citation needed|note \d+|[a-z])\]",
    "footnote after punctuation": r"(?<=[a-z.,;:!?)”’\"])\d{1,3}(?=\s|$)",
    "url with scheme": r"https?://\S+",
    "url www": r"\bwww\.\S+",
    "bare domain": rf"\b(?<!@)[a-z0-9-]+(?:\.[a-z0-9-]+)*\.{TLD}\b(?:/\S*)?",
    "email": r"\b[\w.+-]+@[\w-]+\.[\w.]+\b",
    "run-together": r"[a-z0-9][A-Z][a-z]",
    "year": r"\b(?:1[5-9]\d\d|20\d\d)s?\b",
    "decade 's": r"’\d\ds\b|'\d\ds\b",
    "decimal": r"\b\d+\.\d+\b",
    "thousands": r"\b\d{1,3}(?:,\d{3})+\b",
    "percent": r"\d%|\bper ?cent\b",
    "currency": r"[$£€¥]\s?\d",
    "number range": r"\b\d+\s?[–-]\s?\d+\b",
    "ordinal": r"\b\d+(?:st|nd|rd|th)\b",
    "time": r"\b\d{1,2}:\d\d\b",
    "fraction or ratio": r"\b\d+/\d+\b|[½¼¾⅓⅔]",
    "version": r"\bv?\d+\.\d+\.\d+\b|\bv\d+\b",
    "number+unit": r"\b\d+(?:\.\d+)?(?:km|kg|mm|cm|m|g|GB|MB|KB|TB|ms|s|x|k|K|M|B|bn|mph|kph|Hz|kHz|GHz|W|kW|V)\b",
    "multiplier ×/x": r"\b\d+(?:\.\d+)?\s?[x×]\b|×",
    "abbreviation": rf"\b(?:{ABBREVIATIONS})\.",
    "acronym": r"\b[A-Z]{2,}s?\b",
    "ampersand": r"&",
    "slash between words": r"\b[A-Za-z]+/[A-Za-z]+\b",
    "arrow or math symbol": r"[→←↑↓⇒≈≠≤≥±∞√∑∫]",
    "hash or at": r"(?<!\w)[#@]\w+",
    "degree": r"°",
    "emoji": r"[\U0001F300-\U0001FAFF☀-➿]",
    "parenthetical": r"\([^)]*\)",
    "all-caps words": r"\b[A-Z]{3,}(?:\s+[A-Z]{3,}){2,}\b",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--examples", type=int, default=0)
    parser.add_argument("--kind")
    args = parser.parse_args()
    pages = json.loads(SENTENCES.read_text(encoding="utf-8"))
    rows = []
    for kind, pattern in KINDS.items():
        if args.kind and kind != args.kind:
            continue
        regex = re.compile(pattern)
        sentences, on_pages, matches, examples = 0, set(), Counter(), []
        code = 0
        for page in pages:
            for s in page["sentences"]:
                found = regex.findall(s["t"])
                if not found:
                    continue
                if s.get("code"):
                    code += 1
                    continue
                sentences += 1
                on_pages.add(page["id"])
                matches.update(found)
                if len(examples) < args.examples:
                    examples.append((page["id"], s["t"]))
        rows.append((kind, sentences, len(on_pages), len(matches), code, matches.most_common(6)))
        for page_id, text in examples:
            print(f"  [{kind}] {page_id}: {text[:160]}")
    print(f"{'kind':28} {'sentences':>9} {'pages':>5} {'distinct':>8} {'in code':>7}  commonest")
    for kind, sentences, on_pages, distinct, code, common in rows:
        shown = ", ".join(f"{m}×{n}" for m, n in common)
        print(f"{kind:28} {sentences:9} {on_pages:5} {distinct:8} {code:7}  {shown[:90]}")
    total = sum(len(p["sentences"]) for p in pages)
    code = sum(1 for p in pages for s in p["sentences"] if s.get("code"))
    tables = [s for p in pages for s in p["sentences"] if s.get("table")]
    headed = [s for s in tables if s.get("heading")]
    sups = [s for p in pages for s in p["sentences"] if s.get("sup")]
    print(f"\n{total} sentences, {code} in code; {len(tables)} in table cells, {len(headed)} under a column heading")
    print(f"{len(sups)} sentences hold <sup>, on {len({p['id'] for p in pages for s in p['sentences'] if s.get('sup')})} pages")


if __name__ == "__main__":
    main()
