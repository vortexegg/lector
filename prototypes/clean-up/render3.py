"""The third listening round: figures standing alone (public-66's stat tiles, heard as a run),
comparison signs in prose, and numbers with K, M or B after them. Every variant, the first
included, has the rules the earlier rounds settled already applied, so only the question at
hand differs. Plays nothing. Writes data/clean-up/listen/manifest3.json and its WAVs.

    uv run python prototypes/clean-up/render3.py      # then open http://127.0.0.1:8766/?round=3
"""

import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from render import LISTEN, SPEED, VOICE, write_wav  # noqa: E402

DATA = HERE.parents[1] / "data" / "clean-up"
GAP_S = 0.12


def settled(s: dict) -> str:
    """The sentence with the settled rules that touch these pages applied: footnote markers
    dropped, a pause where two boxes meet, and a tilde before a number dropped."""
    text = s["t"]
    edits = [(a, b - a, "") for a, b in s.get("marks", [])]
    for at in s.get("joins", []):
        drop_cap = text[at - 1].isalpha() and (at == 1 or text[at - 2] == " ")
        if not drop_cap and text[at - 1] not in ",;:.!?" and not any(a <= at < a + n for a, n, _ in edits):
            edits.append((at, 0, ", "))
    for at, length, insert in sorted(edits, reverse=True):
        text = text[:at] + insert + text[at + length :]
    text = re.sub(r"(?<=\w)~(?=\d)", " ", re.sub(r"(?<!\w)~\s?(?=\d)", "", text))
    return " ".join(text.split())


SIGNS = {">=": "greater than or equal to", "<=": "less than or equal to", "≥": "greater than or equal to", "≤": "less than or equal to", ">": "greater than", "<": "less than"}
SIGN = r"(?<![\w<>=-])(>=|<=|≥|≤|>|<)\s?(?=[$£€]?\d)"


def signs_said(text: str) -> str:
    return re.sub(SIGN, lambda m: SIGNS[m.group(1)] + " ", text)


def signs_dropped(text: str) -> str:
    return re.sub(SIGN, "", text)


SUFFIX_X = r"(?<![\w.])(\d+(?:\.\d+)?)\s?[×x](?![a-wyz\d])"


def times(text: str) -> str:
    return re.sub(SUFFIX_X, lambda m: f"{m.group(1)} {'time' if m.group(1) == '1' else 'times'}", text)


SCALE = {"k": "thousand", "m": "million", "b": "billion", "bn": "billion"}
SCALED = r"(?<![\w.-])([$£€]?)(\d[\d.,]*)(?:\s?[–-]\s?(\d[\d.,]*))?\s?(bn|[kKmMbB])\b(?!-)"


def scale_words(text: str) -> str:
    def say(m: re.Match[str]) -> str:
        sign, number, upper, scale = m.groups()
        span = f"{number} to {upper}" if upper else number
        return f"{sign}{span} {SCALE[scale.lower()]}"

    return re.sub(SCALED, say, text)


def scale_words_per_year(text: str) -> str:
    return re.sub(r"/yr\b", " a year", scale_words(text))


def main() -> None:
    pages = {p["id"]: p for p in json.loads((DATA / "sentences.json").read_text(encoding="utf-8"))}

    from lector.core.engine import KokoroSynth

    synth = KokoroSynth(VOICE)
    made: dict[str, np.ndarray] = {}

    def passage(texts: list[str]) -> str:
        name = hashlib.sha1(f"{VOICE}|{SPEED}|".encode() + "\x00".join(texts).encode()).hexdigest()[:16] + ".wav"
        if not (LISTEN / name).exists():
            gap = np.zeros(round(GAP_S * 24_000), np.float32)
            parts = []
            for text in texts:
                if text not in made:
                    made[text] = synth.synthesize(text, VOICE, SPEED).audio if text.strip() else np.zeros(0, np.float32)
                parts += [made[text], gap]
            write_wav(LISTEN / name, np.concatenate(parts))
        return name

    def entry(key: str, page_id: str, first: int, last: int, target: list[int], variants: list[tuple[str, str, object]], pattern: str) -> dict:
        """Sentences first..last of a page, the ones in `target` changed by each variant."""
        page = pages[page_id]
        records = page["sentences"][first : last + 1]
        base = [settled(s) for s in records]
        before = base[: target[0] - first]
        after = base[target[-1] - first + 1 :]
        middle = base[target[0] - first : target[-1] - first + 1]
        joined = " · ".join(middle)
        out = {
            "key": key, "page": page_id, "url": page["url"], "title": page["title"],
            "before": before, "text": joined, "after": after,
            "spans": [[m.start(), m.end()] for m in re.finditer(pattern, joined)],
            "now_audio": passage(base), "variants": [],
        }
        for name, label, change in variants:
            changed = [change(t) for t in middle]  # type: ignore[operator]
            out["variants"].append({"name": name, "label": label, "text": " · ".join(changed), "audio": passage(before + changed + after)})
        return out

    groups = []

    # public-66's tiles: a figure, then its label as a sentence of its own.
    tiles = [
        ("Financial highlights", 6, 18, list(range(7, 17))),
        ("Customer results", 28, 35, list(range(30, 35))),
        ("More customer results", 37, 46, list(range(39, 46))),
    ]
    items = []
    for label, first, last, target in tiles:
        items.append(entry(f"r3/tiles/public-66/{first}", "public-66", first, last, target, [
            ("dropped", "Sign dropped", signs_dropped),
            ("said", "Sign said", signs_said),
            ("said-times", "Sign said, x as times", lambda t: times(signs_said(t))),
            ("times", "x as times only", times),
        ], SIGN + r"|" + SUFFIX_X))
    groups.append({"name": "tiles", "title": "Figures standing alone", "does": "public-66's stat tiles, each heard as a run: a figure, then its label. Every version, the first too, already has the settled rules (no footnote numbers, a pause where a figure meets its label). The money in them ($17.0B, $100K) is this round's third group, so it reads as it does now. Kokoro says nothing for > now, and >11,900 comes out as eleven, nine hundred.", "items": items})

    # Comparison signs in prose.
    prose = [("brickle-14127", 26), ("brickle-14127", 945), ("brickle-3987", 83), ("brickle-4332", 87), ("public-38", 211), ("public-38", 633), ("public-38", 1273)]
    items = []
    for page_id, i in prose:
        items.append(entry(f"r3/signs/{page_id}/{i}", page_id, max(0, i - 1), i + 1, [i], [
            ("said", "Sign said", signs_said),
            ("dropped", "Sign dropped", signs_dropped),
        ], SIGN))
    groups.append({"name": "signs", "title": "Comparison signs in prose", "does": "Says > as greater than, < as less than, and >= or ≥ as greater than or equal to (Kokoro says greater or equal now), or drops the sign. Kokoro says nothing for > and < now, and a sign stuck to a number can break it: <1.2 comes out as one two.", "items": items})

    # Numbers with K, M or B after them.
    scaled = [("public-00", 7), ("public-00", 36), ("public-03", 12), ("public-38", 940), ("public-38", 954), ("public-39", 1061), ("public-53", 118),
              ("public-38", 495), ("public-39", 98), ("public-39", 387), ("public-69", 11), ("brickle-1835", 5),
              ("public-31", 7), ("public-43", 10), ("public-38", 1380), ("public-39", 993)]
    items = []
    for page_id, i in scaled:
        items.append(entry(f"r3/scale/{page_id}/{i}", page_id, max(0, i - 1), i + 1, [i], [
            ("words", "K, M, B as words", scale_words),
            ("words-yr", "As words, /yr as a year", scale_words_per_year),
        ], SCALED))
    groups.append({"name": "scale", "title": "Numbers with K, M or B", "does": "Says K as thousand, M as million and B or bn as billion: $100K as a hundred thousand dollars, 870m shares as 870 million shares, 30k words as 30 thousand words. Kokoro says $100K as one hundred dollars K, and $5.2M as five dollars and two cents M, now. The last four (4K video, Qwen 27B, 640K of memory, 100M km²) are here to show what a rule this broad would also change. The second version also says /yr as a year.", "items": items})

    for group in groups:
        print(f"{group['name']}: {len(group['items'])} to hear")
    (LISTEN / "manifest3.json").write_text(json.dumps({"voice": VOICE, "speed": SPEED, "groups": [{**g, "listen_only": False, "reach": None} for g in groups]}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
