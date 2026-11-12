# Lector Phase 1 · Slice 8 — Close-out: Implementation Plan

This slice walks the phase's exit criteria against the running system, chaining operations from different slices, and fixes what the walk finds. It adds one piece of code before the walk: `scripts/check_offline.py`, which runs `lector read` with a Python audit hook that lists every hostname lookup and connection, for exit criterion 5. Everything else the walk turns up arrives as added tasks after Task 3, and the last task closes the phase. Nothing for the any-article phase is built here.

Source of truth for the design is [the spec](../specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md) §8 (exit criteria) and §4.3 (who runs what); the slice's scope is the Slice 8 entry in [the index](2026-11-07-lector-phase1-slices.md).

Branch: `phase1-slice8-close-out`, off `main` at `09a5b44`.

## Global constraints

- **Files touched, and only these:** `scripts/check_offline.py` (new) and `tests/test_check_offline.py` (new), plus whatever files the fix tasks the walk adds name. The agent edits and commits the docs: this plan, the slice index, the spec, the roadmap, the README and `AGENTS.md`.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`). Each task that changes code is its own commit, and the commit is the owner's.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in plan order.
- **No dependency added, and `uv.lock` doesn't change.** No permission-file changes: both new paths sit under `scripts/` and `tests/`, which both files already gate.
- **The walk is the owner's**, in their own Safari on the test article, with sound (spec §4.3). The agent's part is to watch the reading's processes with `lsof` (per-command approval), to rerun the smoke script in a window of its own once the owner says Safari is free, and to record what the owner reports.

## Decisions made before planning

Agreed with the owner on 2026-11-12, on the agent's recommendations.

1. **O1. Exit criterion 5 is checked twice: from inside the process and from outside.** `scripts/check_offline.py` runs `lector read` with a Python audit hook that records every hostname lookup (`socket.getaddrinfo` and its siblings) and every connection or send on an internet socket, however brief, and reports them when the reading ends; it exits 1 if there were any. While it runs, the agent polls `lsof` against the `uv run` process and its Python every 0.2 s, which would see a connection made by native code, though it could miss one that opens and closes between polls. The script is committed, not a one-off, because the roadmap's offline thread says every phase that adds a dependency re-checks it. Rejected: `lsof` alone (misses a brief connection); a one-liner in this plan (each later phase would write it again).
2. **O2. What happens to the walk's findings.** Anything that breaks an exit criterion gets a fix here, as an added TDD task. A design-level judgement (the wait after a skip, the click on pause or stop, the highlight's one-tick lag, the wait after Ctrl-C) is decided one by one: the agent writes up the options and the owner chooses between fixing it here and re-homing it to a named later phase.
3. **W1. Five runs, one per ending, each chaining keys from different slices** (the agent's proposal, for sign-off with this plan). A reading can end five ways (the last sentence, Ctrl-C, a reload, a navigation, a closed tab), so five runs is the fewest that walks every ending; each also carries part of the keys, the change modes and the judgements, so no run repeats another's check. Run 1, the longest, is also the offline check.
4. **W2. "The page is left as it was" is checked in Safari's JavaScript console**, with one expression before the reading and the same after it: `[typeof window.__lector, CSS.highlights.size, document.adoptedStyleSheets.length]`. It reads the three things a page script could leave behind (the global, the highlight, the style sheet), which is what the smoke script checks in its own window. The owner types it, since it's the owner's Safari.

### Deviations found in scratch, disclosed here

- **D1. `scripts/` isn't type-checked.** `basedpyright` checks `src`, `tests` and `hatch_build.py` only, so `scripts/check_offline.py` is linted and formatted by ruff but not type-checked, like `scripts/smoke_safari.py` and `scripts/listen.py` before it. Its logic is tested through `tests/test_check_offline.py`, which is checked. Not changed here: widening `basedpyright`'s `include` would put two existing scripts under it as well, which is a separate change.
- **D2. The poller matches the command line's start.** A first draft of the `lsof` poller searched with `pgrep -f 'scripts/check_offline[.]py'`, and in scratch it caught the agent's own shell, whose command line mentioned the script. The poller below matches only a command line that starts `uv run scripts/check_offline.py` or `…python… scripts/check_offline.py`.

Names introduced here: in `scripts/check_offline.py`, `network_use`, `watch`, `read_front_tab`, `LOOKUPS`, `SENDS`, `INTERNET`.

## What was verified before this plan was written

Task 1's code was applied to a disposable copy of the repo at `09a5b44` and run there: an archive of `HEAD` plus the gitignored `wheels/`, then `npm ci`, then `uv sync` with `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`. The test file was applied and seen red before the script. The code blocks below are copied from that copy. **One translation:** `ruff format --check` counts Markdown files, and this plan file post-dates the scratch base, so the real tree reads one higher than scratch (scratch 51 → real 52).

Specifically checked, rather than assumed:

- **Which audit events Python 3.15 raises**, by a probe recording every `socket.*` event:

  | What the probe did | Events raised |
  | --- | --- |
  | `socket.getaddrinfo("127.0.0.1", 80)` | `socket.getaddrinfo ('127.0.0.1', 80, 0, 0, 0)` |
  | `socket.create_connection` to a local listener | `socket.getaddrinfo`, `socket.__new__`, `socket.connect` with the socket first, `family` 2 |
  | `socket.socketpair()` | `socket.__new__` three times, `family` 1; no `connect` |
  | A Unix socket's `connect` | `socket.connect`, `family` 1 |
  | A raw `_socket.socket`'s `connect` | `socket.connect`, `family` 2 (its `socket.__new__` gives -1 as the family argument, but the object's own `family` is right) |

  So `network_use` reads the family from the socket object, not from `socket.__new__`'s arguments.
- **A real Kokoro load and one sentence under `watch`, without Safari:** `No network use.`, exit 0.
- **The same with the bridge slice's real leak planted** (D4 there: `huggingface_hub`'s constants imported before `KokoroSynth` sets `HF_HUB_OFFLINE`), with connections refused by a second hook: `Network use (4):`, four `socket.getaddrinfo ('huggingface.co', 443, 0, 1, 0)` lines, exit 1. Four lookups, as the bridge slice recorded. A bare `import huggingface_hub` didn't leak, since it loads its submodules lazily, so the plant has to import `huggingface_hub.constants`.
- **The `lsof` poller**, run against a stand-in at `scripts/check_offline.py` that holds a local TCP connection for 1.5 s: it found both the `uv run` process and its Python, listed the listener and the established connection, and ended when they did. `uv run` stays as the parent of the Python it starts, so both are watched.
- **The session's rules behind the walk's expectations**, read from `lector.core.session`: a skip while paused moves the sentence and stays paused; a speed change in `"now"` mode while paused restarts the sentence and stays paused; ⌥← at the first sentence and ⌥↓ in the last paragraph do nothing but restart or nothing; the status line's arrow shows only while the loaded sentence's speed differs from the setting. The player stays paused when new audio is loaded (`test_a_paused_player_stays_paused_when_new_audio_is_loaded`), so resuming after a skip starts the new sentence from its start.
- **The gates in scratch:** `228 passed, 3 warnings`, ruff clean, `51 files already formatted`, basedpyright `0 errors`, tsc clean, Biome `Checked 6 files`.

---

## Task 1: The offline check

A script that runs `lector read` exactly as the owner would, but with an audit hook recording every reach for the network, so exit criterion 5 can be checked during a real reading, and re-checked by later phases that add dependencies. The hook goes in before `lector.cli` is imported, so nothing lector loads goes unwatched. An audit hook can't be removed, so the tests that run `watch` do it in a fresh interpreter.

- [x] **Step 1: Write the failing test** in `tests/test_check_offline.py`

```python
"""scripts/check_offline.py: what counts as network use, and what a watched run reports."""

import importlib.util
import socket
import subprocess
import sys
from pathlib import Path
from types import ModuleType

SCRIPT = Path(__file__).parents[1] / "scripts" / "check_offline.py"
# A run watched in a fresh interpreter, since an audit hook can't be removed once added.
# It does BODY, then answers 130, as `lector read` does after Ctrl-C.
WATCHED = """\
import importlib.util, socket, sys
spec = importlib.util.spec_from_file_location("check_offline", sys.argv[1])
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)
def run():
    BODY
    return 130
sys.exit(script.watch(run))
"""


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_offline", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_watched(body: str) -> subprocess.CompletedProcess[str]:
    code = WATCHED.replace("BODY", body)
    return subprocess.run([sys.executable, "-c", code, str(SCRIPT)], capture_output=True, text=True)


def test_a_hostname_lookup_is_network_use() -> None:
    use = load_script().network_use("socket.getaddrinfo", ("huggingface.co", 443, 0, 1, 6))
    assert use is not None and "huggingface.co" in use


def test_a_connection_to_an_internet_address_is_network_use() -> None:
    with socket.socket(socket.AF_INET6) as sock:
        use = load_script().network_use("socket.connect", (sock, ("::1", 443, 0, 0)))
    assert use is not None and "443" in use


def test_a_connection_to_a_local_socket_is_not() -> None:
    with socket.socket(socket.AF_UNIX) as sock:
        assert load_script().network_use("socket.connect", (sock, "/tmp/x.sock")) is None


def test_making_or_binding_a_socket_is_not() -> None:
    script = load_script()
    with socket.socket(socket.AF_INET) as sock:
        assert script.network_use("socket.__new__", (sock, 2, 1, 0)) is None
        assert script.network_use("socket.bind", (sock, ("127.0.0.1", 0))) is None
    assert script.network_use("open", ("notes.txt", "r", 0)) is None


def test_a_run_that_uses_the_network_is_reported_and_fails() -> None:
    result = run_watched("socket.getaddrinfo('127.0.0.1', 443)")
    assert result.returncode == 1
    lines = result.stdout.splitlines()
    assert lines[0].startswith("Watching process ")
    assert lines[1] == "Network use (1):"
    assert "127.0.0.1" in lines[2]


def test_a_run_that_does_not_keeps_its_own_exit_status() -> None:
    result = run_watched("socket.socketpair()")
    assert result.returncode == 130
    assert result.stdout.splitlines()[1:] == ["No network use."]
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/test_check_offline.py -q`
Expected: FAIL, `6 failed`: four `FileNotFoundError`s for `scripts/check_offline.py`, and the two watched runs failing on their output (`IndexError` and `assert 1 == 130`)

- [x] **Step 3: Implement** in `scripts/check_offline.py`

```python
"""Check that a warm `lector read` uses no network, during a real reading.

    uv run scripts/check_offline.py [lector read's options]

Runs `lector read` on the front Safari tab with a Python audit hook that sees every
hostname lookup and every connection the process makes, however brief, and lists them
when the reading ends. It exits 1 if there were any, and with `lector read`'s own status
otherwise. It prints its process id first, so `lsof` can watch the same process from
outside for anything native code does.
"""

import os
import socket
import sys
from collections.abc import Callable

# Audit events that look up a name or an address.
LOOKUPS = (
    "socket.getaddrinfo",
    "socket.gethostbyname",
    "socket.gethostbyaddr",
    "socket.getnameinfo",
)
# Audit events that reach an address, raised with the socket as their first argument.
SENDS = ("socket.connect", "socket.sendto", "socket.sendmsg")
INTERNET = (socket.AF_INET, socket.AF_INET6)


def network_use(event: str, args: tuple[object, ...]) -> str | None:
    """Describe an audit event that uses the network, or answer None. A connection to a
    local (Unix) socket isn't network use."""
    if event in LOOKUPS:
        return f"{event} {args!r}"
    if event in SENDS and getattr(args[0], "family", None) in INTERNET:
        return f"{event} {args[1]!r}"
    return None


def watch(run: Callable[[], int]) -> int:
    """Call `run` with every use of the network recorded, then report them. Answers 1 if
    there were any, otherwise `run`'s own status."""
    seen: list[str] = []

    def record(event: str, args: tuple[object, ...]) -> None:
        use = network_use(event, args)
        if use is not None:
            seen.append(use)

    # An audit hook can't be removed: it watches this process until it exits.
    sys.addaudithook(record)
    print(f"Watching process {os.getpid()} for network use.", flush=True)
    status = run()
    if not seen:
        print("No network use.")
        return status
    print(f"Network use ({len(seen)}):")
    for use in seen:
        print(f"  {use}")
    return 1


def read_front_tab() -> int:
    # Imported once the hook is in place, so nothing lector imports goes unwatched.
    from lector.cli import main

    return main(["read", *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(watch(read_front_tab))
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `228 passed, 3 warnings`; ruff clean; `52 files already formatted`; basedpyright `0 errors`; tsc clean; Biome `Checked 6 files`

- [x] **Step 5: Commit (owner)** — `Add a script that runs lector read with an audit hook and lists every network lookup or connection it makes`

## Task 2: The criteria the agent checks

Exit criteria 6 and 7 are the agent's, and the smoke script confirms in real Safari that nothing has moved since the bridge slice. This task changes nothing.

- [x] **Step 1: Criterion 6, the import boundary** (agent)

Run: `uv run pytest tests/test_import_boundary.py -q`
Expected: `1 passed`

- [x] **Step 2: Criterion 7, the gates** (agent): Task 1's Step 4 run, on the committed tree.

- [x] **Step 3: The smoke script** (agent, once the owner says Safari is free; it opens and closes its own window, silently)

Run: `uv run scripts/smoke_safari.py`
Expected: six `ok:` lines, ending `Smoke test passed.`, and no window left open. Observed 2026-11-12: all six, the silent reading `5.5 s, 133 ticks, Safari's answer p50 3.1 ms, max 32.6 ms`. Criteria 6 and 7 held on the tree with Task 1 committed (`228 passed`, the import-boundary test among them).

## Task 3: The walk (owner, with the agent watching the network)

Five runs in the owner's Safari, one per way a reading ends. Each starts the same way:

- the test article (`https://www.equator.org/articles/arundhati-roy-artificial-intelligence`), freshly loaded, as the current tab of Safari's front window;
- the command run from the repo's root in a terminal window, not a Safari tab;
- once the status line appears, a click on the article's text (not a link) so the page has the keys;
- after it ends, `echo $?` for the exit status.

For the page check (W2), open the JavaScript console on the article (Develop ▸ Show JavaScript Console) and keep the expression to hand:

```js
[typeof window.__lector, CSS.highlights.size, document.adoptedStyleSheets.length]
```

On a freshly loaded article it gives `["undefined", 0, k]`; note `k`. "Left as it was" means the same three values afterwards. Click back on the article before pressing keys, or they go to the console.

**Judgements** the earlier slices handed to this walk, marked ◆ where they come up: the click when the audio cuts on pause or stop; the highlight trailing a key by up to one 40 ms tick; the wait before speech after a skip that lands while Kokoro is making a sentence (about 3 s at worst, for a very long one); the wait for the prompt after Ctrl-C, which waits for the sentence being made.

- [x] **Run 1: the offline check, `"next"` mode, and a reload** (criteria 1, 2, 3, 4 on reload, 5)

  Before it, the agent starts the poller in the background (per-command approval), from a file it writes to its scratch directory:

  ```zsh
  # The `uv run` process and the Python it starts, matched from the start of their command
  # lines so no shell that merely mentions the script is caught.
  WATCHED='^(uv run |[^ ]*[Pp]ython[0-9.]* )scripts/check_offline[.]py'
  until pgrep -qf "$WATCHED"; do sleep 0.2; done
  pgrep -lf "$WATCHED"
  while PIDS=$(pgrep -f "$WATCHED" | paste -sd, -); [ -n "$PIDS" ]; do
    lsof -nP -a -i -p "$PIDS" 2>/dev/null | tail -n +2
    sleep 0.2
  done | sort | uniq -c
  echo "Process ended. Any connection seen is listed above."
  ```

  Then the owner runs `uv run scripts/check_offline.py` and:

  1. It prints `Watching process … for network use.` and `Found N sentences. Loading the voice…` within a second.
  2. **Criterion 1:** when the load ends the status line appears (`sentence 1 of N · 1.00× · af_heart`), and speech starts about a second after it.
  3. **Criterion 2:** for three or four sentences, the highlight moves to each sentence as it begins.
  4. ⌥Space mid-sentence: the audio stops ◆, and the status line ends `· paused`.
  5. ⌥= twice, still paused: the status line reads `1.00× → 1.10×`.
  6. ⌥↑ twice, still paused: the highlight and the status line go back to the first sentence of the previous paragraph, still `paused`, and the speed reads `1.10×` with no arrow (a new sentence is made at the new speed).
  7. ⌥Space: it resumes from that sentence's start, faster.
  8. ⌥→: the next sentence at once ◆. Then ⌥← within a second: back to the sentence before. Then wait three seconds into a sentence and ⌥←: the same sentence restarts and the number doesn't change (criterion 3, the 1.5 s rule).
  9. ⌥− mid-sentence: the status line reads `1.10× → 1.05×`, the sentence finishes at 1.10×, and the arrow goes as the next one starts at 1.05× (criterion 3, `"next"` mode).
  10. Hold ⌥→ for a second: the number moves by one, not many.
  11. ⌥↓ five times quickly: five paragraphs on, then speech ◆ (the wait after a skip).
  12. ⌘R mid-sentence (criterion 4, reload): the audio stops, the terminal prints `The page went away.` then `No network use.`, the exit status is 0, and the reloaded page has no highlight.
  13. **Criterion 5:** `No network use.` from the script, and the agent reports what the poller listed (nothing, if it holds).

- [x] **Run 2: `--changes now`, and a navigation** (criteria 3 in `"now"` mode, 4 on navigation)

  `uv run lector read --changes now --speed 1.2`

  1. The status line reads `sentence 1 of N · 1.20× · af_heart`.
  2. ⌥− mid-sentence: the sentence restarts at once at 1.15×, and the status line shows `1.15×` with no arrow.
  3. ⌥Space, then ⌥= while paused: still `paused`, the same sentence number, `1.20×`. ⌥Space: the sentence plays from its start at 1.20×.
  4. Wait three seconds into a sentence, then ⌥←: it restarts (the same rule in both modes).
  5. Navigate the tab elsewhere mid-sentence: a link in the article that opens in the same tab, or ⌘L and another address. The audio stops, `The page went away.`, exit status 0, and the new page has no highlight.

- [x] **Run 3: to the last sentence** (criterion 4 at the end, the page left as it was, both ends of the article)

  Console first: note the expression's answer. Then `uv run lector read`.

  1. In the first second of sentence 1, ⌥←, then ⌥↑: each restarts sentence 1, since nothing comes before it.
  2. ⌥↓ until the number stops moving (the last paragraph); one more ⌥↓ changes nothing.
  3. ⌥→ to the last sentence; one more ⌥→ changes nothing.
  4. The last sentence plays to its end: `Finished.`, exit status 0, no highlight.
  5. Console: the same answer as before the run.

- [x] **Run 4: Ctrl-C, during the load and during the reading** (criterion 4 on Ctrl-C)

  1. `uv run lector read`, and Ctrl-C while it says `Loading the voice…`: `Stopped.`, exit status 130, and the console gives the same answer as before.
  2. `uv run lector read`; once it's speaking, ⌥↓ three times quickly, then Ctrl-C at once (Kokoro is likely busy with the new sentences): the audio stops ◆, `Stopped.` ◆ (the wait for the prompt), exit status 130, and the console gives the same answer as before.

- [x] **Run 5: closing the tab** (criterion 4 on closing)

  With the article in a window that has other tabs, `uv run lector read`; once it's speaking, ⌘W: the audio stops, `The page went away.`, exit status 0. (A closed window was walked by the smoke script in the bridge slice.)

- [x] **Record the walk** (agent): fill in the table below from the owner's reports, then commit this plan.

| Run | What | Result |
| --- | --- | --- |
| 1 | Criteria 1, 2, 3 (`"next"`), 4 (reload), 5 | Holds (2026-11-12, redo after a first run stopped at sentence 7). Every key and the 1.5 s rule behaved as written; a speed change in `"next"` mode waited for the next sentence; a held ⌥→ moved one; a reload printed `The page went away.` and `No network use.`, exit 0, console `["undefined", 0, 0]`. The poller saw both processes and no connection. |
| 2 | Criteria 3 (`"now"`), 4 (navigation) | Holds (2026-11-12). Everything behaved as written: `--changes now` restarted the sentence at once, a speed change while paused kept it paused, the 1.5 s rule held, and navigating away printed `The page went away.`, exit 0, no highlight. |
| 3 | Criterion 4 (last sentence), the page left as it was, both ends | Holds (2026-11-12), on a different article (`https://slate.com/technology/2026/11/2026-midterms-big-tech-backlash.html`), because the test article shows a paywall pop-up once enough of it has been read, so its end couldn't be reached. Both ends of the article did nothing or restarted as written, the last sentence ended with `Finished.`, exit 0, no highlight, and the console read the same before and after. |
| 4 | Criterion 4 (Ctrl-C, twice), the page left as it was | Holds (2026-11-12). Both Ctrl-Cs, during the load and mid-reading with three quick ⌥↓ before it, gave `Stopped.` and the page was as it was; the owner reported everything as expected. |
| 5 | Criterion 4 (closing the tab) | Holds (2026-11-12). ⌘W on the tab stopped the audio, printed `The page went away.`, exit 0. |
| ◆ | The click on pause and stop | Pause: no click heard (Run 1). Stop: the audio stopped at once on Ctrl-C (Run 4); no click reported. |
| ◆ | The highlight's one-tick lag | Not noticed: the highlight was in step with a skip (Run 1). |
| ◆ | The wait after a skip | Noticed as a slight wait after five quick ⌥↓ (Run 1). **Decided (owner, 2026-11-12): keep as designed.** The landing sentence isn't cached, so it waits for Kokoro to make it; the owner found it only slight. Nothing re-homed. |
| ◆ | The wait after Ctrl-C | Owner reported no problem in Run 4b, whose Ctrl-C came right after three quick ⌥↓ (the case likeliest to make Kokoro busy). |

## Fixes the walk finds

None. The walk found no failure of an exit criterion, and the owner kept the one judgement that had a finding (the slight wait after a skip) as designed, so no fix tasks were added. The judgements that found nothing (no click on pause or stop, no noticeable lag, no noticeable wait after Ctrl-C) need no home.

## Task 4: Close out the slice and the phase

- [x] Review the slice's diffs end to end (agent)
- [x] Walk the index's Slice 8 entry line by line against what landed; sweep the spec's §7, the slice plans' self-reviews and the prototype READMEs for anything deferred with no destination, and re-home every remainder (agent)
- [x] Amend the spec (agent): the status line says the phase is done; §8's criteria walked, with the date; §9 gets the close-out's outcome
- [x] Record what was learned (agent):
  - AGENTS.md's stack notes: a bare `import huggingface_hub` loads its submodules lazily and doesn't read `HF_HUB_OFFLINE`; importing `huggingface_hub.constants`, or anything that pulls it in, does. The existing note on tests and `huggingface_hub` says when it's read.
  - The roadmap: Phase 1 marked done with the date; the offline thread points at `scripts/check_offline.py` for the re-check each later dependency needs; whatever the walk taught the later phases
- [x] Add `scripts/check_offline.py` to the README's *Use* section (agent)
- [x] Write the slice index's Result note, mark the phase done in the index, and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase1-slice8-close-out`

The next phase is Reading any article, which starts with `start-phase`.

## Done when

- Every exit criterion in spec §8 is walked and holds: 1 to 5 by the owner's walk in Task 3 (with `No network use.` and nothing from the poller for 5), 6 and 7 by Task 2.
- Each ◆ judgement is recorded, and either fixed in this slice or re-homed with a destination.
- Any fix the walk called for has landed as its own task.
- All gates are green: `228 passed, 3 warnings` and `52 files already formatted`, plus whatever the fix tasks add.

## Self-review

- **Index coverage.** The Slice 8 entry's "fixes the walk finds, as added TDD tasks": the *Fixes the walk finds* section and O2. "Docs; the roadmap's done mark and learnings": Task 4. "Chaining operations across slices": W1, with the index's own example (pause, change speed while paused, skip back across a paragraph, resume, then reload mid-sentence) as Run 1's steps 4 to 12. "The wait after a skip" and "the click on pause and stop": ◆ in Runs 1 and 4. The two judgements the tick-shell slice handed on (the highlight's one-tick lag, the wait for the engine to close): ◆ in Runs 1 and 4.
- **Exit criteria coverage.** 1: Run 1 step 2. 2: Run 1 step 3, and throughout. 3: every ⌥-key in Run 1 (Space, =, ↑, →, ←, −, ↓), `"next"` in Run 1 step 9, `"now"` in Run 2, the 1.5 s rule in Run 1 step 8 and Run 2 step 4. 4: the last sentence (Run 3), Ctrl-C (Run 4), reload (Run 1), navigation (Run 2), closing the tab (Run 5); the page left as it was in Runs 3 and 4, the two endings that leave the page in place. 5: Run 1. 6 and 7: Task 2.
- **Placeholder scan.** The fix tasks and the walk's table are empty by design: they're filled from the walk. Every code block is copied from the scratch copy.
- **Names.** `network_use`, `watch` and `read_front_tab` are used under the same names in the script, the tests and this plan. The watched-run tests expect 130, `lector read`'s Ctrl-C status, as `run`'s own.
- **Deferred, with homes:** type-checking `scripts/` (D1) isn't re-homed: it's a gate's scope, not a feature, and the close-out review decides whether it earns its own change. Every ◆ judgement the owner keeps as it is gets its home in Task 4.
