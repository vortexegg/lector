"""Runs Kokoro's text front end (misaki) over every non-code sentence and keeps what each word
becomes in phonemes, so a misreading can be found by searching rather than by ear. Plays
nothing. Writes data/clean-up/g2p.json: {page id: [[sentence index, [[text, phonemes], ...]]]}.

    uv run python prototypes/clean-up/g2p.py
"""

import json
import os
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
from kokoro import KPipeline  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "clean-up"


def main() -> None:
    pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", model=False)
    pages = json.loads((DATA / "sentences.json").read_text(encoding="utf-8"))
    out: dict[str, list[object]] = {}
    for page in pages:
        rows = []
        for i, sentence in enumerate(page["sentences"]):
            if sentence.get("code"):
                continue
            _, tokens = pipeline.g2p(" ".join(sentence["t"].split()))
            rows.append([i, [[t.text, t.phonemes or ""] for t in tokens if t.text.strip()]])
        out[page["id"]] = rows
        print(page["id"], len(rows), flush=True)
    (DATA / "g2p.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
