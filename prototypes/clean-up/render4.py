"""The fourth listening round: code, read as written since the design session, heard as it is
now and with every settled rule applied (apply.py). Plays nothing. Writes
data/clean-up/listen/manifest4.json and its WAVs.

    uv run python prototypes/clean-up/render4.py      # then open http://127.0.0.1:8766/?round=4
"""

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from apply import all_rules  # noqa: E402
from render import LISTEN, SPEED, VOICE, write_wav  # noqa: E402

DATA = HERE.parents[1] / "data" / "clean-up"

PICKS = [
    ("brickle-12142", 14, "A shell comment and command: the underscored name in quotes."),
    ("brickle-12142", 42, "A table cell holding a variable's name."),
    ("brickle-12142", 61, "A variable set to a web address."),
    ("public-40", 46, "Python settings: names in capitals with underscores."),
    ("public-61", 136, "One of a list of Rust functions."),
    ("public-67", 76, "SQL: a function name with underscores."),
    ("public-73", 256, "C: underscored names, and the citation rule drops the array index [i]."),
    ("public-76", 134, "C: a comparison said in words (i > 0)."),
    ("public-69", 122, "A command with a web address."),
    ("public-69", 110, "A numbered listing: the pause rule puts a pause after each line number."),
]


def main() -> None:
    pages = {p["id"]: p for p in json.loads((DATA / "sentences.json").read_text(encoding="utf-8"))}

    from lector.core.engine import KokoroSynth

    synth = KokoroSynth(VOICE)

    def audio(text: str) -> str:
        name = hashlib.sha1(f"{VOICE}|{SPEED}|{text}".encode()).hexdigest()[:16] + ".wav"
        if not (LISTEN / name).exists():
            write_wav(LISTEN / name, synth.synthesize(text, VOICE, SPEED).audio)
        return name

    items = []
    for page_id, index, what in PICKS:
        page = pages[page_id]
        record = page["sentences"][index]
        cleaned = all_rules(record)
        items.append({
            "key": f"r4/code/{page_id}/{index}", "page": page_id, "url": page["url"], "title": f"{page['title']} — {what}",
            "before": [], "text": record["t"], "after": [], "spans": [],
            "now_audio": audio(record["t"]),
            "variants": [{"name": "rules", "label": "Settled rules applied", "text": cleaned, "audio": audio(cleaned)}],
        })
        print(page_id, index, flush=True)
    group = {
        "name": "code", "title": "Code", "listen_only": False, "reach": {"sentences": 85, "pages": 9},
        "does": "Code has been read as written since the design session. Should the settled rules apply to it too? 85 of the corpus's 205 code sentences would change, on 9 pages, mostly names with underscores. Each item's title says what to listen for.",
        "items": items,
    }
    (LISTEN / "manifest4.json").write_text(json.dumps({"voice": VOICE, "speed": SPEED, "groups": [group]}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
