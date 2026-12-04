"""The header session's review view: a list of the pages, ranked by what is worth looking at,
beside each page as it was captured, with what the page script's copy reads marked on it, the
page's metadata and its fixed and sticky boxes. Clicks correct it; Save writes the page's
verdict to data/corpus/<id>/verdict.json.

    cd prototypes/header
    ../../.venv/bin/python -I serve.py        # then open http://127.0.0.1:8765

It listens on 127.0.0.1 only. Each article loads its own site's style sheets and images,
without cookies; its scripts were removed when it was captured.
"""

import argparse
import html
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
sys.path.insert(0, str(HERE))

import corpus  # noqa: E402
import run  # noqa: E402

REVIEW_JS = HERE / "build" / "review.js"
# Read on every request, so a change to the list shows on a reload.
INDEX = HERE / "index.html"
ROLES = {"section", "headline", "standfirst", "byline", "date", "body"}


def prototype_version() -> str:
    """The commit the prototype's code is at, marked when it has changed since."""
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=HERE, capture_output=True, text=True
    ).stdout.strip()
    changed = subprocess.run(
        ["git", "status", "--porcelain", "--", "."], cwd=HERE, capture_output=True, text=True
    ).stdout.strip()
    return f"{commit}+changes" if changed else commit


def article_page(capture_id: str) -> str:
    capture = corpus.load(corpus.CORPUS / capture_id)
    result = json.loads((run.OUT / f"{capture_id}.json").read_text(encoding="utf-8"))
    verdict = run.verdict_of(capture_id)
    data = {
        "id": capture_id,
        "title": capture.title,
        "url": capture.url,
        "flags": [text for _, _, text in run.flags(result, verdict)],
        "result": {
            key: result[key]
            for key in (
                "stream",
                "noArticle",
                "pieces",
                "unplaced",
                "lines",
                "misses",
                "ruleCounts",
                "metadata",
                "headline",
                "boxes",
                "dialogs",
                "sidebar",
            )
        },
        "verdict": verdict,
    }
    page = capture.html
    # A policy in the page would block the review script, and a refresh would leave the page.
    page = re.sub(
        r"<meta\b[^>]*http-equiv\s*=\s*[\"']?(content-security-policy|refresh)\b[^>]*>",
        "",
        page,
        flags=re.IGNORECASE,
    )
    # Embedded frames (videos, ads) would load whole other pages.
    page = re.sub(r"(<iframe\b[^>]*?)\ssrc\s*=", r"\1 data-lector-src=", page, flags=re.IGNORECASE)
    inject = ""
    base = re.search(r"<base\b[^>]*\bhref\s*=\s*\"([^\"]*)\"", page, flags=re.IGNORECASE)
    if base is not None:
        page = page[: base.start(1)] + html.escape(urljoin(capture.url, base.group(1))) + page[base.end(1) :]
    else:
        inject += f'<base href="{html.escape(capture.url)}">'
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    script = REVIEW_JS.read_text(encoding="utf-8")
    inject += (
        f"<script>window.__reviewData = {payload};\n"
        f'addEventListener("DOMContentLoaded", function () {{\n{script}\n}});</script>'
    )
    head = re.search(r"<head\b[^>]*>", page, flags=re.IGNORECASE)
    if head is None:
        head = re.search(r"<html\b[^>]*>", page, flags=re.IGNORECASE)
    at = 0 if head is None else head.end()
    return page[:at] + inject + page[at:]


def save_verdict(capture_id: str, body: dict[str, Any]) -> None:
    if not isinstance(body.get("article"), bool) or not isinstance(body.get("notes", ""), str):
        raise ValueError("a verdict needs article and notes")
    read = body.get("read")
    if not isinstance(read, list):
        raise ValueError("a verdict needs read")
    items = []
    for item in read:
        if item.get("role") not in ROLES or not isinstance(item.get("text"), str):
            raise ValueError(f"not an item: {item}")
        kept: dict[str, Any] = {"role": item["role"], "text": item["text"]}
        at = item.get("at")
        if at is not None:
            if not (isinstance(at, list) and len(at) == 2 and all(isinstance(n, int) for n in at)):
                raise ValueError(f"not a span: {at}")
            kept["at"] = at
        if item.get("code"):
            kept["code"] = True
        items.append(kept)
    verdict = {
        "id": capture_id,
        "article": body["article"],
        "read": items,
        "notes": body.get("notes", ""),
        "reviewed_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "prototype": prototype_version(),
    }
    path = corpus.CORPUS / capture_id / "verdict.json"
    path.write_text(json.dumps(verdict, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def send(self, status: int, body: str, content_type: str) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def known(self, capture_id: str) -> bool:
        return re.fullmatch(r"[a-z]+-[a-z0-9]+", capture_id) is not None and (run.OUT / f"{capture_id}.json").exists()

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?")[0]
        if path == "/":
            self.send(200, INDEX.read_text(encoding="utf-8"), "text/html")
        elif path == "/api/index":
            self.send(200, json.dumps(run.index(), ensure_ascii=False), "application/json")
        elif path.startswith("/article/") and self.known(path.removeprefix("/article/")):
            self.send(200, article_page(path.removeprefix("/article/")), "text/html")
        else:
            self.send(404, "not found", "text/plain")

    def do_POST(self) -> None:  # noqa: N802
        capture_id = self.path.removeprefix("/api/verdict/")
        if not self.path.startswith("/api/verdict/") or not self.known(capture_id):
            self.send(404, "not found", "text/plain")
            return
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            save_verdict(capture_id, body)
        except (ValueError, TypeError, AttributeError) as error:
            self.send(400, str(error), "text/plain")
            return
        self.send(200, "saved", "text/plain")

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        if not self.path.startswith("/api/index"):
            sys.stderr.write(f"{self.command} {self.path} {args[1] if len(args) > 1 else ''}\n")


def make_server(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="The header session's review view.")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = make_server(args.port)
    print(f"Open http://127.0.0.1:{args.port} in Safari. Ctrl-C stops it.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
