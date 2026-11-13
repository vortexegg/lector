import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from corpus import replay
from playwright.sync_api import Page
from test_page_script import FIXTURES, init, inject, open_fixture

# Where a replayed fixture claims to be. `.invalid` never resolves.
SITE = "https://lector.invalid"


class Server:
    """A local web server that answers each path in `pages` with its content type and body,
    any other with nothing, and remembers each path asked for."""

    def __init__(self) -> None:
        self.paths: list[str] = []
        self.pages: dict[str, tuple[str, bytes]] = {}
        paths, pages = self.paths, self.pages

        class Answer(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                paths.append(self.path)
                content_type, body = pages.get(self.path, ("text/plain", b""))
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Answer)
        self.url = f"http://127.0.0.1:{self.http.server_port}"


@pytest.fixture
def server() -> Iterator[Server]:
    running = Server()
    threading.Thread(target=running.http.serve_forever, daemon=True).start()
    yield running
    running.http.shutdown()
    running.http.server_close()


def read_opened(page: Page, name: str) -> Any:
    open_fixture(page, name)
    inject(page)
    return init(page)["sentences"]


def read_replayed(page: Page, name: str, html: str) -> Any:
    replay(page, f"{SITE}/{name}", html)
    inject(page)
    return init(page)["sentences"]


def test_a_replay_sends_no_request_to_the_network(page: Page, server: Server) -> None:
    html = (
        f'<!doctype html><iframe src="{server.url}/frame.html"></iframe>'
        f'<link rel="stylesheet" href="{server.url}/site.css"><p>Words.</p>'
        f'<img src="{server.url}/photo.png"><script src="{server.url}/app.js"></script>'
    )
    # The frame's request can be made after the page has loaded, so wait for it to fail.
    with page.expect_event(
        "requestfailed", lambda request: request.url.endswith("/frame.html"), timeout=5000
    ):
        replay(page, f"{server.url}/story.html", html)
    assert server.paths == []


@pytest.mark.parametrize("name", ["article.html", "no-article.html"])
def test_a_fixture_replayed_from_its_file_reads_as_when_opened(page: Page, name: str) -> None:
    opened = read_opened(page, name)
    html = (FIXTURES / name).read_text(encoding="utf-8")
    assert read_replayed(page.context.new_page(), name, html) == opened
