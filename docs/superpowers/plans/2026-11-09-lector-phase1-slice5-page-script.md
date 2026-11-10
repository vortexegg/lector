# Lector Phase 1 · Slice 5 — Page script: Implementation Plan

This slice builds the page script that Lector injects into the Safari tab. It finds the article in the live DOM, splits it into sentences, highlights the current one, and turns the ⌥-keys into commands, all without changing the page's DOM. It also builds both sides of the page–app contract: TypeScript types in `page/contract.d.ts`, Python types and parsers in `lector.safari.contract`, and the shared example messages in `tests/contract/`. Nothing here talks to Safari or drives a reading. The tick that calls the page is the tick-shell slice, and the bridge that injects it through `do JavaScript` is the bridge slice.

Source of truth for the design is [the spec](../specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md) §4.1–4.2; the slice's scope is the Slice 5 entry in [the index](2026-11-07-lector-phase1-slices.md).

Branch: `phase1-slice5-page-script`, off `main` at `c0f54ee`.

## Global constraints

- **Files touched, and only these:** `src/lector/safari/contract.py` (new), `tests/safari/test_contract.py` (new), `tests/contract/init-request.json`, `tick-state.json`, `init-answer.json` and `tick-answer.json` (new), `tests/page/fixtures/article.html` and `no-article.html` (new), `page/contract.d.ts` (new), `page/page_script.ts`, `tests/page/test_page_script.py`. The agent edits and commits the docs: this plan, the slice index, the spec, the roadmap and `AGENTS.md`.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`). Each task is its own commit, and the commit is the owner's.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in plan order. Where a task changes several separate regions of a file, the agent applies them as one write of the whole file, checked byte-identical to the scratch copy first.
- **No dependencies added.** No permission-file changes either: every new path sits under `page/` or `tests/`, which both files already gate.
- **Nothing touches Safari or plays sound.** Every page test runs in Playwright's WebKit.

## Decisions made before planning

Agreed with the owner on 2026-11-09, on the agent's recommendations. M is mechanism, C is the contract, B is behaviour, T is testing.

1. **M1. One script file, plus the contract as a global `page/contract.d.ts`.** The script's body is one arrow function called at once, so `window.__lector` is its only global, and the function's `"ok"` is the script's completion value, which is what `do JavaScript` returns. A `.d.ts` in a non-module project is global and emits nothing. No esbuild: TypeScript 7 has no `outFile`, so several files would need a bundler, and about 270 lines don't earn one.
2. **M2. The highlight is styled from an adopted style sheet** (`document.adoptedStyleSheets`), which `destroy` removes. The prototype added a `<style>` element, which changes the DOM. The colour is the prototype's soft yellow, `rgba(255, 214, 10, 0.3)`.
3. **M3. Extraction ports the safari-ui prototype's heuristic as it is.** It keeps the article/main root with the densest-parent fallback, the leaf blocks `h1–h6, p, li, blockquote, dd`, the visibility check, the skip lists by ancestor and by class or id, the unread `sup` and `button` text, the leading `h1` from outside the root, and dropping text with no letter or digit. This settles spec §9's "which parts verbatim". Everything to do with the prototype's UI is left out. Choosing between this and Readability.js is the any-article phase's, against the corpus.
4. **M4. A sentence break just after a title is joined.** `Intl.Segmenter` splits "Dr. Smith" into "Dr. " and "Smith …". The titles joined are Mr, Mrs, Ms, Mx, Dr, Prof, Rev, Gen, Col, Capt, Lt, Sgt, Gov, Sen and Rep: words that come before a name and so never end a sentence. Abbreviations that can end a sentence (St., Jr., No., vs.) are left to the any-article phase's corpus.
5. **C1. The contract carries what this phase reads, and no more.** `init({token})` answers `{sentences: [{t, p}]}`; `tick({cur})` answers the commands given since the last tick. The spec's `title`, `tag`, `seq`, `paused`, `ended`, `speed`, `playingSpeed`, `voice` and `playingVoice` have no reader yet, and each arrives with its first reader (the popover, the menu). Task 5 amends spec §4.1.
6. **C2. Commands keep the prototype's JSON shapes and become the session's own `Command` values.** A malformed message raises `ContractError` rather than being dropped: an unknown `cmd`, a missing or extra field, a bool or string where a number belongs, a number outside its range, an empty voice, a negative or fractional index. Its only producer is our own script, so a malformed message is a bug and should be loud. The tick-shell slice ends the reading with its message, as it does for `SynthesisError`. This settles the NaN item the session slice re-homed here.
7. **C3. Each contract example is produced by one real side and consumed by the other.** Python's `InitRequest` and `TickState` must serialize to `init-request.json` and `tick-state.json`, and the page is fed both. The page's `init` on the article fixture must answer `init-answer.json`, and its ⌥-keys must answer `tick-answer.json`. Python parses both answers.
8. **B1. Keys** are matched on `event.code`, because ⌥ changes the character a key types on a Mac. A key is ignored when ⌘, ⌃ or ⇧ is also held, when it repeats (holding ⌥→ gives one skip, so you never lose your place), and when it goes to a text field, select or contenteditable element. A key that's used has its default prevented, so ⌥↓ doesn't also scroll the page; its propagation isn't stopped, so the page's own listeners still see it.
9. **B2.** Injecting again destroys the earlier script first. `init` keeps the token as `__lector.token` for the bridge's wrapper to compare; the page never checks it. A `cur` outside the sentences clears the highlight. The highlight stays on while paused. There's no scrolling: follow-along is the any-article phase's.
10. **T1. Two fixtures.** `article.html` is an article inside `main`, among a cookie banner, nav, header, aside and footer. It has a share widget and a figure inside, an `h1` outside the root, `h2` and `h3`, emphasis and a link across a sentence end, a list (one item wrapping a `<p>`), a blockquote of two `<p>`s, a hidden and a `display: none` paragraph, a footnote `sup` and a `button` inside a paragraph, title abbreviations, a punctuation-only block, and a paragraph whose source wraps onto a second line. `no-article.html` has no article or main element, so the densest-parent fallback is tested.
11. **T2. The look-don't-touch test** snapshots the page before injection, while a sentence is highlighted, and after `destroy`. It compares the DOM's `outerHTML`, the adopted style sheet count, the highlight registry's size and the window's own property names. A spy installed before injection records every event listener added and not removed. The test runs once with one injection and once with two.

### Deviations found in scratch, disclosed here

- **D1. Line breaks end sentences in `Intl.Segmenter`.** In WebKit, a line feed inside a paragraph's source text is a hard sentence break: the article fixture's wrapped paragraph came out as "Most of" / "his neighbours sold up long ago." The prototype has the same bug. Real pages often wrap paragraph source, so the page script segments a copy of the text with each line-break character (`\n \r \v \f U+0085 U+2028 U+2029`) replaced by a space. That's one character for one, so every offset holds. The sentence text is still sliced from the original, "exactly as on the page", and `KokoroSynth` already collapses whitespace.
- **D2. Speeds are checked against their range, not only for being finite.** In scratch, `SetSpeed(1e307)` raised `OverflowError` in the session, just as NaN raises `ValueError`, because `_snap_speed` multiplies by 20 before rounding. So `setSpeed`'s value must be within 0.5–2.0, and `speed`'s delta within ±1.5 (`MAX_SPEED_CHANGE`, one end of the range to the other).
- **D3. Four examples, not three, each landing with its producer.** C3 as agreed named a `commands.json` with every command. The page produces only the seven ⌥-key commands this phase, so `tick-answer.json` holds those seven. `jump`, `setSpeed` and `voice` are tested in Python with inline messages, and they join an example when the popover first sends them. `init-request.json` was added because Python produces `init`'s argument too.
- **D4. `parse_init` also refuses a paragraph number that goes backwards.** The session finds a paragraph's sentences by looking at their neighbours, so the contract enforces adjacency (the item the session slice re-homed here), and the fixtures pin it through the parser.
- **D5. Task 3's `tick` answers `[]`.** The command queue arrives with the keys in Task 4.

Names introduced here: Python `ContractError`, `InitRequest`, `TickState`, `parse_init`, `parse_commands`, `MAX_SPEED_CHANGE`; TypeScript `LectorPage`, `InitRequest`, `InitAnswer`, `PageSentence`, `TickState`, `Command`; the highlight name `lector-sentence`.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `c0f54ee` and run there, one commit per task. The copy was an archive of `HEAD` plus the gitignored `wheels/`, then `npm ci`, then `uv sync` with `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`. The code blocks in this plan were extracted from those commits, not retyped. Each task's **Expected:** line was observed in that copy. **One translation:** `ruff format --check` counts Markdown files, and this plan file post-dates the scratch base, so the real tree reads one higher than scratch (scratch 36 → real 37 for every task).

Specifically checked, rather than assumed:

- **TypeScript 7.0.2:** `--module none` is gone, so `outFile` is too. A global `.d.ts` types a non-module script, and the build emits no `contract.js` into `src/lector/safari/`.
- **WebKit (Playwright's, reporting Safari 27.2):** indirect `eval` of the compiled script returns `"ok"` with the DOM byte-identical. `::highlight()` from an adopted style sheet renders, checked by screenshot on the article fixture. Playwright's `add_script_tag` would have inserted a `<script>` element, so the tests inject the way the bridge will.
- **`Intl.Segmenter` in WebKit** splits after "Dr.", "Mr." and "St." before a capital, but not inside "p.m." or "U.S.". ICU's suppression extension `en-u-ss-standard` resolves to plain `en` and changes nothing, so the title join is ours to do. It breaks at `\n` and U+2028 (D1).
- **Keys in WebKit:** ⌥ with Space, the arrows, `=` and `-` give `event.code` values `Space`, `ArrowRight`, `Equal` and `Minus` with `altKey` set. A key held down gives `repeat: true` from its second keydown. Playwright's HTML parser turns `\r\n` into `\n`, so the line-break test uses U+2028 for its second case.
- **The session's limits:** `Jump` clamps its own index, so the contract checks only that an index is a non-negative integer. `_snap_speed` overflows on huge finite speeds (D2). Python's `json.loads` accepts the `NaN` and `Infinity` literals, so the parser sees them.
- **The tests catch what they claim:** 16 mutations each turned at least one test red. Each of these failed 2 tests: not removing the key listener, the style sheet or the highlight on `destroy`. Not destroying an earlier injection failed 1. Not checking ⇧, repeats, or the default action failed 1 each; not checking text fields failed 4. Not joining titles failed 5. Segmenting line breaks as they are failed 4. Placing a range's end in the following node failed 1. Not clearing the queue after a tick failed 1. Accepting an out-of-range speed failed 3; a bool as a number, 1; a backwards paragraph, 1; extra fields, 3.
- **Stable:** `tests/page` and `tests/safari` together passed 10 runs out of 10, about 4.6 s each.
- **Each task's red** is named in its Step 2. Task 2's red runs against the old placeholder script, so its test file and fixtures are applied before `page/contract.d.ts`. The new `.d.ts` and the old script don't type-check together, which is why both land in the same task.

## Review focus

Inputs the tests don't exercise, and where each is handled:

- **Real Safari.** Every page test runs in Playwright's WebKit, which is not Safari. Adopted style sheets, the highlight registry, `Intl.Segmenter` and the key codes all need a check in real Safari. The bridge slice's muted smoke test is that check.
- **A footnote marker inside a sentence.** The marker's text isn't read, but a sentence's range spans it, so the highlight covers it. The fixture puts its `sup` after the full stop, where every sentence's highlight reads exactly its text. Cosmetic, so it's left.
- **`<br>` inside a block.** A `<br>` isn't text, so "line one<br>line two" reads as "line oneline two". The prototype does the same. Homed to the any-article phase's extraction hardening.
- **A page that changes after `init`.** Sentences and ranges are a snapshot. Content that loads lazily isn't read, and a range into nodes the page later removes highlights nothing. Homed to the any-article phase's extraction hardening.
- **The page's own ⌥-key handlers.** Propagation isn't stopped, so a page that also acts on ⌥→ will act too. That's deliberate ("look, don't touch"), and it's rare.

---

## Task 1: The contract's Python side

The Python side of the page–app contract. It covers what the app sends the page (`InitRequest`, `TickState`) and what it reads back (`parse_init`, `parse_commands`), and it checks every message from the page before it becomes a session value. The two examples Python produces land here; the two the page produces land with the page code that makes them.

- [x] **Step 1: Write the examples Python produces**

`tests/contract/init-request.json` (new):

```json
{ "token": "3f9c2d71e8a64b05" }
```

`tests/contract/tick-state.json` (new):

```json
{ "cur": 3 }
```

- [x] **Step 2: Write the failing tests** in `tests/safari/test_contract.py` (new):

```python
import json
from pathlib import Path

import pytest

from lector.core.session import (
    ChangeSpeed,
    Jump,
    NextParagraph,
    NextSentence,
    PreviousParagraph,
    PreviousSentence,
    Sentence,
    SetSpeed,
    SetVoice,
    Toggle,
)
from lector.safari.contract import (
    ContractError,
    InitRequest,
    TickState,
    parse_commands,
    parse_init,
)

CONTRACT = Path(__file__).parents[1] / "contract"


def example(name: str) -> object:
    return json.loads((CONTRACT / f"{name}.json").read_text(encoding="utf-8"))


def test_init_request_matches_its_example() -> None:
    assert json.loads(InitRequest("3f9c2d71e8a64b05").to_json()) == example("init-request")


def test_tick_state_matches_its_example() -> None:
    assert json.loads(TickState(3).to_json()) == example("tick-state")


def test_init_answer_becomes_sentences() -> None:
    text = '{"sentences": [{"t": "A title", "p": 0}, {"t": "One.", "p": 2}, {"t": "Two.", "p": 2}]}'
    assert parse_init(text) == (
        Sentence("A title", 0),
        Sentence("One.", 2),
        Sentence("Two.", 2),
    )


def test_an_article_with_no_sentences_is_not_malformed() -> None:
    assert parse_init('{"sentences": []}') == ()


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "[]",
        '{"sentences": {}}',
        '{"sentences": [], "title": "Extra"}',
        '{"sentences": ["One."]}',
        '{"sentences": [{"t": "One."}]}',
        '{"sentences": [{"t": "", "p": 0}]}',
        '{"sentences": [{"t": 1, "p": 0}]}',
        '{"sentences": [{"t": "One.", "p": -1}]}',
        '{"sentences": [{"t": "One.", "p": 1.5}]}',
        '{"sentences": [{"t": "One.", "p": true}]}',
        '{"sentences": [{"t": "One.", "p": 0, "tag": "P"}]}',
    ],
)
def test_malformed_init_answers_are_refused(text: str) -> None:
    with pytest.raises(ContractError):
        parse_init(text)


def test_a_paragraph_must_not_come_back_after_another() -> None:
    # The session finds a paragraph's sentences by looking at their neighbours.
    text = '{"sentences": [{"t": "One.", "p": 1}, {"t": "Two.", "p": 0}]}'
    with pytest.raises(ContractError, match="paragraph 0 follows paragraph 1"):
        parse_init(text)


def test_every_command_becomes_a_session_command() -> None:
    text = json.dumps(
        [
            {"cmd": "toggle"},
            {"cmd": "next"},
            {"cmd": "prev"},
            {"cmd": "nextPara"},
            {"cmd": "prevPara"},
            {"cmd": "speed", "delta": -0.05},
            {"cmd": "jump", "i": 12},
            {"cmd": "setSpeed", "value": 1.25},
            {"cmd": "voice", "voice": "bf_emma"},
        ]
    )
    assert parse_commands(text) == (
        Toggle(),
        NextSentence(),
        PreviousSentence(),
        NextParagraph(),
        PreviousParagraph(),
        ChangeSpeed(-0.05),
        Jump(12),
        SetSpeed(1.25),
        SetVoice("bf_emma"),
    )


def test_no_commands_is_an_empty_answer() -> None:
    assert parse_commands("[]") == ()


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "{}",
        '["toggle"]',
        "[{}]",
        '[{"cmd": "close"}]',
        '[{"cmd": "toggle", "extra": 1}]',
        '[{"cmd": "speed"}]',
        '[{"cmd": "speed", "delta": "0.05"}]',
        '[{"cmd": "speed", "delta": true}]',
        '[{"cmd": "speed", "delta": NaN}]',
        '[{"cmd": "speed", "delta": Infinity}]',
        '[{"cmd": "speed", "delta": 1.55}]',
        '[{"cmd": "setSpeed", "value": 0.45}]',
        '[{"cmd": "setSpeed", "value": 1e307}]',
        '[{"cmd": "jump", "i": -1}]',
        '[{"cmd": "jump", "i": 1.5}]',
        '[{"cmd": "jump", "i": false}]',
        '[{"cmd": "voice", "voice": ""}]',
        '[{"cmd": "voice", "voice": 3}]',
    ],
)
def test_malformed_commands_are_refused(text: str) -> None:
    with pytest.raises(ContractError):
        parse_commands(text)


def test_the_whole_answer_is_refused_when_one_command_is_malformed() -> None:
    with pytest.raises(ContractError, match="nan is outside"):
        parse_commands('[{"cmd": "toggle"}, {"cmd": "speed", "delta": NaN}]')
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest tests/safari -q`
Expected: collection error, `ModuleNotFoundError: No module named 'lector.safari.contract'`

- [x] **Step 4: Implement** `src/lector/safari/contract.py` (new):

```python
"""The messages Lector's app and its page script exchange, as JSON text.

Each type here has a twin in the page script's `page/contract.d.ts`, and the example
messages in `tests/contract/` are checked against both sides. A message from the page is
checked before it becomes a session value, so a malformed one raises `ContractError`
instead of reaching the session.
"""

import json
import math
from dataclasses import dataclass
from itertools import pairwise

from lector.core.session import (
    MAX_SPEED,
    MIN_SPEED,
    ChangeSpeed,
    Command,
    Jump,
    NextParagraph,
    NextSentence,
    PreviousParagraph,
    PreviousSentence,
    Sentence,
    SetSpeed,
    SetVoice,
    Toggle,
)

# The furthest one speed change can move: from one end of the range to the other.
MAX_SPEED_CHANGE = MAX_SPEED - MIN_SPEED


class ContractError(ValueError):
    """A message from the page that doesn't match the contract."""


@dataclass(frozen=True, slots=True)
class InitRequest:
    """What the page's `init` is given: a token unique to this reading."""

    token: str

    def to_json(self) -> str:
        return json.dumps({"token": self.token})


@dataclass(frozen=True, slots=True)
class TickState:
    """What the page's `tick` is given: the sentence to highlight."""

    current: int

    def to_json(self) -> str:
        return json.dumps({"cur": self.current})


def parse_init(text: str) -> tuple[Sentence, ...]:
    """The sentences in `init`'s answer, in reading order."""
    items = _fields(_load(text), "sentences")["sentences"]
    if not isinstance(items, list):
        raise ContractError(f"sentences isn't a list: {items!r}")
    sentences = tuple(_sentence(item) for item in items)
    for before, after in pairwise(sentences):
        if after.paragraph < before.paragraph:
            raise ContractError(f"paragraph {after.paragraph} follows paragraph {before.paragraph}")
    return sentences


def parse_commands(text: str) -> tuple[Command, ...]:
    """The commands in `tick`'s answer, in the order they were given."""
    items = _load(text)
    if not isinstance(items, list):
        raise ContractError(f"commands aren't a list: {items!r}")
    return tuple(_command(item) for item in items)


def _sentence(item: object) -> Sentence:
    fields = _fields(item, "t", "p")
    return Sentence(_text(fields["t"]), _index(fields["p"]))


def _command(item: object) -> Command:
    name = item.get("cmd") if isinstance(item, dict) else None
    match name:
        case "toggle":
            _fields(item, "cmd")
            return Toggle()
        case "next":
            _fields(item, "cmd")
            return NextSentence()
        case "prev":
            _fields(item, "cmd")
            return PreviousSentence()
        case "nextPara":
            _fields(item, "cmd")
            return NextParagraph()
        case "prevPara":
            _fields(item, "cmd")
            return PreviousParagraph()
        case "speed":
            delta = _fields(item, "cmd", "delta")["delta"]
            return ChangeSpeed(_number(delta, -MAX_SPEED_CHANGE, MAX_SPEED_CHANGE))
        case "setSpeed":
            value = _fields(item, "cmd", "value")["value"]
            return SetSpeed(_number(value, MIN_SPEED, MAX_SPEED))
        case "jump":
            return Jump(_index(_fields(item, "cmd", "i")["i"]))
        case "voice":
            return SetVoice(_text(_fields(item, "cmd", "voice")["voice"]))
        case _:
            raise ContractError(f"not a command: {item!r}")


def _load(text: str) -> object:
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise ContractError(f"not JSON: {error}") from error


def _fields(value: object, *names: str) -> dict[str, object]:
    """The object's fields, which must be exactly these."""
    if not isinstance(value, dict) or set(value) != set(names):
        raise ContractError(f"expected an object with {', '.join(names)}: {value!r}")
    return value


def _number(value: object, low: float, high: float) -> float:
    # bool is an int in Python, but true is not a number in JSON.
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ContractError(f"not a number: {value!r}")
    if not math.isfinite(value) or not low <= value <= high:
        raise ContractError(f"{value!r} is outside {low} to {high}")
    return float(value)


def _index(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ContractError(f"not an index: {value!r}")
    return value


def _text(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ContractError(f"not text: {value!r}")
    return value
```

- [x] **Step 5: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `122 passed, 3 warnings`; `All checks passed!`; `37 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 5 files`

- [x] **Step 6: Commit (owner)** — `Add the Python side of the page contract, checking each command before it reaches the session`

## Task 2: Find the article and split it into sentences

The page script's `init`. It finds the article's root and its blocks, splits each block into sentences, and answers with the text and block of each one. It also keeps the token and can destroy itself. The article fixture's answer becomes the `init-answer.json` example, and each fixture's answer goes through `parse_init`, which pins paragraph adjacency.

- [x] **Step 1: Write the fixtures**

`tests/page/fixtures/article.html` (new):

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>The Quiet Orchard</title>
  </head>
  <body>
    <div class="cookie-banner"><p>We use cookies to improve your experience. Accept them all?</p></div>
    <nav><p>Home. Essays. About us.</p></nav>
    <header><h1>The Quiet Orchard</h1></header>
    <main>
      <article>
        <h2>How an old orchard came back</h2>
        <p>Dr. Ada Park walked the rows at dawn. She counted forty trees that still bore fruit.</p>
        <div class="share-buttons"><p>Share this essay. Copy the link.</p></div>
        <p>Mr. Lee had planted them in 1961, when the valley was still farmland. Most of
          his neighbours sold up long ago.</p>
        <p>The soil was <em>tired, not dead.</em> Park said so <a href="#notes">in her first report</a>.</p>
        <figure><img alt="" src="data:,"><figcaption>An apple tree in bloom.</figcaption></figure>
        <h3>What grows there now</h3>
        <ul>
          <li>Russets, which keep until spring.</li>
          <li><p>Bramleys for cooking. They need a long season!</p></li>
        </ul>
        <p>* * *</p>
        <blockquote>
          <p>Nobody plants an orchard for themselves.</p>
          <p>Is that why it lasts?</p>
        </blockquote>
        <p hidden>This paragraph is hidden from readers.</p>
        <p style="display: none">So is this one.</p>
        <p>The first harvest filled a single crate.<sup>1</sup> The second filled nine. <button type="button">Read more</button></p>
        <script>window.fixtureScriptRan = true;</script>
      </article>
      <aside><p>Related essays you might enjoy.</p></aside>
    </main>
    <footer><p>Copyright the orchard trust. All rights reserved.</p></footer>
  </body>
</html>
```

`tests/page/fixtures/no-article.html` (new):

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Notes on Rain</title>
  </head>
  <body>
    <div class="masthead"><h1>Notes on Rain</h1></div>
    <div class="columns">
      <div class="story">
        <p>Rain in the valley comes from the west. It arrives in the afternoon, mostly.</p>
        <p>Farmers here read the clouds over the ridge. A grey ridge means a wet evening.</p>
        <p>Nobody trusts the forecast on the radio.</p>
      </div>
      <div class="sidebar-box">
        <p>Most read this week.</p>
      </div>
    </div>
  </body>
</html>
```

- [x] **Step 2: Write the example the page produces**, `tests/contract/init-answer.json` (new). Block 8 is the punctuation-only `* * *`, which gives no sentence, so the paragraph numbers skip it.

```json
{
  "sentences": [
    { "t": "The Quiet Orchard", "p": 0 },
    { "t": "How an old orchard came back", "p": 1 },
    { "t": "Dr. Ada Park walked the rows at dawn.", "p": 2 },
    { "t": "She counted forty trees that still bore fruit.", "p": 2 },
    { "t": "Mr. Lee had planted them in 1961, when the valley was still farmland.", "p": 3 },
    { "t": "Most of\n          his neighbours sold up long ago.", "p": 3 },
    { "t": "The soil was tired, not dead.", "p": 4 },
    { "t": "Park said so in her first report.", "p": 4 },
    { "t": "What grows there now", "p": 5 },
    { "t": "Russets, which keep until spring.", "p": 6 },
    { "t": "Bramleys for cooking.", "p": 7 },
    { "t": "They need a long season!", "p": 7 },
    { "t": "Nobody plants an orchard for themselves.", "p": 9 },
    { "t": "Is that why it lasts?", "p": 10 },
    { "t": "The first harvest filled a single crate.", "p": 11 },
    { "t": "The second filled nine.", "p": 11 }
  ]
}
```

- [x] **Step 3: Write the failing tests**, replacing `tests/page/test_page_script.py`. The old placeholder test checked `__lector.version`, which goes.

```python
import json
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page

from lector.safari import page_script
from lector.safari.contract import parse_init

FIXTURES = Path(__file__).parent / "fixtures"
CONTRACT = Path(__file__).parents[1] / "contract"
TOKEN = "3f9c2d71e8a64b05"


def example(name: str) -> Any:
    return json.loads((CONTRACT / f"{name}.json").read_text(encoding="utf-8"))


def open_fixture(page: Page, name: str) -> None:
    page.goto((FIXTURES / name).as_uri())


def inject(page: Page) -> object:
    """Runs the page script as the app does, as a script whose completion value comes back."""
    return page.evaluate("script => (0, eval)(script)", page_script())


def init(page: Page) -> Any:
    return page.evaluate("request => window.__lector.init(request)", {"token": TOKEN})


def texts(answer: Any) -> list[str]:
    return [sentence["t"] for sentence in answer["sentences"]]


def test_injecting_defines_the_page_and_completes_with_ok(page: Page) -> None:
    open_fixture(page, "article.html")
    assert inject(page) == "ok"
    assert page.evaluate("typeof window.__lector.init") == "function"
    assert page.evaluate("window.__lector.token") is None


def test_init_on_the_article_gives_its_contract_example(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    answer = page.evaluate("request => window.__lector.init(request)", example("init-request"))
    assert answer == example("init-answer")
    assert page.evaluate("window.__lector.token") == TOKEN


@pytest.mark.parametrize(("fixture", "count"), [("article.html", 16), ("no-article.html", 6)])
def test_init_answers_meet_the_python_contract(page: Page, fixture: str, count: int) -> None:
    open_fixture(page, fixture)
    inject(page)
    assert len(parse_init(json.dumps(init(page)))) == count


def test_without_an_article_the_densest_parent_is_read(page: Page) -> None:
    open_fixture(page, "no-article.html")
    inject(page)
    assert texts(init(page)) == [
        "Notes on Rain",
        "Rain in the valley comes from the west.",
        "It arrives in the afternoon, mostly.",
        "Farmers here read the clouds over the ridge.",
        "A grey ridge means a wet evening.",
        "Nobody trusts the forecast on the radio.",
    ]


def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
    page.set_content(
        "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
        "It was 3 p.m. in the U.S. then.</p>"
    )
    inject(page)
    assert texts(init(page)) == [
        "Dr. Smith met Mrs. Jones and Prof. Okafor.",
        "They talked.",
        "It was 3 p.m. in the U.S. then.",
    ]


def test_a_line_break_inside_a_sentence_does_not_end_it(page: Page) -> None:
    page.set_content("<p>One sentence\nover two lines. And a\u2028second.</p>")
    inject(page)
    assert texts(init(page)) == ["One sentence\nover two lines.", "And a\u2028second."]


def test_injecting_again_replaces_the_earlier_page(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    inject(page)
    assert page.evaluate("window.__lector.token") is None


def test_destroy_removes_the_global(page: Page) -> None:
    open_fixture(page, "article.html")
    inject(page)
    init(page)
    page.evaluate("window.__lector.destroy()")
    assert page.evaluate("'__lector' in window") is False
```

- [x] **Step 4: Run them and watch them fail** against the placeholder script

Run: `uv run pytest tests/page -q`
Expected: `9 failed`, eight with `TypeError: window.__lector.init is not a function` and one with `assert 'undefined' == 'function'`

- [x] **Step 5: Write the page's contract types**, `page/contract.d.ts` (new):

```typescript
// The messages Lector's app and this page script exchange. Each type has a twin in the
// Python package's `lector.safari.contract`, and the example messages in `tests/contract/`
// are checked against both sides.

/** What the page script defines as `window.__lector`. */
interface LectorPage {
  /** The reading's token, given to `init`, for the app to check on every call; null before. */
  token: string | null;
  /** Finds the article and splits it into sentences. */
  init(request: InitRequest): InitAnswer;
  /** Removes everything the page script added, `window.__lector` included. */
  destroy(): void;
}

interface Window {
  __lector?: LectorPage;
}

interface InitRequest {
  token: string;
}

interface InitAnswer {
  sentences: PageSentence[];
}

/** A sentence's text exactly as on the page, and the index of the block it's in. */
interface PageSentence {
  t: string;
  p: number;
}
```

- [x] **Step 6: Implement** `page/page_script.ts` (whole file replaced):

```typescript
// The page script Lector injects into the Safari tab it reads. It finds the article in the
// live DOM and splits it into sentences. It changes nothing in the page's DOM, and `destroy`
// removes everything it added. Everything sits inside one function so that
// `window.__lector` is its only global, and the function's result, "ok", is the script's
// completion value, which tells the app it loaded.

(() => {
  // A page injected twice keeps only the newest script.
  window.__lector?.destroy();

  // The blocks text is read from, and what disqualifies one (by ancestor, or by an
  // ancestor's class or id).
  const BLOCKS = "h1, h2, h3, h4, h5, h6, p, li, blockquote, dd";
  const SKIPPED =
    "nav, aside, footer, form, button, figure, script, style, noscript, [aria-hidden=true], [hidden]";
  const SKIPPED_NAMES =
    /(comment|related|share|social|newsletter|promo|subscribe|cookie|consent|banner|advert|sidebar|byline-share|paywall)/i;
  // Text inside these is never read: footnote markers, button labels, scripts and styles.
  const UNREAD = "script, style, noscript, sup, button";
  // A root with less paragraph text than this loses to the densest parent of paragraphs.
  const MIN_ROOT_TEXT = 500;
  // Titles that come before a name, so a sentence break just after one is a false break.
  const TITLE = /\b(?:Mr|Mrs|Ms|Mx|Dr|Prof|Rev|Gen|Col|Capt|Lt|Sgt|Gov|Sen|Rep)\.$/;
  // Line breaks, which the segmenter takes as sentence ends even mid-sentence.
  const LINE_BREAKS = /[\n\r\v\f\u0085\u2028\u2029]/g;
  // A sentence must have a letter or a digit to be read.
  const READABLE = /[\p{L}\p{N}]/u;

  /** A block's text, and where each of its text nodes starts in it. */
  interface Block {
    text: string;
    nodes: { node: Text; start: number }[];
  }

  /** A sentence and where it is: its block, and its offsets in the block's text. */
  interface Located {
    text: string;
    block: number;
    start: number;
    end: number;
  }

  const segmenter = new Intl.Segmenter("en", { granularity: "sentence" });

  function paragraphText(element: Element): number {
    let total = 0;
    for (const p of element.querySelectorAll("p")) total += (p.textContent ?? "").trim().length;
    return total;
  }

  /** The element holding the article: the article or main element with the most paragraph
   * text, or failing that the element that directly holds the most paragraph text. */
  function findRoot(): Element {
    let best: Element | null = null;
    let bestText = 0;
    for (const candidate of document.querySelectorAll("article, [role=main], main")) {
      const text = paragraphText(candidate);
      if (text > bestText) {
        best = candidate;
        bestText = text;
      }
    }
    if (best !== null && bestText >= MIN_ROOT_TEXT) return best;
    const byParent = new Map<Element, number>();
    for (const p of document.querySelectorAll("p")) {
      const parent = p.parentElement;
      if (parent !== null) {
        byParent.set(parent, (byParent.get(parent) ?? 0) + (p.textContent ?? "").trim().length);
      }
    }
    let dense: Element | null = null;
    let denseText = 0;
    for (const [element, text] of byParent) {
      if (text > denseText) {
        dense = element;
        denseText = text;
      }
    }
    return dense ?? document.body;
  }

  function visible(element: Element): boolean {
    if (element.getClientRects().length === 0) return false;
    const style = getComputedStyle(element);
    return style.visibility !== "hidden" && style.display !== "none";
  }

  function skipped(element: Element, root: Element): boolean {
    for (
      let at: Element | null = element;
      at !== null && at !== root.parentElement;
      at = at.parentElement
    ) {
      if (at.matches(SKIPPED)) return true;
      const names = `${typeof at.className === "string" ? at.className : ""} ${at.id}`;
      if (at !== root && SKIPPED_NAMES.test(names)) return true;
    }
    return false;
  }

  function readBlock(element: Element): Block {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT, {
      acceptNode: (node) =>
        node.parentElement === null || node.parentElement.closest(UNREAD) !== null
          ? NodeFilter.FILTER_REJECT
          : NodeFilter.FILTER_ACCEPT,
    });
    const nodes: Block["nodes"] = [];
    let text = "";
    for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
      nodes.push({ node: node as Text, start: text.length });
      text += (node as Text).data;
    }
    return { text, nodes };
  }

  /** The blocks to read, in page order: visible leaf blocks under the root, outside
   * anything skipped, led by the page's first visible h1 when the root has none. */
  function findBlocks(): Element[] {
    const root = findRoot();
    const blocks = [...root.querySelectorAll(BLOCKS)].filter(
      (element) =>
        element.querySelector(BLOCKS) === null &&
        visible(element) &&
        !skipped(element, root) &&
        (element.textContent ?? "").trim().length > 1,
    );
    if (!blocks.some((element) => element.tagName === "H1")) {
      const heading = [...document.querySelectorAll("h1")].find(visible);
      if (heading !== undefined && !root.contains(heading)) blocks.unshift(heading);
    }
    return blocks;
  }

  /** Where each sentence in the text starts and ends. Line breaks are segmented as spaces,
   * one character for one so the offsets hold, and a break just after a title is joined. */
  function sentenceSpans(text: string): [number, number][] {
    const spans: [number, number][] = [];
    let joinNext = false;
    for (const { segment, index } of segmenter.segment(text.replace(LINE_BREAKS, " "))) {
      const last = spans.at(-1);
      if (joinNext && last !== undefined) last[1] = index + segment.length;
      else spans.push([index, index + segment.length]);
      joinNext = TITLE.test(segment.trimEnd());
    }
    return spans;
  }

  function locateSentences(blocks: Block[]): Located[] {
    const sentences: Located[] = [];
    blocks.forEach((block, index) => {
      for (const [from, to] of sentenceSpans(block.text)) {
        const raw = block.text.slice(from, to);
        const text = raw.trim();
        if (!READABLE.test(text)) continue;
        const start = from + raw.length - raw.trimStart().length;
        sentences.push({ text, block: index, start, end: start + text.length });
      }
    });
    return sentences;
  }

  let sentences: Located[] = [];

  const lector: LectorPage = {
    token: null,
    init(request) {
      lector.token = request.token;
      sentences = locateSentences(findBlocks().map(readBlock));
      return { sentences: sentences.map((sentence) => ({ t: sentence.text, p: sentence.block })) };
    },
    destroy() {
      delete window.__lector;
    },
  };
  window.__lector = lector;
  return "ok";
})();
```

- [x] **Step 7: Run the gates.** `uv run` recompiles the page script first, since `page/**/*.ts` is one of uv's cache keys.

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `130 passed, 3 warnings`; `All checks passed!`; `37 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 6 files`

- [x] **Step 8: Commit (owner)** — `Find the article and split it into sentences on the page, keeping titles and line breaks inside a sentence`

## Task 3: Highlight the current sentence

The page's `tick`. It takes the app's state and highlights sentence `cur` through the CSS Custom Highlight API, styled from an adopted style sheet, and `destroy` removes both. This task also adds the look-don't-touch test. Its listener check passes trivially until Task 4 adds a listener, and from then on it guards that listener's removal.

- [x] **Step 1: Write the failing tests** in `tests/page/test_page_script.py`, as one write of the whole file:

```diff
@@ -30,10 +30,53 @@ def init(page: Page) -> Any:
     return page.evaluate("request => window.__lector.init(request)", {"token": TOKEN})
 
 
+def tick(page: Page, state: Any) -> Any:
+    return page.evaluate("state => window.__lector.tick(state)", state)
+
+
 def texts(answer: Any) -> list[str]:
     return [sentence["t"] for sentence in answer["sentences"]]
 
 
+def highlighted(page: Page) -> list[str] | None:
+    """The text of each range in Lector's highlight, or None when there's no highlight."""
+    return page.evaluate(
+        """() => {
+            const highlight = CSS.highlights.get("lector-sentence");
+            return highlight === undefined ? null : [...highlight].map((range) => range.toString());
+        }"""
+    )
+
+
+# What a page script could leave behind: the DOM, adopted style sheets, highlights, globals.
+SNAPSHOT = """() => ({
+    html: document.documentElement.outerHTML,
+    sheets: document.adoptedStyleSheets.length,
+    highlights: CSS.highlights.size,
+    globals: Object.getOwnPropertyNames(window).sort(),
+})"""
+
+# Records every event listener added and not yet removed, as window.__liveListeners().
+LISTENER_SPY = """() => {
+    const live = [];
+    const add = EventTarget.prototype.addEventListener;
+    const remove = EventTarget.prototype.removeEventListener;
+    const capture = (options) => typeof options === "boolean" ? options : Boolean(options?.capture);
+    EventTarget.prototype.addEventListener = function (type, listener, options) {
+        live.push({ target: this, type, listener, capture: capture(options) });
+        return add.call(this, type, listener, options);
+    };
+    EventTarget.prototype.removeEventListener = function (type, listener, options) {
+        const index = live.findIndex((entry) =>
+            entry.target === this && entry.type === type && entry.listener === listener
+            && entry.capture === capture(options));
+        if (index >= 0) live.splice(index, 1);
+        return remove.call(this, type, listener, options);
+    };
+    window.__liveListeners = () => live.map((entry) => entry.type);
+}"""
+
+
 def test_injecting_defines_the_page_and_completes_with_ok(page: Page) -> None:
     open_fixture(page, "article.html")
     assert inject(page) == "ok"
@@ -102,3 +145,56 @@ def test_destroy_removes_the_global(page: Page) -> None:
     init(page)
     page.evaluate("window.__lector.destroy()")
     assert page.evaluate("'__lector' in window") is False
+
+
+def test_tick_highlights_the_sentence_in_the_contract_example(page: Page) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    init(page)
+    tick(page, example("tick-state"))
+    assert highlighted(page) == ["She counted forty trees that still bore fruit."]
+
+
+def test_each_sentence_highlights_exactly_its_text(page: Page) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    sentences = texts(init(page))
+    for index, text in enumerate(sentences):
+        tick(page, {"cur": index})
+        assert highlighted(page) == [text]
+
+
+def test_a_current_sentence_outside_the_article_clears_the_highlight(page: Page) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    init(page)
+    tick(page, {"cur": 2})
+    tick(page, {"cur": 16})
+    assert highlighted(page) is None
+    tick(page, {"cur": 2})
+    tick(page, {"cur": -1})
+    assert highlighted(page) is None
+
+
+def test_tick_answers_no_commands_when_none_were_given(page: Page) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    init(page)
+    assert tick(page, {"cur": 0}) == []
+
+
+@pytest.mark.parametrize("injections", [1, 2])
+def test_the_page_is_left_as_it_was(page: Page, injections: int) -> None:
+    open_fixture(page, "article.html")
+    page.evaluate(LISTENER_SPY)
+    before = page.evaluate(SNAPSHOT)
+    for _ in range(injections):
+        inject(page)
+        init(page)
+        tick(page, {"cur": 3})
+    during = page.evaluate(SNAPSHOT)
+    assert during["html"] == before["html"]
+    assert (during["sheets"], during["highlights"]) == (before["sheets"] + 1, 1)
+    page.evaluate("window.__lector.destroy()")
+    assert page.evaluate(SNAPSHOT) == before
+    assert page.evaluate("window.__liveListeners()") == []
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/page -q`
Expected: `6 failed, 9 passed`, all six with `TypeError: window.__lector.tick is not a function`

- [x] **Step 3: Add `tick`, `TickState` and `Command` to `page/contract.d.ts`**, as one write of the whole file:

```diff
@@ -8,6 +8,8 @@ interface LectorPage {
   token: string | null;
   /** Finds the article and splits it into sentences. */
   init(request: InitRequest): InitAnswer;
+  /** Takes the app's state, and hands over the commands given since the last tick. */
+  tick(state: TickState): Command[];
   /** Removes everything the page script added, `window.__lector` included. */
   destroy(): void;
 }
@@ -29,3 +31,19 @@ interface PageSentence {
   t: string;
   p: number;
 }
+
+/** The app's state on each tick: the sentence to highlight. */
+interface TickState {
+  cur: number;
+}
+
+type Command =
+  | { cmd: "toggle" }
+  | { cmd: "next" }
+  | { cmd: "prev" }
+  | { cmd: "nextPara" }
+  | { cmd: "prevPara" }
+  | { cmd: "speed"; delta: number }
+  | { cmd: "jump"; i: number }
+  | { cmd: "setSpeed"; value: number }
+  | { cmd: "voice"; voice: string };
```

- [x] **Step 4: Implement** in `page/page_script.ts`, as one write of the whole file:

```diff
@@ -1,8 +1,8 @@
 // The page script Lector injects into the Safari tab it reads. It finds the article in the
-// live DOM and splits it into sentences. It changes nothing in the page's DOM, and `destroy`
-// removes everything it added. Everything sits inside one function so that
-// `window.__lector` is its only global, and the function's result, "ok", is the script's
-// completion value, which tells the app it loaded.
+// live DOM, splits it into sentences, and highlights the one being read. It changes nothing
+// in the page's DOM, and `destroy` removes everything it added. Everything sits inside one
+// function so that `window.__lector` is its only global, and the function's result, "ok",
+// is the script's completion value, which tells the app it loaded.
 
 (() => {
   // A page injected twice keeps only the newest script.
@@ -42,6 +42,13 @@
 
   const segmenter = new Intl.Segmenter("en", { granularity: "sentence" });
 
+  // The current sentence is drawn through the CSS Custom Highlight API, styled from an
+  // adopted style sheet, so neither touches the page's DOM.
+  const HIGHLIGHT = "lector-sentence";
+  const style = new CSSStyleSheet();
+  style.replaceSync(`::highlight(${HIGHLIGHT}) { background-color: rgba(255, 214, 10, 0.3); }`);
+  document.adoptedStyleSheets = [...document.adoptedStyleSheets, style];
+
   function paragraphText(element: Element): number {
     let total = 0;
     for (const p of element.querySelectorAll("p")) total += (p.textContent ?? "").trim().length;
@@ -160,16 +167,56 @@
     return sentences;
   }
 
+  // The article as `init` found it, and the sentence highlighted now (-1 for none).
+  let blocks: Block[] = [];
   let sentences: Located[] = [];
+  let highlighted = -1;
+
+  /** The text node and offset where a block's text offset falls. An end offset that falls
+   * where one node meets the next stays in the earlier node, so a range ends where its text
+   * does rather than at the start of whatever follows. */
+  function position(block: Block, offset: number, isEnd: boolean): [Text, number] {
+    for (let index = block.nodes.length - 1; index >= 0; index--) {
+      const { node, start } = block.nodes[index];
+      if (isEnd ? start < offset : start <= offset) {
+        return [node, Math.min(offset - start, node.data.length)];
+      }
+    }
+    return [block.nodes[0].node, 0];
+  }
+
+  function rangeOf(sentence: Located): Range {
+    const block = blocks[sentence.block];
+    const range = document.createRange();
+    range.setStart(...position(block, sentence.start, false));
+    range.setEnd(...position(block, sentence.end, true));
+    return range;
+  }
+
+  function highlight(index: number): void {
+    if (index === highlighted) return;
+    highlighted = index;
+    const sentence = sentences[index];
+    if (sentence === undefined) CSS.highlights.delete(HIGHLIGHT);
+    else CSS.highlights.set(HIGHLIGHT, new Highlight(rangeOf(sentence)));
+  }
 
   const lector: LectorPage = {
     token: null,
     init(request) {
       lector.token = request.token;
-      sentences = locateSentences(findBlocks().map(readBlock));
+      blocks = findBlocks().map(readBlock);
+      sentences = locateSentences(blocks);
+      highlighted = -1;
       return { sentences: sentences.map((sentence) => ({ t: sentence.text, p: sentence.block })) };
     },
+    tick(state) {
+      highlight(state.cur);
+      return [];
+    },
     destroy() {
+      CSS.highlights.delete(HIGHLIGHT);
+      document.adoptedStyleSheets = document.adoptedStyleSheets.filter((sheet) => sheet !== style);
       delete window.__lector;
     },
   };
```

- [x] **Step 5: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `136 passed, 3 warnings`; `All checks passed!`; `37 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 6 files`

- [x] **Step 6: Commit (owner)** — `Highlight the current sentence on each tick, styled from an adopted style sheet so the page's DOM is untouched`

## Task 4: The ⌥-keys become commands

A capture-phase `keydown` listener queues each ⌥-key's command, and `tick` hands the queue over and empties it. The seven commands the keys make become the `tick-answer.json` example, and Python parses them back into session commands.

- [x] **Step 1: Write the example the page produces**, `tests/contract/tick-answer.json` (new):

```json
[
  { "cmd": "toggle" },
  { "cmd": "next" },
  { "cmd": "prev" },
  { "cmd": "nextPara" },
  { "cmd": "prevPara" },
  { "cmd": "speed", "delta": 0.05 },
  { "cmd": "speed", "delta": -0.05 }
]
```

- [x] **Step 2: Write the failing tests** in `tests/page/test_page_script.py`, as one write of the whole file:

```diff
@@ -5,8 +5,16 @@ from typing import Any
 import pytest
 from playwright.sync_api import Page
 
+from lector.core.session import (
+    ChangeSpeed,
+    NextParagraph,
+    NextSentence,
+    PreviousParagraph,
+    PreviousSentence,
+    Toggle,
+)
 from lector.safari import page_script
-from lector.safari.contract import parse_init
+from lector.safari.contract import parse_commands, parse_init
 
 FIXTURES = Path(__file__).parent / "fixtures"
 CONTRACT = Path(__file__).parents[1] / "contract"
@@ -48,6 +56,18 @@ def highlighted(page: Page) -> list[str] | None:
     )
 
 
+# The ⌥-keys, in the order of the commands in the tick-answer example.
+ALT_KEYS = [
+    "Alt+Space",
+    "Alt+ArrowRight",
+    "Alt+ArrowLeft",
+    "Alt+ArrowDown",
+    "Alt+ArrowUp",
+    "Alt+Equal",
+    "Alt+Minus",
+]
+
+
 # What a page script could leave behind: the DOM, adopted style sheets, highlights, globals.
 SNAPSHOT = """() => ({
     html: document.documentElement.outerHTML,
@@ -198,3 +218,90 @@ def test_the_page_is_left_as_it_was(page: Page, injections: int) -> None:
     page.evaluate("window.__lector.destroy()")
     assert page.evaluate(SNAPSHOT) == before
     assert page.evaluate("window.__liveListeners()") == []
+
+
+def test_the_alt_keys_give_the_commands_in_the_contract_example(page: Page) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    init(page)
+    for key in ALT_KEYS:
+        page.keyboard.press(key)
+    answer = tick(page, {"cur": 0})
+    assert answer == example("tick-answer")
+    assert parse_commands(json.dumps(answer)) == (
+        Toggle(),
+        NextSentence(),
+        PreviousSentence(),
+        NextParagraph(),
+        PreviousParagraph(),
+        ChangeSpeed(0.05),
+        ChangeSpeed(-0.05),
+    )
+
+
+def test_tick_hands_each_command_over_once(page: Page) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    init(page)
+    page.keyboard.press("Alt+ArrowRight")
+    assert tick(page, {"cur": 0}) == [{"cmd": "next"}]
+    assert tick(page, {"cur": 0}) == []
+
+
+@pytest.mark.parametrize(
+    "key",
+    [
+        "ArrowRight",
+        "Alt+Shift+ArrowRight",
+        "Alt+Meta+ArrowRight",
+        "Alt+Control+ArrowRight",
+        "Alt+KeyA",
+    ],
+)
+def test_other_keys_give_no_command(page: Page, key: str) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    init(page)
+    page.keyboard.press(key)
+    assert tick(page, {"cur": 0}) == []
+
+
+@pytest.mark.parametrize("field", ["input", "textarea", "select", "[contenteditable]"])
+def test_alt_keys_in_a_text_field_give_no_command(page: Page, field: str) -> None:
+    page.set_content(
+        "<p>Text to read.</p><input><textarea></textarea>"
+        "<select><option>One</option></select><div contenteditable>Editable.</div>"
+    )
+    inject(page)
+    init(page)
+    page.focus(field)
+    page.keyboard.press("Alt+ArrowRight")
+    assert tick(page, {"cur": 0}) == []
+
+
+def test_holding_an_alt_key_gives_one_command(page: Page) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    init(page)
+    page.keyboard.down("Alt")
+    for _ in range(3):
+        page.keyboard.down("ArrowRight")
+    page.keyboard.up("ArrowRight")
+    page.keyboard.up("Alt")
+    assert tick(page, {"cur": 0}) == [{"cmd": "next"}]
+
+
+def test_an_alt_key_reaches_the_page_with_its_default_prevented(page: Page) -> None:
+    # Prevented, so Safari doesn't also scroll the page on ⌥↓; not stopped, so the page's
+    # own listeners still see the key.
+    open_fixture(page, "article.html")
+    page.evaluate(
+        "window.addEventListener('keydown', (event) => {"
+        " window.prevented = event.defaultPrevented; })"
+    )
+    inject(page)
+    init(page)
+    page.keyboard.press("Alt+ArrowDown")
+    assert page.evaluate("window.prevented") is True
+    page.keyboard.press("Alt+KeyA")
+    assert page.evaluate("window.prevented") is False
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest tests/page -q`
Expected: `4 failed, 24 passed`. Two fail with `assert [] == [{'cmd': 'next'}]`, one with the example's commands against `[]`, and one with `assert False is True` (no default prevented). The other-key and text-field tests pass vacuously until keys exist; the mutations above show they catch a missing check.

- [x] **Step 4: Implement** in `page/page_script.ts`, as one write of the whole file:

```diff
@@ -1,8 +1,9 @@
 // The page script Lector injects into the Safari tab it reads. It finds the article in the
-// live DOM, splits it into sentences, and highlights the one being read. It changes nothing
-// in the page's DOM, and `destroy` removes everything it added. Everything sits inside one
-// function so that `window.__lector` is its only global, and the function's result, "ok",
-// is the script's completion value, which tells the app it loaded.
+// live DOM, splits it into sentences, highlights the one being read, and queues the ⌥-key
+// commands for the app's next tick. It changes nothing in the page's DOM, and `destroy`
+// removes everything it added. Everything sits inside one function so that
+// `window.__lector` is its only global, and the function's result, "ok", is the script's
+// completion value, which tells the app it loaded.
 
 (() => {
   // A page injected twice keeps only the newest script.
@@ -167,6 +168,44 @@
     return sentences;
   }
 
+  // The ⌥-keys, by physical key, since ⌥ changes the character a key types on a Mac.
+  const KEY_COMMANDS = new Map<string, Command>([
+    ["Space", { cmd: "toggle" }],
+    ["ArrowRight", { cmd: "next" }],
+    ["ArrowLeft", { cmd: "prev" }],
+    ["ArrowDown", { cmd: "nextPara" }],
+    ["ArrowUp", { cmd: "prevPara" }],
+    ["Equal", { cmd: "speed", delta: 0.05 }],
+    ["Minus", { cmd: "speed", delta: -0.05 }],
+  ]);
+  // Where the ⌥-keys keep their usual meaning, such as moving by word.
+  const TEXT_FIELDS = "input, textarea, select";
+
+  // Commands given since the last tick.
+  let queued: Command[] = [];
+
+  function inTextField(event: KeyboardEvent): boolean {
+    // The element the key went to, even inside a shadow root.
+    const target = event.composedPath()[0];
+    return (
+      target instanceof HTMLElement &&
+      (target.isContentEditable || target.closest(TEXT_FIELDS) !== null)
+    );
+  }
+
+  /** Queues the command for an ⌥-key, unless another modifier is held, the key is
+   * repeating, or it was typed into a text field. Safari's own action for the key is
+   * prevented; the page's listeners still see it. */
+  function onKeyDown(event: KeyboardEvent): void {
+    if (!event.altKey || event.metaKey || event.ctrlKey || event.shiftKey || event.repeat) return;
+    const command = KEY_COMMANDS.get(event.code);
+    if (command === undefined || inTextField(event)) return;
+    event.preventDefault();
+    queued.push(command);
+  }
+
+  document.addEventListener("keydown", onKeyDown, true);
+
   // The article as `init` found it, and the sentence highlighted now (-1 for none).
   let blocks: Block[] = [];
   let sentences: Located[] = [];
@@ -212,9 +251,12 @@
     },
     tick(state) {
       highlight(state.cur);
-      return [];
+      const given = queued;
+      queued = [];
+      return given;
     },
     destroy() {
+      document.removeEventListener("keydown", onKeyDown, true);
       CSS.highlights.delete(HIGHLIGHT);
       document.adoptedStyleSheets = document.adoptedStyleSheets.filter((sheet) => sheet !== style);
       delete window.__lector;
```

- [x] **Step 5: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `149 passed, 3 warnings`; `All checks passed!`; `37 files already formatted`; `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 6 files`

- [x] **Step 6: Commit (owner)** — `Queue the ⌥-key commands on the page and hand them over on each tick`

## Task 5: Close out the slice

- [x] Review the slice's diffs end to end (agent)
- [x] Amend the spec (agent): §4.1's contract to the trimmed messages, the four examples and `ContractError`; §4.2 invariant 7 to the adopted style sheet; §9's page-script questions as settled (M3, T1); and the roadmap's open question on renaming `window.__listen` as answered.
- [x] Record in AGENTS.md's stack notes (agent): `Intl.Segmenter` breaks at line breaks and after titles; TypeScript 7 has no `outFile`; page tests inject with indirect `eval`, not `add_script_tag`.
- [x] Re-home (agent), in the slice index:
  - **Tick-shell slice:** a `ContractError` from `parse_commands` ends the reading with its message, as `SynthesisError` does; the tick sends `TickState(reading.current)`.
  - **Bridge slice:** call `init` with `InitRequest(token).to_json()` and `tick` with `TickState(...).to_json()`; read the answers with `parse_init` and `parse_commands`; have the wrapper compare `__lector.token`; end with a one-line message when `parse_init` finds no sentences, since `session.start` refuses an empty reading; check the adopted sheet, the highlight and the keys in the real-Safari smoke test.
  - **Any-article phase:** `<br>` inside a block; abbreviations that can end a sentence (St., Jr., No., vs.), judged on the corpus; a page that changes after `init`; a mid-sentence footnote marker under the highlight.
- [x] Write the slice index's Result note and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase1-slice5-page-script`

## Done when

All gates are green: `uv run pytest` at 149 passed (39 in `tests/safari/test_contract.py`, 28 in `tests/page/test_page_script.py`), ruff 37 files, Biome 6 files. The page script finds the 16 sentences of the article fixture and the 6 of the no-article fixture; highlights each sentence's exact text; turns every ⌥-key into its command and ignores the keys it should; and leaves the DOM, style sheets, highlights, globals and listeners as they were, after one injection or two. The four contract examples are each produced by one side and consumed by the other.

## Self-review

- **Spec coverage:** the spec's page-script and contract items (§4.1 Inject, Init, Tick, Commands, Destroy; §4.2 invariant 7; §6 page-script and contract testing) map to Tasks 1–4, with C1 trimming §4.1's fields. The index's tests: sentence and paragraph counts (Task 2), highlight ranges for a given `cur` (Task 3), each ⌥-key's command (Task 4), the DOM before and after (Task 3), and both sides handling every example (Tasks 1–4, as C3 and D3). The items re-homed here from the session slice are both covered: NaN and range checks (Task 1, D2) and paragraph adjacency (Task 2, D4).
- **Placeholder scan:** every step carries its exact code, extracted from the scratch commits. Every `Expected:` was observed.
- **Name consistency:** `lector-sentence` is the highlight's name in the script and in the tests. The JSON field names (`token`, `sentences`, `t`, `p`, `cur`, `cmd`, `delta`, `i`, `value`, `voice`) match across `contract.d.ts`, `contract.py` and the examples. The Python `TickState.current` serializes as `cur`.
- **Deferred, with homes:** see Task 5's re-homing list and the Review focus.
