"""Runs the hybrid extractor over the captures, offline in WebKit, and writes what it reads to
data/extraction/<id>.json. With --verify it then opens each article's review page, with the
site's own styles loading, and checks the harness: the page rebuilds the same text stream, and
the lines the offline run saw as visible are still visible.

    cd prototypes/extraction && npm run build
    ../../.venv/bin/python -I run.py                 # every capture
    ../../.venv/bin/python -I run.py brickle-12142   # some
    ../../.venv/bin/python -I run.py --verify
"""

import argparse
import difflib
import json
import re
import sys
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(HERE))

import corpus  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

OUT = ROOT / "data" / "extraction"
EXTRACT_JS = HERE / "build" / "extract.js"


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def phase1_overlap(result: dict[str, Any], phase1: list[dict[str, Any]]) -> tuple[float, float]:
    """How much of what the first phase's extractor read this one reads too, and the other way
    round, by sentence."""
    ours = [s["text"] for s in result["sentences"]]
    theirs = [collapse(s["t"]) for s in phase1]
    ours_joined = " ".join(collapse(t) for t in ours)
    theirs_joined = " ".join(theirs)
    a = sum(t in ours_joined for t in theirs) / len(theirs) if theirs else 1.0
    b = sum(collapse(t) in theirs_joined for t in ours) / len(ours) if ours else 1.0
    return a, b


def run_one(page: Any, capture: corpus.Capture, script: str) -> dict[str, Any]:
    corpus.replay(page, capture.url, capture.html)
    page.evaluate("script => { (0, eval)(script); }", script)
    result = json.loads(page.evaluate("() => JSON.stringify(window.__extract.run())"))
    theirs_read, ours_found = phase1_overlap(result, capture.sentences)
    result.update(
        id=capture.id,
        source=capture.source,
        url=capture.url,
        title=capture.title,
        differs_at=capture.differs_at,
        phase1={"sentences": len(capture.sentences), "theirs_read": theirs_read, "ours_found": ours_found},
    )
    return result


def verdict_of(capture_id: str) -> dict[str, Any] | None:
    path = corpus.CORPUS / capture_id / "verdict.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def disagreement(result: dict[str, Any], verdict: dict[str, Any]) -> int:
    """How many items the prototype reads differently from the verdict: 0 when they agree."""
    if not verdict["article"]:
        return 0 if result["noArticle"] is not None else 1
    if result["noArticle"] is not None:
        return max(1, len(verdict["read"]))
    ours = [(i["role"], i["text"]) for i in result["read"]]
    theirs = [(i["role"], i["text"]) for i in verdict["read"]]
    differing = 0
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(a=ours, b=theirs, autojunk=False).get_opcodes():
        if op != "equal":
            differing += max(a2 - a1, b2 - b1)
    return differing


def flags(result: dict[str, Any], verdict: dict[str, Any] | None) -> list[tuple[int, str]]:
    """What makes an article worth looking at first, each with a weight."""
    out: list[tuple[int, str]] = []
    if verdict is not None:
        differing = disagreement(result, verdict)
        if differing:
            out.append((10, f"disagrees with its verdict in {differing} items"))
    if result["rangeMismatches"]:
        out.append((10, f"harness: {result['rangeMismatches']} ranges don't hold their text"))
    if result["noArticle"] is not None:
        out.append((5, f"no article: {result['noArticle']}"))
    if result["misses"]:
        out.append((3, f"{len(result['misses'])} Readability blocks not found on the page"))
    roles = {i["role"] for i in result["read"] if "at" in i}
    if result["noArticle"] is None and "headline" not in roles:
        out.append((3, "headline not found on the page"))
    words = result["words"]
    if result["noArticle"] is None and words["visible"]:
        share = words["read"] / words["visible"]
        if share > 0.8 or share < 0.15:
            out.append((2, f"reads {share:.0%} of the page's words"))
        if words["body"] < 150:
            out.append((2, f"short body: {words['body']} words"))
    phase1 = result["phase1"]
    if phase1["sentences"] and (phase1["theirs_read"] < 0.7 or phase1["ours_found"] < 0.7):
        out.append(
            (
                2,
                f"the first phase read differently ({phase1['theirs_read']:.0%} of its sentences"
                f" read here, {phase1['ours_found']:.0%} of these read there)",
            )
        )
    if phase1["sentences"] == 0:
        out.append((1, "the first phase read nothing"))
    hidden = sum(1 for p in result["pieces"] if p.get("hidden"))
    spans = sum(1 for p in result["pieces"] if p.get("spansHidden") and not p.get("hidden"))
    if hidden:
        out.append((1, f"{hidden} pieces found only in hidden text"))
    if spans:
        out.append((1, f"{spans} pieces span hidden text"))
    if result["differs_at"]:
        out.append((1, f"its HTML reads back differently from {result['differs_at']}"))
    skipped = sum(result["ruleCounts"].values())
    if skipped:
        rules = ", ".join(f"{k} {v}" for k, v in sorted(result["ruleCounts"].items()))
        out.append((1, f"skipped by rules: {rules}"))
    unplaced = [i["role"] for i in result["unplaced"]]
    if unplaced:
        out.append((1, f"read without a highlight: {', '.join(unplaced)}"))
    return sorted(out, key=lambda f: -f[0])


def index() -> list[dict[str, Any]]:
    """Every article the prototype has run on, with its flags and verdict state."""
    rows = []
    for path in sorted(OUT.glob("*.json")):
        if path.name in ("verify.json",):
            continue
        result = json.loads(path.read_text(encoding="utf-8"))
        verdict = verdict_of(result["id"])
        found = flags(result, verdict)
        state = "none" if verdict is None else ("agrees" if disagreement(result, verdict) == 0 else "disagrees")
        rows.append(
            {
                "id": result["id"],
                "source": result["source"],
                "title": result["title"],
                "score": sum(w for w, _ in found if w < 10) + (100 if state == "disagrees" else 0),
                "flags": [text for _, text in found],
                "verdict": state,
                "words": result["words"]["read"],
                "noArticle": result["noArticle"],
            }
        )
    return rows


def extract(ids: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    script = EXTRACT_JS.read_text(encoding="utf-8")
    directories = [d for d in corpus.captures() if not ids or d.name in ids]
    started = time.perf_counter()
    totals: Counter[str] = Counter()
    with sync_playwright() as p:
        browser = p.webkit.launch()
        for directory in directories:
            capture = corpus.load(directory)
            context = browser.new_context()
            page = context.new_page()
            try:
                result = run_one(page, capture, script)
            except Exception as error:
                print(f"{capture.id}: failed: {error}", flush=True)
                totals["failed"] += 1
                continue
            finally:
                context.close()
            (OUT / f"{capture.id}.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
            totals["run"] += 1
            totals["no article"] += result["noArticle"] is not None
            totals["with misses"] += bool(result["misses"])
            totals["range mismatches"] += result["rangeMismatches"]
            print(
                f"{capture.id}: {result['words']['read']} words read,"
                f" {len(result['misses'])} misses, {result['ms']} ms"
                + (f", no article ({result['noArticle']})" if result["noArticle"] else ""),
                flush=True,
            )
        browser.close()
    print(f"{dict(totals)} in {time.perf_counter() - started:.0f} s")


def verify(ids: list[str]) -> None:
    import serve

    server = serve.make_server(0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    report = {}
    with sync_playwright() as p:
        browser = p.webkit.launch()
        for path in sorted(OUT.glob("*.json")):
            capture_id = path.stem
            if capture_id == "verify" or (ids and capture_id not in ids):
                continue
            context = browser.new_context()
            page = context.new_page()
            # Every request but the review server's is let through: the site's styles load.
            try:
                try:
                    page.goto(f"http://127.0.0.1:{port}/article/{capture_id}", wait_until="load", timeout=30000)
                except Exception:
                    page.wait_for_load_state("domcontentloaded")
                page.wait_for_function("() => window.__review !== undefined", timeout=10000)
                checked = page.evaluate("() => window.__review.verify()")
            except Exception as error:
                checked = {"error": str(error).splitlines()[0]}
            finally:
                context.close()
            report[capture_id] = checked
            hidden = len(checked.get("hiddenLines", []))
            print(
                f"{capture_id}: "
                + (checked["error"] if "error" in checked else f"stream {'same' if checked['streamOk'] else 'DIFFERS'}, {hidden} of {checked['lines']} lines hidden by the site's styles"),
                flush=True,
            )
        browser.close()
    server.shutdown()
    (OUT / "verify.json").write_text(json.dumps(report), encoding="utf-8")
    errors = [k for k, v in report.items() if "error" in v]
    differ = [k for k, v in report.items() if not v.get("streamOk", True)]
    hidden = {k: len(v["hiddenLines"]) for k, v in report.items() if v.get("hiddenLines")}
    print(f"{len(report)} checked; errors {errors}; stream differs {differ}; lines hidden {hidden}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--verify", action="store_true", help="check the review pages instead of extracting")
    args = parser.parse_args()
    if args.verify:
        verify(args.ids)
    else:
        extract(args.ids)


if __name__ == "__main__":
    main()
