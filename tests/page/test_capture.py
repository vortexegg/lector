import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from corpus import capture_script, replay
from playwright.sync_api import Page
from test_page_script import FIXTURES, SNAPSHOT, init, inject, open_fixture, texts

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


def capture(page: Page) -> Any:
    """Runs the capture code as the capture scripts do, and answers its completion value."""
    return json.loads(page.evaluate("script => (0, eval)(script)", capture_script()))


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


def test_the_styled_fixture_hides_text_only_through_its_style_sheet(page: Page) -> None:
    open_fixture(page, "styled.html")
    inject(page)
    read = texts(init(page))
    assert "This paragraph is hidden by the style sheet." not in read
    assert "This paragraph is invisible but keeps its space." not in read
    assert "This paragraph shows inside an invisible box." in read
    assert "This paragraph sits in a box that draws nothing of its own." in read


def test_a_style_sheet_can_show_what_the_pages_own_rule_hides(page: Page) -> None:
    open_fixture(page, "overridden.html")
    inject(page)
    read = texts(init(page))
    assert "This notice is shown by a style sheet that overrides the page's own rule." in read
    assert "This notice stays hidden by a later rule." not in read


@pytest.mark.parametrize(
    "name", ["article.html", "no-article.html", "styled.html", "overridden.html", "overlaid.html"]
)
def test_a_captured_fixture_replays_as_it_read_live(page: Page, name: str) -> None:
    opened = read_opened(page, name)
    captured = capture(page)
    assert captured["differsAt"] is None
    assert read_replayed(page.context.new_page(), name, captured["html"]) == opened


def test_a_capture_says_where_its_html_reads_back_differently(page: Page) -> None:
    """A script can put a box inside a paragraph, which HTML can't express: reading the HTML
    back ends the paragraph at the box."""
    open_fixture(page, "footnoted.html")
    assert capture(page)["differsAt"] == "html > body > article > p > div"


def test_a_box_that_reading_back_moves_out_of_a_hidden_paragraph_counts(page: Page) -> None:
    """The box isn't hidden itself, only its paragraph is, so once moved out it shows."""
    open_fixture(page, "styled.html")
    page.evaluate(
        """() => {
            const paragraph = document.createElement("p");
            paragraph.style.display = "none";
            const box = document.createElement("div");
            box.textContent = "Shown once moved.";
            paragraph.append(box);
            document.querySelector("article").append(paragraph);
        }"""
    )
    assert capture(page)["differsAt"] is not None


def test_a_capture_leaves_out_scripts_and_event_handler_attributes(page: Page) -> None:
    open_fixture(page, "styled.html")
    html = capture(page)["html"]
    assert "<script" not in html
    assert "onclick" not in html
    assert "Tell a friend" in html


def test_a_capture_keeps_the_pages_json_ld_and_no_other_script(page: Page) -> None:
    open_fixture(page, "overlaid.html")
    html = capture(page)["html"]
    assert html.count("<script") == 1
    assert '<script type="application/ld+json">' in html
    assert "fixtureScriptRan" not in html


def test_a_replay_has_the_json_ld_and_the_boxes_fixed_or_sticky_on_the_page(page: Page) -> None:
    """Readability reads a page's JSON-LD for its title, author and date, and a box fixed over
    the page is placed by its position, which the page's style sheets set."""
    open_fixture(page, "overlaid.html")
    replayed = page.context.new_page()
    replay(replayed, f"{SITE}/overlaid.html", capture(page)["html"])
    author = replayed.evaluate(
        """() => JSON.parse(
            document.querySelector("script[type='application/ld+json']").textContent
        ).author.name"""
    )
    assert author == "Mara Quill"
    positions = replayed.evaluate(
        """() => [".masthead", ".appeal", "article"].map(
            (selector) => getComputedStyle(document.querySelector(selector)).position)"""
    )
    assert positions == ["sticky", "fixed", "static"]


def test_capturing_leaves_the_page_as_it_was(page: Page) -> None:
    open_fixture(page, "styled.html")
    before = page.evaluate(SNAPSHOT)
    capture(page)
    assert page.evaluate(SNAPSHOT) == before


def test_run_as_a_classic_script_the_capture_adds_no_global(page: Page) -> None:
    open_fixture(page, "styled.html")
    before = set(page.evaluate("Object.getOwnPropertyNames(window)"))
    page.add_script_tag(content=capture_script())
    assert set(page.evaluate("Object.getOwnPropertyNames(window)")) == before


# A page whose encoding only its HTTP header gives, and one that names its own, each with a
# sentence of its body. Its title is read before it, as the headline, since the page doesn't
# show it.
ENCODED = [
    (
        "text/html; charset=utf-8",
        "<!doctype html><title>Houses</title>"
        "<p>Houses\u2014circa 140\u2014were built. Most still stand.</p>".encode(),
        "Houses\u2014circa 140\u2014were built.",
    ),
    (
        "text/html",
        '<!doctype html><meta charset="iso-8859-1"><title>Caf\u00e9</title>'
        "<p>The caf\u00e9 opened in May. It closed in June.</p>".encode("latin-1"),
        "The caf\u00e9 opened in May.",
    ),
]


@pytest.mark.parametrize(
    ("content_type", "body", "sentence"), ENCODED, ids=["utf-8-header", "latin-1-meta"]
)
def test_a_capture_replays_its_text_whatever_the_page_was_encoded_in(
    page: Page, server: Server, content_type: str, body: bytes, sentence: str
) -> None:
    server.pages["/page.html"] = (content_type, body)
    page.goto(f"{server.url}/page.html")
    inject(page)
    opened = init(page)["sentences"]
    assert sentence in [read["t"] for read in opened]
    html = capture(page)["html"]
    assert read_replayed(page.context.new_page(), "page.html", html) == opened
