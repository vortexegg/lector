"""Throwaway spike: capture in live Safari (own temporary window), replay in WebKit, compare.
Only windows this script opens are touched; each is closed at the end."""

import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from lector.safari.bridge import SafariError, literal, run_applescript

HERE = Path(__file__).parent
PAGE_SCRIPT = (Path(__file__).resolve().parents[2] / "src/lector/safari/page_script.js").read_text()
SPIKE = (HERE / "spike.js").read_text()
OUT = HERE / "out-safari"
OUT.mkdir(exist_ok=True)
URLS = [r["url"] for r in json.loads((HERE / "out" / "results.json").read_text())]
URLS = [u for u in URLS if "equator" in u or "wikipedia" in u or "arstechnica" in u or "bbc" in u]


def safari(commands: str) -> str | None:
    return run_applescript(f'tell application "Safari"\n{commands}\nend tell')


def open_window(url: str) -> int:
    answer = safari(
        "set earlier to id of every window\n"
        f"make new document with properties {{URL:{literal(url)}}}\n"
        "repeat with opened in windows\n"
        "if earlier does not contain {id of opened} then return id of opened as text\n"
        "end repeat"
    )
    return int(str(answer))


def router(url, html):
    def route(r):
        if r.request.url.split("#")[0] == url and r.request.resource_type == "document":
            r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        else:
            r.abort()
    return route


def main() -> None:
    assert run_applescript('return (application "Safari" is running) as text') == "true"
    rows = []
    for n, url in enumerate(URLS):
        window_id = open_window(url)
        try:
            def js(script: str) -> str | None:
                return safari(f"do JavaScript {literal(script)} in tab 1 of window id {window_id}")

            deadline = time.monotonic() + 45
            while js("String(document.readyState === 'complete' && location.href !== 'about:blank')") != "true":
                assert time.monotonic() < deadline, "never loaded"
                time.sleep(0.25)
            time.sleep(5)
            started = time.perf_counter()
            assert js(PAGE_SCRIPT) == "ok"
            inject_page_ms = (time.perf_counter() - started) * 1000
            live = json.loads(str(js("JSON.stringify(window.__lector.init({token: 'spike'}))")))["sentences"]
            js("window.__lector.destroy()")
            started = time.perf_counter()
            js(SPIKE + "\n'ok'")
            inject_spike_ms = (time.perf_counter() - started) * 1000
            started = time.perf_counter()
            marked = str(js("__spike.capture('marked')"))
            capture_ms = (time.perf_counter() - started) * 1000
            aligned = json.loads(str(js("JSON.stringify(__spike.readabilityAligned())")))
            live_again = json.loads(
                str(js(PAGE_SCRIPT + "\nJSON.stringify(window.__lector.init({token: 'spike'}))"))
            )["sentences"]
            js("window.__lector.destroy(); delete window.__spike; 'ok'")
            (OUT / f"{n}-marked.html").write_text(marked)
            (OUT / f"{n}-live.json").write_text(json.dumps(live, indent=1))
            rows.append((url, live, live_again, marked, aligned, inject_page_ms, inject_spike_ms, capture_ms))
        finally:
            try:
                safari(f"close window id {window_id}")
            except SafariError:
                pass

    with sync_playwright() as p:
        browser = p.webkit.launch()
        for url, live, live_again, marked, aligned, ipm, ism, cm in rows:
            context = browser.new_context()
            page = context.new_page()

            page.route("**/*", router(url, marked))
            page.goto(url, wait_until="load", timeout=30000)
            page.evaluate("script => (0, eval)(script)", PAGE_SCRIPT)
            replayed = json.loads(page.evaluate("JSON.stringify(window.__lector.init({token: 'spike'}))"))["sentences"]
            context.close()
            diff = None
            if replayed != live:
                for i, (a, b) in enumerate(zip(live, replayed)):
                    if a != b:
                        diff = f"#{i}: safari={a['t'][:60]!r} webkit={b['t'][:60]!r}"
                        break
                else:
                    diff = f"lengths {len(live)} vs {len(replayed)}"
            print(json.dumps({
                "url": url[:60],
                "safari_n": len(live),
                "safari_stable": live == live_again,
                "replay_same": replayed == live,
                "replay_n": len(replayed),
                "diff": diff,
                "capture_kb": len(marked) // 1024,
                "inject_page_ms": round(ipm),
                "inject_89kb_ms": round(ism),
                "capture_ms": round(cm),
                "aligned": f"{aligned['found']}/{aligned['blocks']} found, {aligned['rangesMatch']} ranges match, {aligned['foundWords']} words, {round(aligned['ms'])} ms",
            }), flush=True)
        browser.close()


if __name__ == "__main__":
    main()
