"""The extraction corpus: pages captured from Safari or WebKit and replayed offline in WebKit.

The capture scripts, the page tests and the extraction prototypes all use this module.
"""

from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import Page, Route

# The capture code, bundled from page/capture.ts by `npm run build`.
CAPTURE_SCRIPT = Path(__file__).with_name("capture.js")


def capture_script() -> str:
    """The capture code, whose completion value is a JSON object: `html`, the page it runs
    in as HTML, and `differsAt`, where that HTML read back first differs from the page."""
    return CAPTURE_SCRIPT.read_text(encoding="utf-8")


def replay(page: Page, url: str, html: str) -> None:
    """Opens a captured page at its own URL, aborting every other request it makes: its
    styles, scripts, images and frames."""
    page.route("**/*", _serving(url.split("#")[0], html))
    page.goto(url, wait_until="load")


def _serving(url: str, html: str) -> Callable[[Route], None]:
    # A factory rather than a lambda with a default argument: Playwright passes a handler
    # the request as well when it declares a second parameter.
    def handle(route: Route) -> None:
        request = route.request
        if request.url == url:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        else:
            route.abort()

    return handle
