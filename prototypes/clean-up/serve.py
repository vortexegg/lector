"""The listening page: real corpus sentences for each candidate clean-up rule, as Kokoro says
them now and as the rule would clean them, with the owner's verdicts saved to
data/clean-up/verdicts.json.

    uv run python prototypes/clean-up/serve.py      # then open http://127.0.0.1:8766

It listens on 127.0.0.1 only and plays nothing itself: the browser plays the WAVs render.py made.
"""

import json
import re
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "data" / "clean-up"
LISTEN = DATA / "listen"
VERDICTS = DATA / "verdicts.json"
PORT = 8766


def verdicts() -> dict:
    return json.loads(VERDICTS.read_text(encoding="utf-8")) if VERDICTS.exists() else {}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.path = self.path.split("?")[0]
        if self.path in ("/", "/index.html"):
            self._send((HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif m := re.fullmatch(r"/(manifest[234]?\.json)", self.path):
            self._send((LISTEN / m.group(1)).read_bytes(), "application/json")
        elif self.path == "/verdicts.json":
            self._send(json.dumps(verdicts()).encode(), "application/json")
        elif m := re.fullmatch(r"/audio/([0-9a-f]{16}\.wav)", self.path):
            self._send((LISTEN / m.group(1)).read_bytes(), "audio/wav")
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        if self.path != "/verdict":
            self.send_error(404)
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        saved = verdicts()
        entry = saved.get(body["key"], {})
        for field in ("choice", "note"):
            if field in body:
                entry[field] = body[field]
        entry["at"] = datetime.now(UTC).isoformat(timespec="seconds")
        saved[body["key"]] = entry
        VERDICTS.write_text(json.dumps(saved, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        self._send(b"{}", "application/json")

    def _send(self, body: bytes, kind: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_: object) -> None:
        pass


if __name__ == "__main__":
    print(f"http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
