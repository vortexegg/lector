"""Picks real corpus sentences for each candidate rule and renders them with the app's own
KokoroSynth, as Kokoro says them now and as the rule would clean them. Plays nothing. Writes
data/clean-up/listen/manifest.json and a WAV per distinct text.

    uv run python prototypes/clean-up/render.py [--per-rule 6]
"""

import argparse
import hashlib
import json
import re
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from clean import RULES, Rule  # noqa: E402

ROOT = HERE.parents[1]
DATA = ROOT / "data" / "clean-up"
LISTEN = DATA / "listen"
VOICE, SPEED = "af_heart", 1.0
SHORT = 260


def spans(rule: Rule, s: dict, cleaned: str | None) -> list[list[int]]:
    """What the rule is about in the sentence, as [start, end] offsets, for the page to mark."""
    if rule.name == "footnotes":
        return s["marks"]
    if rule.name == "joins":
        return [[max(0, at - 1), min(len(s["t"]), at + 1)] for at in s["joins"]]
    if rule.name == "table-heading":
        return []
    assert rule.finds is not None
    return [[m.start(), m.end()] for m in re.finditer(rule.finds, s["t"])]


def candidates(rule: Rule, pages: list[dict]) -> list[tuple[dict, dict, str | None]]:
    out = []
    for page in pages:
        for s in page["sentences"]:
            if s.get("code"):
                continue
            cleaned = rule.apply(s)
            if rule.listen_only:
                assert rule.finds is not None
                if not re.search(rule.finds, s["t"]):
                    continue
            elif cleaned is None or cleaned == s["t"]:
                continue
            out.append((page, s, cleaned))
    return out


def pick(found: list[tuple[dict, dict, str | None]], rule: Rule, n: int) -> list[tuple[dict, dict, str | None]]:
    """Up to n, spread over as many pages as possible, the owner's first, short ones first."""
    if rule.name == "acronyms":
        # One sentence for each of the commonest acronyms.
        assert rule.finds is not None
        by_word: dict[str, list] = {}
        for item in found:
            for word in set(re.findall(rule.finds, item[1]["t"])):
                by_word.setdefault(word, []).append(item)
        common = sorted(by_word, key=lambda w: -len({i[0]["id"] for i in by_word[w]}))[: n * 3]
        chosen = []
        for word in common:
            item = min(by_word[word], key=lambda i: len(i[1]["t"]))
            if item not in chosen:
                chosen.append(item)
        return chosen
    ordered = sorted(found, key=lambda i: (not i[0]["id"].startswith("brickle"), len(i[1]["t"]) > SHORT))
    chosen, pages_used = [], set()
    for round_ in range(n):
        for item in ordered:
            if len(chosen) >= n:
                return chosen
            if item in chosen or (item[0]["id"] in pages_used and round_ == 0):
                continue
            if round_ == 0:
                pages_used.add(item[0]["id"])
                chosen.append(item)
            elif sum(1 for c in chosen if c[0]["id"] == item[0]["id"]) <= round_:
                chosen.append(item)
    return chosen


def write_wav(path: Path, audio: np.ndarray) -> None:
    samples = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(24_000)
        out.writeframes(samples.tobytes())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-rule", type=int, default=6)
    args = parser.parse_args()
    pages = json.loads((DATA / "sentences.json").read_text(encoding="utf-8"))
    LISTEN.mkdir(parents=True, exist_ok=True)

    from lector.core.engine import KokoroSynth

    synth = KokoroSynth(VOICE)

    def audio(text: str) -> str:
        name = hashlib.sha1(f"{VOICE}|{SPEED}|{text}".encode()).hexdigest()[:16] + ".wav"
        if not (LISTEN / name).exists():
            write_wav(LISTEN / name, synth.synthesize(text, VOICE, SPEED).audio)
        return name

    groups = []
    for rule in RULES:
        found = candidates(rule, pages)
        items = []
        for page, s, cleaned in pick(found, rule, args.per_rule):
            index = page["sentences"].index(s)
            items.append(
                {
                    "key": f"{rule.name}/{page['id']}/{index}",
                    "page": page["id"],
                    "url": page["url"],
                    "title": page["title"],
                    "text": s["t"],
                    "spans": spans(rule, s, cleaned),
                    "cleaned": None if rule.listen_only else cleaned,
                    "now_audio": audio(s["t"]),
                    "cleaned_audio": None if rule.listen_only or cleaned is None else audio(cleaned),
                }
            )
        reach = {"sentences": len(found), "pages": len({p["id"] for p, _, _ in found})}
        groups.append({"name": rule.name, "title": rule.title, "does": rule.does, "listen_only": rule.listen_only, "reach": reach, "items": items})
        print(f"{rule.name}: {reach['sentences']} sentences on {reach['pages']} pages, {len(items)} to hear", flush=True)
    (LISTEN / "manifest.json").write_text(json.dumps({"voice": VOICE, "speed": SPEED, "groups": groups}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
