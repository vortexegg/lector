"""The extraction corpus: pages captured from Safari or WebKit and replayed offline in WebKit.

Each capture is a directory `data/corpus/<id>/` holding `page.html` (the page as the capture
code copied it), `sentences.json` (what the page script's `init` read on the live page) and
`meta.json` (where the page came from, and when). `data/` is gitignored: captures hold other
people's text, and the owner's hold their own browsing.

The capture scripts, the page tests and the extraction prototypes all use this module.
"""

import json
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from playwright.sync_api import Browser, BrowserContext, Page, Route

from lector.safari import page_script

CORPUS = Path(__file__).parents[1] / "data" / "corpus"
# The capture code, bundled from page/capture.ts by `npm run build`.
CAPTURE_SCRIPT = Path(__file__).with_name("capture.js")

# How often a loading page is looked at, how long its text must stay the same for it to
# count as settled, and how long to wait for that before capturing it anyway.
POLL_S = 0.25
QUIET_S = 2.0
LIMIT_S = 20.0
# The document's time origin (new for each page loaded), whether it has finished loading,
# where it is, and how much text it shows.
PROBE = (
    "JSON.stringify([performance.timeOrigin, document.readyState, location.href,"
    " document.body === null ? 0 : document.body.innerText.length])"
)


@dataclass(frozen=True)
class Target:
    """A page to capture, and the name its capture is kept under."""

    id: str
    url: str


@dataclass(frozen=True)
class Capture:
    """One captured page, as kept in `data/corpus/<id>/`."""

    id: str
    # "brickle" for the owner's bookmarks, "public" for the public set.
    source: str
    # The URL asked for, and where the page ended up after any redirect, which is where a
    # replay serves it.
    requested: str
    url: str
    title: str
    # ISO 8601, in UTC.
    captured_at: str
    # False when the page's text was still changing when the wait for it ran out.
    settled: bool
    # Where the captured HTML, read back, first differs from the live page, or None. A
    # script can arrange elements in ways HTML can't express, such as a box inside a
    # paragraph, and a replay of such a page isn't the page that was read.
    differs_at: str | None
    html: str
    # The sentences the page script's `init` answered on the live page.
    sentences: list[Any]


class TabGone(Exception):
    """The tab the capture runs in has been closed."""


class Tab(Protocol):
    """A browser tab the capture drives."""

    def load(self, url: str) -> None:
        """Starts loading the URL; the capture waits for it to settle."""
        ...

    def javascript(self, script: str) -> str | None:
        """Runs the script in the page and answers its completion value as text, or None
        when it has none. Raises TabGone when the tab has been closed."""
        ...


@dataclass
class Outcome:
    """What a run did with each target."""

    captured: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)

    def summary(self) -> str:
        counts = (
            f"{len(self.captured)} captured, {len(self.kept)} kept from an earlier run,"
            f" {len(self.failed)} failed"
        )
        return f"{counts}; run it again to retry the failures" if self.failed else counts


def capture_script() -> str:
    """The capture code, whose completion value is a JSON object: `html`, the page it runs
    in as HTML, and `differsAt`, where that HTML read back first differs from the page."""
    return CAPTURE_SCRIPT.read_text(encoding="utf-8")


def save(capture: Capture, root: Path = CORPUS) -> Path:
    """Writes the capture under root and answers its directory. meta.json is written last,
    so a capture cut short isn't listed."""
    directory = root / capture.id
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "page.html").write_text(capture.html, encoding="utf-8")
    sentences = json.dumps(capture.sentences, indent=1, ensure_ascii=False)
    (directory / "sentences.json").write_text(sentences + "\n", encoding="utf-8")
    meta = {
        key: value for key, value in asdict(capture).items() if key not in ("html", "sentences")
    }
    meta_text = json.dumps(meta, indent=1, ensure_ascii=False)
    (directory / "meta.json").write_text(meta_text + "\n", encoding="utf-8")
    return directory


def load(directory: Path) -> Capture:
    meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
    return Capture(
        **meta,
        html=(directory / "page.html").read_text(encoding="utf-8"),
        sentences=json.loads((directory / "sentences.json").read_text(encoding="utf-8")),
    )


def captures(root: Path = CORPUS) -> list[Path]:
    """The directory of every finished capture under root, in name order."""
    return sorted(meta.parent for meta in root.glob("*/meta.json"))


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


class PlaywrightTab:
    """Playwright's WebKit, loading each page in a context of its own and closing the last.
    In one context, the loads of page after page fail in long runs."""

    def __init__(self, browser: Browser) -> None:
        self.browser = browser
        self.context: BrowserContext | None = None
        self.page: Page | None = None

    def load(self, url: str) -> None:
        if self.context is not None:
            self.context.close()
        self.context = self.browser.new_context()
        self.page = self.context.new_page()
        self.page.goto(url, wait_until="commit", timeout=LIMIT_S * 1000)

    def javascript(self, script: str) -> str | None:
        if self.page is None:
            return None
        return self.page.evaluate(
            """script => {
                const value = (0, eval)(script);
                return value === undefined || value === null ? null : String(value);
            }""",
            script,
        )


def settle(
    tab: Tab,
    previous: float | None,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Waits for a page other than the one whose time origin is `previous` to load in the
    tab, and for its text to stop changing. Answers False if that hasn't happened within
    LIMIT_S."""
    started = clock()
    steady: tuple[float, int] | None = None
    steady_since = started
    while clock() - started < LIMIT_S:
        try:
            answer = tab.javascript(PROBE)
        except TabGone:
            raise
        except Exception:
            # The page can be replaced while it's asked, so ask again.
            answer = None
        if answer is not None:
            origin, state, href, length = json.loads(answer)
            if origin != previous and state == "complete" and href != "about:blank":
                if steady != (origin, length):
                    steady, steady_since = (origin, length), clock()
                elif clock() - steady_since >= QUIET_S:
                    return True
        sleep(POLL_S)
    return False


def capture_all(targets: Iterable[Target], tab: Tab, source: str, root: Path = CORPUS) -> Outcome:
    """Loads each target in the tab and keeps its capture under root, printing a line for
    each. A target captured in an earlier run is kept as it is. One that fails is reported
    and skipped; a closed tab stops the run."""
    outcome = Outcome()
    for target in targets:
        if (root / target.id / "meta.json").exists():
            outcome.kept.append(target.id)
            print(f"{target.id}: kept from an earlier run", flush=True)
            continue
        try:
            capture = capture_one(target, tab, source)
        except TabGone:
            raise
        except Exception as error:
            outcome.failed.append((target.id, str(error)))
            print(f"{target.id}: failed: {error}", flush=True)
            continue
        save(capture, root)
        outcome.captured.append(target.id)
        notes = [] if capture.settled else ["still changing when captured"]
        if capture.differs_at is not None:
            notes.append(f"its HTML reads back differently from {capture.differs_at}")
        noted = "".join(f" ({note})" for note in notes)
        print(f"{target.id}: {len(capture.sentences)} sentences{noted}", flush=True)
    return outcome


def capture_one(target: Target, tab: Tab, source: str) -> Capture:
    """Loads the target in the tab, waits for it to settle, and captures it, with the
    sentences the page script reads on it."""
    previous = _origin(tab)
    tab.load(target.url)
    settled = settle(tab, previous)
    url, title = json.loads(_ask(tab, "JSON.stringify([location.href, document.title])"))
    if url.startswith("safari-resource:"):
        # Safari's own error page, shown when the page couldn't be loaded.
        raise RuntimeError(f"Safari couldn't load the page, and showed {url}")
    if _ask(tab, page_script()) != "ok":
        raise RuntimeError("the page script didn't load")
    sentences = json.loads(
        _ask(tab, "JSON.stringify(window.__lector.init({token: 'corpus'}).sentences)")
    )
    _ask(tab, "window.__lector.destroy(), 'ok'")
    captured = json.loads(_ask(tab, capture_script()))
    return Capture(
        id=target.id,
        source=source,
        requested=target.url,
        url=url,
        title=title,
        captured_at=datetime.now(UTC).isoformat(timespec="seconds"),
        settled=settled,
        differs_at=captured["differsAt"],
        html=captured["html"],
        sentences=sentences,
    )


def _origin(tab: Tab) -> float | None:
    """The time origin of the page in the tab now, if it can be read."""
    try:
        answer = tab.javascript(PROBE)
    except TabGone:
        raise
    except Exception:
        return None
    return None if answer is None else json.loads(answer)[0]


def _ask(tab: Tab, script: str) -> str:
    answer = tab.javascript(script)
    if answer is None:
        raise RuntimeError("the page gave no answer")
    return answer
