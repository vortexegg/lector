"""Why Lector's sentence highlight fails in the owner's Safari on two pages. Run by the owner:

    uv run python prototypes/highlight-probe/probe.py

It opens one Safari window of its own, brings it to the front, and leaves it open for the
owner to close. Each step changes one thing in that window, prints what the page reports,
and asks the owner what they see. The answers and the page's reports are saved beside this
file as results.json.

Questions. The Conversation's Walmart article: is anything highlighted at all; does the
page or an extension touch the highlight registry or Lector's style sheet; does the same
text paint when selected, or under a highlight styled another way; and does the extreme
weather article, built the same way, paint in the same window. The New Yorker: are the
highlight's text nodes taken out of the page when the owner scrolls, as they are in
Playwright's WebKit.
"""

import json
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parents[2] / "scripts"))

import capture_corpus  # noqa: E402

from lector.safari.bridge import literal, run_applescript  # noqa: E402

HERE = Path(__file__).parent
RESULTS = HERE / "results.json"
PAGE_SCRIPT = (Path(__file__).parents[2] / "src/lector/safari/page_script.js").read_text()
WALMART = "https://theconversation.com/when-a-walmart-closes-what-happens-to-nearby-stores-294847"
WEATHER = (
    "https://theconversation.com/extreme-weather-risk-is-scaring-big-corporations-away-from-"
    "poorer-countries-that-hurts-the-companies-too-295591"
)
NEW_YORKER = (
    "https://www.newyorker.com/news/the-political-scene/how-the-2026-midterm-results-will-change-america"
)

# What the page says about the highlight now: the registry's names, whether the registered
# highlight is still the page script's own object, whether Lector's sheet is still adopted,
# and where the highlighted range is.
STATE = """JSON.stringify((() => {
  const hl = CSS.highlights.get('lector-sentence');
  const ours = document.adoptedStyleSheets.filter(s => [...s.cssRules].some(r => r.cssText.includes('lector-sentence')));
  const r = hl ? [...hl][0] : undefined;
  const b = r ? r.getBoundingClientRect() : undefined;
  return {
    registry: [...CSS.highlights.keys()],
    sameObject: hl !== undefined && hl === window.__probeHighlight,
    adoptedSheets: document.adoptedStyleSheets.length,
    lectorSheet: ours.length,
    range: r ? { text: r.toString().slice(0, 60), connected: r.startContainer.isConnected,
                 top: Math.round(b.top), left: Math.round(b.left), width: Math.round(b.width), height: Math.round(b.height) } : null,
    viewport: [innerWidth, innerHeight], scrollY: Math.round(scrollY),
    kept: window.__probeNodes ? window.__probeNodes.length : 0,
    keptDetached: window.__probeNodes ? window.__probeNodes.filter(n => !n.isConnected).length : 0,
  };
})())"""

# Starts a reading's page script as `lector read` does, and keeps every sentence's text nodes
# so a later step can count how many have left the page.
START = """JSON.stringify((() => {
  const answer = __lector.init({token: 'probe'});
  window.__probeHighlight = CSS.highlights.get('lector-sentence');
  const nodes = [];
  for (let i = 0; i < answer.sentences.length; i++) {
    __lector.tick({cur: i});
    for (const r of window.__probeHighlight) nodes.push(r.startContainer, r.endContainer);
  }
  window.__probeNodes = nodes;
  __lector.tick({cur: -1});
  return answer.sentences.slice(0, 6).map((s, i) => i + ': ' + s.t.slice(0, 70));
})())"""


class Window:
    def __init__(self) -> None:
        self.id = capture_corpus.CaptureWindow.open().id
        self.front()

    def front(self) -> None:
        run_applescript(f'tell application "Safari"\nactivate\nset index of window id {self.id} to 1\nend tell')

    def js(self, script: str) -> Any:
        answer = run_applescript(
            f'tell application "Safari" to do JavaScript {literal(script)} in tab 1 of window id {self.id}'
        )
        return None if answer is None else json.loads(answer) if answer[:1] in "[{\"" else answer

    def load(self, url: str) -> None:
        run_applescript(f'tell application "Safari" to set URL of tab 1 of window id {self.id} to {literal(url)}')
        time.sleep(1)
        for _ in range(60):
            if self.js("document.readyState") == "complete" and self.js("location.href").startswith(url[:30]):
                break
            time.sleep(0.5)
        time.sleep(3)

    def inject(self) -> list[str]:
        assert self.js(PAGE_SCRIPT) == "ok", "the page script didn't load"
        return self.js(START)


results: list[dict[str, Any]] = []


def step(number: str, what: str, question: str, window: Window, action: str | None = None) -> None:
    print(f"\n── Step {number}: {what}")
    # In a block, so a step's `const` doesn't outlive it: Safari runs `do JavaScript` as a
    # classic script, where a top-level `const` stays declared and a second one throws.
    done = window.js("{" + action + "}") if action else None
    time.sleep(0.4)
    state = window.js(STATE)
    print(f"   The page reports: {json.dumps(state)}")
    answer = input(f"   {question}\n   >>> ").strip()
    results.append({"step": number, "what": what, "action_result": done, "state": state, "seen": answer})
    RESULTS.write_text(json.dumps(results, indent=1))


def tick(i: int) -> str:
    return f"__lector.tick({{cur: {i}}}); 'ticked {i}'"


def highlight_with(name: str, colour: str, how: str, sentence: int) -> str:
    """A second highlight on one sentence's range, styled from an adopted sheet or a <style>."""
    style = f"::highlight({name}) {{ background-color: {colour}; }}"
    if how == "sheet":
        attach = (
            f"const s = new CSSStyleSheet(); s.replaceSync({json.dumps(style)});"
            " document.adoptedStyleSheets = [...document.adoptedStyleSheets, s];"
        )
    else:
        attach = f"const e = document.createElement('style'); e.textContent = {json.dumps(style)}; document.head.append(e);"
    return (
        f"__lector.tick({{cur: {sentence}}}); const r = [...CSS.highlights.get('lector-sentence')][0].cloneRange();"
        f" __lector.tick({{cur: -1}}); {attach} CSS.highlights.set('{name}', new Highlight(r)); '{name} set'"
    )


def main() -> int:
    if run_applescript('return (application "Safari" is running) as text') != "true":
        print("Safari isn't running: open it, then run this again.", file=sys.stderr)
        return 1
    print("A Safari window will open in front of your others. Keep it in front and don't scroll")
    print("it unless a step asks you to. Answer each question with what you see (y, n, or words).")
    window = Window()

    print("\n══ The Conversation, Walmart: the page that never shows a highlight")
    window.load(WALMART)
    print("   First sentences:", window.inject())
    step("1", "Lector highlights the headline", "Is the headline 'When a Walmart closes…' highlighted in yellow?", window, tick(0))
    step("2", "Lector highlights the first body sentence", "Is 'Shoppers often greet the closure…' highlighted in yellow?", window, tick(2))
    step(
        "3", "the same sentence selected, as if dragged over with the mouse",
        "Is 'Shoppers often greet the closure…' shown as selected (the usual selection colour)?", window,
        "__lector.tick({cur: 2}); const r = [...CSS.highlights.get('lector-sentence')][0].cloneRange();"
        " __lector.tick({cur: -1}); getSelection().removeAllRanges(); getSelection().addRange(r); 'selected'",
    )
    step("4", "the selection cleared, and a second highlight in red from a new adopted sheet",
         "Is 'Shoppers often greet the closure…' now red?", window,
         "getSelection().removeAllRanges(); " + highlight_with("probe-red", "rgba(255,0,0,0.4)", "sheet", 2))
    step("5", "a third highlight in blue on the next sentence, styled from a <style> element",
         "Is 'Among critics of the big-box behemoth…' blue?", window,
         highlight_with("probe-blue", "rgba(0,120,255,0.4)", "style", 3))

    print("\n══ The Conversation, extreme weather: built the same way, and highlighted in your walk")
    window.load(WEATHER)
    print("   First sentences:", window.inject())
    step("6", "Lector highlights the headline", "Is the headline 'Extreme weather risk…' highlighted in yellow?", window, tick(0))
    step("7", "Lector highlights the first body sentence", "Is 'When multinational companies decide…' highlighted in yellow?", window, tick(2))

    print("\n══ The New Yorker: the highlight that stops when the page scrolls")
    window.load(NEW_YORKER)
    print("   First sentences:", window.inject())
    step("8", "Lector highlights the second sentence, the standfirst",
         "Is 'Republicans have suffered one of the worst midterm defeats…' highlighted in yellow?", window, tick(1))
    print("\n   Now scroll the New Yorker window down by about two screens, wait five seconds,")
    print("   then scroll back to the top so the standfirst is in view again.")
    input("   Press Enter when you're back at the top >>> ")
    step("9", "nothing changed by Lector; you scrolled away and back",
         "Is the standfirst still highlighted in yellow?", window)
    step("10", "Lector highlights the standfirst again (the same sentence, ticked afresh)",
         "Is the standfirst highlighted in yellow now?", window, tick(-1) + "; " + tick(1))

    print(f"\nDone. The answers and the page's reports are in {RESULTS}.")
    print("Close the probe's Safari window when you're ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
