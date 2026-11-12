"""Throwaway: condense each article's marked lines into an outline a judge can read."""

import json
from pathlib import Path

HERE = Path(__file__).parent
BROAD = HERE / "broad"
OUTLINES = HERE / "outlines"
OUTLINES.mkdir(exist_ok=True)


def marks(line: dict) -> str:
    return (
        ("H" if line["h"] else ".")
        + ("R" if line["r"] else ".")
        + ("X" if line["x"] else ".")
        + ("c" if line["caption"] else " ")
    )


def clip(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def outline(result: dict) -> str:
    lines = result["lines"]
    words = lambda key: sum(l["words"] for l in lines if l[key])
    meta = result["meta"]
    out = [
        f"### Article {result['n']:02d} · {result['source']} · {result['url']}",
        f"Readability metadata: title={meta.get('title')!r} byline={meta.get('byline')!r} published={meta.get('published')!r}",
        f"Words read: H={words('h')} R={words('r')} X={words('x')} (of {sum(l['words'] for l in lines)} visible)",
        "",
    ]
    i = 0
    while i < len(lines):
        line = lines[i]
        m = marks(line)
        j = i
        while j + 1 < len(lines) and marks(lines[j + 1]) == m:
            j += 1
        run = lines[i : j + 1]
        if m.startswith("HRX") and len(run) >= 4:
            out.append(f"[{m}] {clip(run[0]['text'], 200)}")
            out.append(f"       (… {len(run) - 2} more lines, {sum(l['words'] for l in run[1:-1])} words, all three read …)")
            out.append(f"[{m}] {clip(run[-1]['text'], 200)}")
        elif m.startswith("...") and len(run) >= 3:
            short = [l for l in run if l["words"] < 3]
            long = [l for l in run if l["words"] >= 3]
            if short:
                sample = " · ".join(clip(l["text"], 40) for l in short[:6])
                out.append(f"[....] ({len(short)} short lines nobody reads: {sample}{' …' if len(short) > 6 else ''})")
            for l in long:
                out.append(f"[....] {clip(l['text'], 160)}")
        else:
            limit = 160 if m.startswith("...") else 260
            for l in run:
                out.append(f"[{m}] {clip(l['text'], limit)}")
        i = j + 1
    return "\n".join(out) + "\n"


def main() -> None:
    sizes = []
    for path in sorted(BROAD.glob("*.json")):
        text = outline(json.loads(path.read_text()))
        (OUTLINES / f"{path.stem}.txt").write_text(text)
        sizes.append((path.stem, len(text)))
    print(f"{len(sizes)} outlines, {sum(s for _, s in sizes) // 1024} KB total, largest {max(s for _, s in sizes) // 1024} KB")


if __name__ == "__main__":
    main()
