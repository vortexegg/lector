"""The header session's harness. Replays every capture offline in WebKit, runs the page script's
copy (./page) on it, and writes what it finds to data/header/<id>.json, which the review view
(serve.py) shows. The flags rank the pages worth looking at first.

    cd prototypes/header && npm run build            # run.py doesn't build: rebuild after a .ts edit
    ../../.venv/bin/python -I run.py                 # every capture
    ../../.venv/bin/python -I run.py public-00       # some
    ../../.venv/bin/python -I run.py --parity        # the copy reads exactly as page/ does
    ../../.venv/bin/python -I run.py --verify        # the review pages rebuild the same text (slow)
"""

import argparse
import difflib
import json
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

OUT = ROOT / "data" / "header"
DEBUG_JS = HERE / "build" / "debug.js"
COPY_JS = HERE / "build" / "page.js"
REAL_JS = ROOT / "src" / "lector" / "safari" / "page_script.js"


def run_one(page: Any, capture: corpus.Capture, script: str) -> dict[str, Any]:
    corpus.replay(page, capture.url, capture.html)
    page.evaluate("script => { (0, eval)(script); }", script)
    result = json.loads(page.evaluate("() => JSON.stringify(window.__header.run())"))
    if "error" in result:
        raise RuntimeError(result["error"])
    result.update(
        id=capture.id,
        source=capture.source,
        url=capture.url,
        title=capture.title,
        differs_at=capture.differs_at,
        settled=capture.settled,
    )
    return result


def verdict_of(capture_id: str) -> dict[str, Any] | None:
    path = corpus.CORPUS / capture_id / "verdict.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def disagreement(result: dict[str, Any], verdict: dict[str, Any]) -> int:
    """How many items the copy reads differently from the verdict: 0 when they agree."""
    if not verdict["article"]:
        return 0 if result["noArticle"] is not None else 1
    ours = [(i["role"], i["text"]) for i in result["read"]]
    theirs = [(i["role"], i["text"]) for i in verdict["read"]]
    differing = 0
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(a=ours, b=theirs, autojunk=False).get_opcodes():
        if op != "equal":
            differing += max(a2 - a1, b2 - b1)
    return differing


def flags(result: dict[str, Any], verdict: dict[str, Any] | None) -> list[tuple[int, str, str]]:
    """What makes a page worth looking at first: a weight, a short key to count by, and the text."""
    out: list[tuple[int, str, str]] = []
    if verdict is not None:
        differing = disagreement(result, verdict)
        if differing:
            out.append((10, "verdict", f"disagrees with its verdict in {differing} items"))
    if result["rangeMismatches"]:
        out.append((10, "harness", f"harness: {result['rangeMismatches']} ranges don't hold their text"))
    unplaced = [i["role"] for i in result["unplaced"] if i["role"] in ("byline", "date")]
    if unplaced:
        out.append((6, "unplaced", f"{' and '.join(unplaced)} read with nothing to highlight"))
    missed = [
        (c["value"][:10] if c["kind"] == "date" else c["value"][:28])
        for c in result["metadata"]["claims"]
        if c["kind"] in ("author", "date") and c["line"] is not None and c["readAs"] is None
    ]
    if missed:
        out.append((8, "not-read", f"on the page, from the metadata, not read: {'; '.join(missed[:3])}"))
    if result["noArticle"] is not None:
        out.append((5, "no-article", f"no article: {result['noArticle']}"))
    headline = result["headline"]
    if result["noArticle"] is None and not any(i["role"] == "headline" and "at" in i for i in result["read"]):
        out.append((3, "no-headline", "no headline found on the page"))
    elif result["noArticle"] is not None:
        pass
    elif headline["isSiteName"]:
        out.append((5, "site-name", "the headline is the site's name"))
    elif not headline["agreesWithTitle"]:
        out.append((3, "headline-differs", "the headline differs from the metadata's title"))
    in_boxes = sum(b["readWords"] for b in result["boxes"]) + sum(d["readWords"] for d in result["dialogs"])
    if in_boxes:
        out.append((4, "in-box", f"{in_boxes} words read inside a fixed or sticky box or a dialog"))
    if result["sidebar"]["outsideWords"] >= 40:
        out.append((4, "sidebar", f"{result['sidebar']['outsideWords']} words read outside the box holding most of the body"))
    words = result["words"]
    if words["visible"]:
        share = words["read"] / words["visible"]
        if share > 0.8 or share < 0.15:
            out.append((2, "share", f"reads {share:.0%} of the page's words"))
    if result["differs_at"]:
        out.append((1, "html-differs", f"its HTML reads back differently from {result['differs_at']}"))
    return sorted(out, key=lambda f: -f[0])


def index() -> list[dict[str, Any]]:
    """Every capture the harness has run on, with its flags and verdict state."""
    rows = []
    for path in sorted(OUT.glob("*.json")):
        if path.name == "verify.json":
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
                "url": result["url"],
                "score": sum(w for w, _, _ in found),
                "flags": [text for _, _, text in found],
                "keys": [key for _, key, _ in found],
                "verdict": state,
            }
        )
    return rows


def extract(ids: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    script = DEBUG_JS.read_text(encoding="utf-8")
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
            totals["range mismatches"] += result["rangeMismatches"]
    print(f"{dict(totals)} in {time.perf_counter() - started:.0f} s")
    report()


def report() -> None:
    """The count for each flag, and the flagged pages, most flagged first, by review link."""
    rows = index()
    counts: Counter[str] = Counter()
    for row in rows:
        counts.update(row["keys"])
    print("flags:", ", ".join(f"{key} {n}" for key, n in counts.most_common()))
    for source in ("safari", "public", "brickle"):
        flagged = sorted(
            (r for r in rows if r["source"] == source and r["score"] > 0 and r["verdict"] != "agrees"),
            key=lambda r: -r["score"],
        )
        print(f"\n{source}: {len(flagged)} flagged of {sum(r['source'] == source for r in rows)}")
        for r in flagged[: 25 if source == "public" else 12]:
            print(f"  {r['score']:3d}  http://127.0.0.1:8765/#{r['id']}  {r['title'][:50]}  [{'; '.join(r['flags'][:2])}]")


def sentences_of(page: Any, capture: corpus.Capture, script: str) -> Any:
    corpus.replay(page, capture.url, capture.html)
    page.evaluate("script => (0, eval)(script)", script)
    answer = page.evaluate("() => window.__lector.init({ token: 'parity' })")
    return json.loads(answer) if isinstance(answer, str) else answer


def parity(ids: list[str]) -> None:
    """The copy must read exactly as the real page script does on every capture, before any
    rule changes: the sentences `init` answers are compared one for one."""
    real, copy = REAL_JS.read_text(encoding="utf-8"), COPY_JS.read_text(encoding="utf-8")
    differ: list[str] = []
    checked = 0
    with sync_playwright() as p:
        browser = p.webkit.launch()
        for directory in corpus.captures():
            if ids and directory.name not in ids:
                continue
            capture = corpus.load(directory)
            answers = []
            for script in (real, copy):
                context = browser.new_context()
                try:
                    answers.append(sentences_of(context.new_page(), capture, script))
                finally:
                    context.close()
            checked += 1
            if answers[0] != answers[1]:
                differ.append(capture.id)
                print(f"{capture.id}: DIFFERS ({len(answers[0]['sentences'])} vs {len(answers[1]['sentences'])} sentences)", flush=True)
        browser.close()
    print(f"{checked} checked; the copy differs from page/ on {len(differ)}: {differ}")


def verify(ids: list[str]) -> None:
    import serve

    server = serve.make_server(0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    report_: dict[str, Any] = {}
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
            report_[capture_id] = checked
            hidden = len(checked.get("hiddenLines", []))
            print(
                f"{capture_id}: "
                + (checked["error"] if "error" in checked else f"stream {'same' if checked['streamOk'] else 'DIFFERS'}, {hidden} of {checked['lines']} lines hidden by the site's styles"),
                flush=True,
            )
        browser.close()
    server.shutdown()
    (OUT / "verify.json").write_text(json.dumps(report_), encoding="utf-8")
    errors = [k for k, v in report_.items() if "error" in v]
    differ = [k for k, v in report_.items() if not v.get("streamOk", True)]
    print(f"{len(report_)} checked; errors {errors}; stream differs {differ}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ids", nargs="*")
    parser.add_argument("--parity", action="store_true", help="check the copy reads as page/ does")
    parser.add_argument("--verify", action="store_true", help="check the review pages instead of extracting")
    parser.add_argument("--report", action="store_true", help="print the flag counts and flagged pages")
    args = parser.parse_args()
    if args.parity:
        parity(args.ids)
    elif args.verify:
        verify(args.ids)
    elif args.report:
        report()
    else:
        extract(args.ids)


if __name__ == "__main__":
    main()
