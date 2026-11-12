# Lector Phase 1 — Read the front tab

Status: built and its exit criteria walked 2026-11-12; design agreed 2026-11-07 (brainstormed through `start-phase`); slice index at [../plans/2026-11-07-lector-phase1-slices.md](../plans/2026-11-07-lector-phase1-slices.md).

Companion documents: [roadmap](../../roadmap.md), [the product design](2026-11-07-lector-design.md) (the owner's behaviour decisions: shortcuts, the next-sentence rule, the popover, the menu; this spec cites its sections as "design §N"), [AGENTS.md](../../../AGENTS.md), and the prototypes: [kokoro-voice](../../../prototypes/kokoro-voice/README.md), [safari-ui](../../../prototypes/safari-ui/README.md), [tick-under-load](../../../prototypes/tick-under-load/README.md).

## 1. Purpose and scope

The thinnest real Lector: a terminal command that reads the article in the front Safari tab aloud with Kokoro, highlights the sentence being spoken, and takes the ⌥-keys on the page. It proves the whole chain on a real page with production code (engine, player, session, tick, bridge, page script and the page–app contract) and sets the structure the later phases extend. It inherits mechanisms from the prototypes, not their code.

In scope:

- **Project skeleton:** Python 3.15 package via `uv` and hatchling; the TypeScript page script compiled into the package at install time; the six gates; the README's *Development* section.
- **Session:** the reading state machine with every rule in design §5.3–5.4 (roadmap: the headless core).
- **Engine:** Kokoro on the CPU on a worker thread, read-ahead, a cache, offline at run time.
- **Player:** one sentence buffer at a time through `sounddevice`, pause as silence.
- **Page script:** extraction (the prototype's heuristic), sentences, the sentence highlight, the ⌥-keys, `destroy`.
- **The tick and the bridge:** an AppKit-hosted 40 ms tick that drives Safari and the session.
- **`lector read`:** the terminal command, with `--voice`, `--speed` and `--changes`.

## 2. Guiding principles

All five project principles in [AGENTS.md](../../../AGENTS.md) apply. This phase leans hardest on three:

- **The voice doesn't know about Safari.** The engine, player and session form `lector.core`, which imports nothing from Safari, AppKit or PyObjC. A test enforces it (§4.2).
- **How it reads waits; where it reads acts now.** The session implements this rule in full now, including the voice change the page can't send yet, because every later front end relies on it.
- **Look, don't touch.** The page script changes no page DOM, and `destroy` leaves the page as it found it; a test compares the DOM before and after.

Phase-specific:

- **Functional core, imperative shell.** The session is a pure function from (state, event) to (state, actions). Threads, audio, Safari and time live in the shell around it.
- **One thread owns state.** The main thread runs the tick and is the only thread that touches the session or calls Safari. The synth and audio threads talk to it through queues and published values only.

## 3. Context: what shaped the design

- **The tick spike** ([prototypes/tick-under-load](../../../prototypes/tick-under-load/README.md)): a 40 ms `NSTimer` in the common run-loop modes held p50 40.0 ms, max 45.5 ms, none over 60 ms, while Kokoro generated on a worker thread (RTF 0.15 median) and an audio callback ran, menu open included. A default-mode timer fired 20 of ~100 times while a menu was open. `do JavaScript` in-process took 3.6–4.8 ms p50, ~25 ms worst case. **Adopted:** one process, three threads, timers in common modes.
- **The Python version spike:** kokoro 0.9.4 synthesizes correctly with word timings on 3.12–3.15, because uv ignores its `<3.13` upper bound; every compiled dependency ships `cp315` macOS wheels. **Adopted:** Python 3.15.
- **Offline:** a warm start contacts the Hugging Face Hub unless `HF_HUB_OFFLINE=1`; with it set, load time is unchanged (~4.6 s). On first run in a new environment misaki fetches `en_core_web_sm` from GitHub. **Adopted:** set `HF_HUB_OFFLINE=1` before importing Kokoro; declare `en_core_web_sm` as a dependency so `uv sync` installs it. **Amended in the engine slice:** the dependency is a local wheel in the gitignored `wheels/` folder, downloaded once at setup, because uv revalidates a URL or `find-links` source against GitHub on every `uv run`, which would break "a warm start makes no network calls" and fail whenever GitHub does.
- **espeak-ng and long paths:** misaki's espeak fallback ignores its data path when the virtual environment's path is long (~170 characters failed, ~100 worked) and exits with status 1. **Adopted:** scratch verification keeps its virtual environment at a short path.
- **The page script's language** (owner, after walking through the options): TypeScript, compiled into the Python package. Plain JavaScript with JSDoc types checked by `tsc` was verified to work with TypeScript 7 and set aside; committing the compiled file and compiling at startup were rejected (roadmap note of 2026-11-07).
- **The contract across languages** (owner): types written by hand on both sides, checked against shared example messages. Generating either side from a schema was rejected as machinery for a dozen message shapes.
- **Page tests run under pytest** through Python Playwright, not `@playwright/test`, so one runner covers both languages and the contract examples feed the real page script.

## 4. Data model and contracts

No database and no settings file in this phase. Defaults for voice, speed and change mode come from the command line.

### 4.1 Types, the contract and the package layout

**Package layout** (the skeleton slice may adjust names; the boundary is fixed):

| Path | Holds | Imports Safari/AppKit? |
| --- | --- | --- |
| `src/lector/core/` | session, engine, player | **Never** |
| `src/lector/safari/` | the bridge; the compiled page script (`page_script.js`, gitignored) | Yes |
| `src/lector/app/` | the AppKit host and the tick | Yes |
| `src/lector/cli.py` | `lector read` | Yes |
| `page/` | the TypeScript page script source | n/a |
| `tests/contract/` | shared example messages (JSON) | n/a |
| `tests/page/fixtures/` | hand-written HTML fixture pages | n/a |
| `hatch_build.py` | the build hook that compiles `page/` | n/a |

**The session** (`lector.core.session`, introduced in the session slice):

- `Sentence`: `text` (exactly as on the page) and `paragraph` (block index).
- `ReadingSettings`: `voice`, `speed` (0.5–2.0, snapped to 0.05), `changes` (`"next"` or `"now"`).
- `Rendition`: `index`, `voice`, `speed`: one sentence as spoken, the unit of synthesized audio and the cache's key.
- `Reading` (the state): the sentence tuple; `settings` (the latest); `current` index; `status` (`playing` / `paused` / `ended`); and `loaded`, the `Rendition` in the player, `None` while the current sentence is being synthesized. A change is **pending** while `settings` differs from `loaded`'s voice or speed; no separate field holds it.
- **Events:** `CommandGiven(command, position_s)` (the command from the page, see below, with the player's position in the current sentence for the 1.5 s rule), `AudioReady(rendition)`, `SentenceFinished(rendition)`. Audio and finishes that no longer match what the reading wants or has loaded are ignored.
- **Actions:** `Play(rendition)`, `Stop`, `Pause`, `Resume`, `Synthesize(due, ahead)` and `End`. `Synthesize` replaces everything asked for before: `due` is the current sentence's audio when it isn't loaded yet, `ahead` the next `READ_AHEAD = 3` sentences. The session emits it only when it changes, and every sentence boundary changes `due`. `End` carries no reason until the any-article phase adds Stop reading.
- `start(sentences, settings) -> (reading, actions)` and `step(reading, event) -> (reading, actions)` are pure. A skip or jump at either end of the article does nothing; ⌥↑ on a paragraph's first sentence follows the same 1.5 s rule as ⌥←.

**The engine** (`lector.core.engine`, the engine slice): a `Synth` protocol, `synthesize(text, voice, speed) -> Speech`, where `Speech` holds 24 kHz float32 audio and Kokoro's token timings (`text`, `start_s`, `end_s`, offset-corrected across chunks of a long sentence). The Kokoro implementation and a fake both satisfy it. A worker thread serves each `Synthesize` by replacing its queue with it (`due` first, then `ahead` in order, so anything left out counts as cancelled; the sentence already being made is finished and kept), and caches results by `Rendition`. **As built:** an `Engine(synth, texts)` serves one reading and has `request(Synthesize)`, `get(Rendition) -> Speech | None` and `close()`. The cache keeps the 64 most recently used renditions. A synth failure stops the worker and is raised as `SynthesisError` from the next `request` or `get`, on the caller's thread. `KokoroSynth` collapses whitespace before synthesis (Kokoro reads the words either side of a line break as one) and raises `KokoroNotDownloaded`, naming the download command, when the weights or a voice aren't cached. There is no `AudioReady` event: the tick polls `get(due)` and keeps that `Speech` for `Play`, and a `due` already cached is found in the same tick, so sentence boundaries gain no gap. Token timings are carried but unused this phase: aligning them to page offsets for the word highlight is the any-article phase's.

**The player** (`lector.core.player`, the player slice): plays one `Speech` at a time from a `sounddevice` callback, writes silence while paused, and publishes its position and a finished flag for the tick to read. **As built:** `Player` has `play(rendition, speech)`, `stop()`, `pause()` and `resume()`, mirroring the session's actions, and the tick reads `position_s` and `finished`, which is the `Rendition` that played to its end or `None`, so the tick sends `SentenceFinished(player.finished)` without keeping its own copy. Each `play` makes a new track (rendition, audio, frame count), and the callback reads the current track once per block and only advances that one, so no lock is needed and a block still being written for the old sentence can't move or finish the new one. Only the callback marks a track finished, and only while unpaused, so empty audio finishes on the first unpaused block, not on `play`. `position_s` counts frames handed to the device, about 15 ms ahead of what's heard. The callback never raises, because an exception there stops the device for good: a failure writes silence and is raised on the reader's thread as `PlayerError`. `output(player)` is a context manager that opens the default output at `BLOCK_FRAMES = 512` (47 callbacks a second, about 55 ms from command to speaker) and imports `sounddevice` only when called, so importing the player opens no device. A reading opens one stream and closes it at the end, since a running stream stops the Mac idle-sleeping.

**The tick and the host** (`lector.app`, the tick-shell slice). **As built:** a `Reader` moves one reading a tick at a time, and `read(page, synth, sentences, settings)` runs it on AppKit's main run loop. The reader's `Page` protocol is the seam to the bridge: `tick(TickState) -> str` answers the commands as JSON text, or `GONE` (`"gone"`, in the contract) once the page has gone, and `destroy()`. Each tick gives the page `TickState(reading.current)` and then tells the session what happened, **in this order: the page's commands, the player's finished sentence, then audio the engine has made for the due rendition.** Commands go first because the player finishes a sentence as its last audio reaches the device, while it can still be heard, so a key pressed in that tick means what the listener hears. Audio goes last so the next sentence starts in the tick the last one finishes. A command's `position_s` is the player's, except that it is 0 while the current sentence's audio isn't loaded yet, since the player still holds the sentence before it. A reading ends as an `Ended(reason, message)`: `finished`, `gone`, `interrupted` (Ctrl-C) or `failed`. `ContractError`, `SynthesisError` and `PlayerError` each end it as `failed` with their message and their cause's. `Reader.tick` never raises, because an exception escaping a run-loop timer stops the timer without a word. An error the reading doesn't expect also ends it and is kept as `Reader.error`, which `read` raises once everything is closed. `read` closes things in a fixed order: the page is destroyed (unless it has gone), then the audio output (which drains), then the engine. `run` stops the loop with `stop:` plus a posted application-defined event rather than `terminate:`, which ends the process through C `exit()` and skips every `finally`. Ctrl-C is a Python signal handler that sets a flag the next tick sees. `repeat` puts the 40 ms timer in the common run-loop modes, and a test runs the loop in the event-tracking mode to prove it keeps firing.

**The bridge and the command** (`lector.safari.bridge` and `lector.cli`, the bridge slice). **As built:** `SafariTab(window_id, tab_index)` implements the reader's `Page`, and `SafariTab.front()` finds the current tab of Safari's front window, refusing when Safari isn't running (it asks `application "Safari" is running`, which doesn't launch it) or has no window. Every call is `tell application "Safari" to do JavaScript <literal> in tab N of window id W`, run through in-process `NSAppleScript` and compiled per call (2.6 ms at the median, about 6 ms measured through a reading). The JavaScript is an AppleScript string literal with `\` and `"` escaped. Each call goes through a wrapper that answers `"gone"` when `window.__lector` is missing or holds another reading's token, and that catches an error thrown on the page and answers its message, because Safari answers an empty "missing value" for `undefined`, `null`, a throw and a syntax error alike. **A tab has gone** when the wrapper says so, when Safari answers error -1728 ("Can't get tab …", which a closed tab, a closed window and an out-of-range index all give), or when the answer is empty, which is what a window that is still closing answers; any other Safari error ends the reading as failed with Safari's message, so a permission problem never reads as the page going away. `destroy` acts once, and does nothing for a tab that has closed. `lector read` finds the tab and injects before loading Kokoro, so it destroys the page script in a `finally`; it exits 0 on `Finished.` and `The page went away.`, 130 on `Stopped.` (Ctrl-C), and 1 for a failed reading or a problem found before it starts (no Safari, no window, a Safari error, no article, Kokoro not downloaded, no audio output). The status line is redrawn in place by an `after_tick` callback that `read` gives the `Reader`, which calls it inside the tick's `try`, so an error in it ends the reading as failed. `--voice` must begin with `a` or `b` (Kokoro has a pipeline for those two), and `--speed` outside 0.5 to 2.0 is refused, not clamped. Kokoro's load is quieted by exact message: torch's three warnings and one `torch.distributed` log line.

**The highlight is one object.** Safari repaints a custom highlight when its ranges change, but not when its registry entry is replaced or deleted: the first version set a new `Highlight` per sentence, and after a jump or a speed change old sentences stayed lit until a scroll or a click repainted the page. The page script registers one `Highlight` when it loads, empties and refills it per sentence, and empties it in `destroy` before deleting the entry. Tests can pin the object and its contents; only eyes on a real Safari page can tell whether the screen follows.

**The page–app contract** (the page-script slice), renamed from the prototype's `window.__listen` to `window.__lector`. TypeScript types in `page/contract.d.ts`, matching Python types in `lector.safari.contract`, and example messages in `tests/contract/`. **As built:** the contract carries only what this phase reads, and each field the spec once listed (`title`, `tag`, `seq`, `paused`, `ended`, `speed`, `playingSpeed`, `voice`, `playingVoice`) arrives with its first reader, the popover or the menu. Each example is produced by one side and consumed by the other: `init-request.json` and `tick-state.json` are what Python's `InitRequest` and `TickState` serialize to, and the page is fed both; `init-answer.json` is what `init` answers on the article fixture, and `tick-answer.json` is what the ⌥-keys give on a tick. Python parses both answers.

- **Inject:** the bridge runs the compiled page script, which defines `window.__lector` and returns `"ok"`. The script's body is one function called at once, so `window.__lector` is the only global it leaves.
- **Init:** `__lector.init({token})` returns `{sentences: [{t, p}]}`: text exactly as on the page, and the index of its block. `token` is a random string per reading, kept as `__lector.token` for the bridge's wrapper to compare; the page never checks it. Injecting again destroys the earlier script first.
- **Tick:** `__lector.tick({cur})` highlights sentence `cur` (a `cur` outside the sentences empties the highlight) and returns the commands queued since the last tick, each delivered once. The bridge wraps every call so a page without `window.__lector`, or with a different token, answers `"gone"`. Position and word timings join the state in the any-article phase.
- **Commands:** `toggle`, `next`, `prev`, `nextPara`, `prevPara`, `speed{delta}` (sent by the ⌥-keys this phase); `jump{i}`, `setSpeed{value}`, `voice{voice}` (in the types and the session now; first sent by the popover and ⌥-click in the any-article phase). The Python side checks every message before it becomes a session `Command` and raises `ContractError` for a malformed one: an unknown `cmd`, a missing or extra field, a bool or string where a number belongs, a `setSpeed` value outside 0.5–2.0 or a `speed` delta beyond ±1.5 (the session raises on NaN and on huge values), an empty voice, a negative or fractional index, or a paragraph number that goes backwards (the session finds a paragraph's sentences by looking at their neighbours). The only producer is our own script, so a malformed message is a bug and should be loud.
- **Keys:** ⌥ with Space, the arrows, `=` and `-`, matched on `event.code`, since ⌥ changes the character a key types. A key is ignored when ⌘, ⌃ or ⇧ is also held, when it repeats (holding ⌥→ gives one skip), and when it goes to an `input`, `textarea`, `select` or contenteditable element. A used key has its default prevented, so ⌥↓ doesn't also scroll, and its propagation isn't stopped.
- **Destroy:** `__lector.destroy()` removes the keydown listener, the highlight, the adopted style sheet and `window.__lector`.

**Extraction and sentences, as built.** The extraction is the safari-ui prototype's heuristic, unchanged: the `article`, `[role=main]` or `main` element with the most paragraph text (or the element that directly holds the most, when that has under 500 characters), the leaf blocks `h1–h6, p, li, blockquote, dd`, the visibility check, the skip lists by ancestor and by class or id, no text from `sup`, `button`, `script`, `style` or `noscript`, the page's first visible `h1` prepended when the root has none, and no sentence without a letter or a digit. Two things differ from the prototype: `Intl.Segmenter` breaks after "Dr." and the like and at line breaks, so a break just after a title (Mr, Mrs, Ms, Mx, Dr, Prof, Rev, Gen, Col, Capt, Lt, Sgt, Gov, Sen, Rep) is joined, and line breaks are segmented as spaces, one character for one so offsets hold, while the sentence text stays as it is on the page.

The page never initiates contact with the app (design §4.2).

### 4.2 Invariants

1. `lector.core` imports nothing from `AppKit`, `Foundation`, `objc` or `lector.safari` / `lector.app`. **Enforced** by a test that imports `lector.core` in a fresh interpreter and inspects `sys.modules`.
2. Only the main thread mutates session state or calls `NSAppleScript`.
3. A speed or voice change in `"next"` mode never interrupts the sentence playing; the new value applies from the next sentence, and read-ahead already uses it. In `"now"` mode the sentence restarts with the new value. A skip, jump or previous acts immediately in both modes.
4. Previous: more than 1.5 s into a sentence restarts it; otherwise it moves to the sentence before (design §5.3).
5. Every run-loop timer is registered in `NSRunLoopCommonModes`.
6. `HF_HUB_OFFLINE=1` is set before Kokoro is imported. A warm run makes no network connections.
7. The page's DOM is unchanged by the page script; after `destroy`, no highlight, adopted style sheet, listener or global from Lector remains. The highlight is styled from an adopted style sheet, not a `<style>` element, so the DOM stays as it was. **Enforced** by a test that snapshots the DOM, the sheets, the highlight registry, the window's property names and every live event listener before injection and compares them during and after, with one injection and with two.
8. Generated audio is never written to disk.

### 4.3 Ownership and the safety boundary

- **The owner's Safari:** the agent never drives the owner's own windows. Its real-Safari smoke test opens a temporary window on a local fixture page, writes only silence, and closes the window. It is a script run on request, not a gate.
- **Audible runs** and anything in the owner's windows (including the exit walk on the test article) are the owner's.
- **Real data:** no real article is committed. Page tests use hand-written fixtures. The test article is read live in Safari, never saved.
- **What `lector read` can touch:** the one tab it reads, through `do JavaScript`. It writes no files.

## 5. Behaviour, surfaces and interaction with what exists

- **Starting:** `uv run lector read [--voice af_heart] [--speed 1.0] [--changes next|now]`. It records the front Safari window and tab, injects the page script and finds the sentences, then loads Kokoro (~5 s) and starts at the first sentence. The tab comes first so it is the one in front when the command was given, and a Safari problem shows in under a second. Starting at a selection is the any-article phase's.
- **While reading:** the terminal shows one status line, for example `sentence 12 of 307 · 1.10× · af_heart · paused`, with a pending value marked. The page shows the sentence highlight (design §5.3's soft yellow). The ⌥-keys act while the page has focus: ⌥Space play/pause, ⌥← / ⌥→ sentence, ⌥↑ / ⌥↓ paragraph, ⌥− / ⌥= speed ±0.05.
- **Ending:** a reading ends past the last sentence, on Ctrl-C, or when its page reloads, navigates or closes (the tick sees `"gone"` or a Safari error). The page script is destroyed where the page still exists, and the command exits.
- **Known limits this phase:** dragging tabs to new positions mid-reading confuses tab addressing; no follow-along scrolling; one voice per reading.
- **No interactive design session** is needed: the look on the page was settled in the safari-ui prototype, and the popover arrives in the any-article phase.

## 6. Testing

All under `uv run pytest`; nothing touches the owner's Safari or plays sound.

- **Session:** pure input/output tests of every rule in §4.2 items 3–4, skips at both ends, paragraph skips, pending values, `"now"` mode, the end of the reading.
- **Engine:** the worker, priorities, cancellation and cache against a fake synth; one real-Kokoro test synthesizing one sentence with `HF_HUB_OFFLINE=1`, skipped when the weights aren't present.
- **Player:** the callback called directly with no device: position, pause as silence, the finished flag, a buffer boundary.
- **Page script:** WebKit through Python Playwright on `tests/page/fixtures/`: sentence counts, paragraph indexes, highlight ranges, keys producing commands, and the DOM identical before injection and after `destroy`. `tsc` and Biome gate the source.
- **Contract:** each example in `tests/contract/` is produced and consumed by the Python types and fed to the page script in WebKit.
- **Tick and bridge:** the tick against a fake page and fake Safari: commands reaching the session, `"gone"` ending the reading, actions reaching engine and player.
- **Import boundary:** invariant 1's test.
- **Smoke test (on request, not a gate):** `scripts/` holds a muted real-Safari run on a fixture page in a temporary window.

## 7. Explicitly deferred, by name — and decided against

- **To the any-article phase:** the popover (with Stop reading and the voice menu); the word highlight and token alignment; follow along; ⌥-click to jump; starting at a selection; voice change mid-reading from the page; saved settings; sturdier tab identity; extraction hardening and the brickle corpus; text clean-up before synthesis; the debug panel. **Amended 2026-11-12:** that phase was split at its `start-phase`. It keeps tab identity, extraction hardening, the corpus and clean-up; the popover, the word highlight, follow along, ⌥-click, starting at a selection, voice change from the page, saved settings and the debug panel moved to the new on-page controls phase.
- **To the menu bar phase:** the status item and menu; the global shortcuts; launch at login; first-run checks; audio device changes mid-reading; the install step that runs setup.
- **To the cross-cutting threads:** the security review (including macOS attributing the Automation permission to Python); downloadable release packages; the native Mac app.
- **Decided against:** a text-file reader as this phase's target (the original design §10 outline; it proves nothing about the Safari seam); committing the compiled page script; compiling at startup; generating the contract from a schema.

## 8. Exit criteria

1. With the test article (`https://www.equator.org/articles/arundhati-roy-artificial-intelligence`) in the front tab, `uv run lector read` starts speaking within about a second of the model finishing loading.
2. The sentence highlight follows the audio through the article.
3. Every ⌥-key works on the page; a speed change in `"next"` mode lets the current sentence finish; `--changes now` restarts it; previous follows the 1.5 s rule.
4. The reading ends cleanly at the last sentence, on Ctrl-C, and on reload, navigation and closing the tab, and the page is left as it was.
5. A warm run makes no network connections, checked by watching the process's connections during a reading.
6. `lector.core` passes the import-boundary test.
7. All six gates are green.

**Walked 2026-11-12** (the close-out slice): all seven hold. The owner's five runs in their own Safari covered every ⌥-key, `"next"` and `"now"`, the 1.5 s rule, and each ending (the last sentence, Ctrl-C during the load and mid-reading, a reload, a navigation, closing the tab), with the page left as it was. Criterion 5 was checked twice during a reading, from inside by `scripts/check_offline.py`'s audit hook and from outside by polling `lsof`, and both found no connection. The test article raises a paywall pop-up after enough of it has been read, so the end-of-article check used another article; the any-article phase's extraction hardening owns paywalls.

## 9. Open questions deferred to their slices

- **The skeleton slice (settled 2026-11-08):** hatchling's build hook plus uv's `cache-keys` does recompile the page script on `uv sync` and `uv run` after a TypeScript change, so the fallback (explicit build, startup staleness check) isn't built; `tsc` alone compiles the page script (esbuild only if it splits into several files); scratch copies set `UV_PROJECT_ENVIRONMENT` to a short path; `uv run playwright install webkit` installs WebKit once per machine.
- **The engine slice:** *settled.* Eviction is least recently used at 64 renditions (about 30 MB), so a 300-sentence article stays bounded; a long sentence's chunks are joined with each chunk's token times offset by the audio before it. `READ_AHEAD = 3` stays in the session, unchanged.
- **The player slice:** *settled.* The block is 512 frames (47 callbacks a second; 0 gave ~1,600 of 15 frames, 1024 adds 20 ms to every skip). The finished flag lives on each track and only the callback writes it, so it crosses threads as a single attribute read, with no lock.
- **The page-script slice:** *settled.* All of the prototype's extraction heuristic is kept as it was (§4.1 lists it), minus its UI. Two fixtures cover it: an article inside `main` among a cookie banner, nav, header, aside and footer, with a share widget, a figure, `h1` to `h3`, a list, a blockquote of paragraphs, hidden paragraphs, a footnote `sup`, a `button`, title abbreviations, a punctuation-only block and a wrapped paragraph; and a page with no article or main element, which takes the densest-parent fallback. Choosing between this heuristic and Readability.js stays with the any-article phase's corpus. A `<br>` inside a block, abbreviations that can end a sentence (St., Jr., No., vs.), a page that changes after `init`, and a footnote marker mid-sentence under the highlight are the any-article phase's.
- **The tick-shell slice (settled):** Ctrl-C reaches the run loop through a signal handler that sets a flag, and the loop stops without `terminate:`; `output` opens once per reading and closes when it ends; a `PlayerError` ends the reading as a `SynthesisError` does. **The order of events within a tick is a requirement, with tests:** the page's commands, then the player's finished flag, then cache answers. This replaces the first draft, finished flag first, which came from a session-only reproduction (restart sentence 1, `AudioReady`, then the old `SentenceFinished` lands on sentence 2). Against the real player no order skipped a sentence, and the order decides what a key means in the tick a sentence finishes. Three order tests and the position test pin it, and each of the five other orders fails at least one of them. The terminal status line's redraw moved to the bridge slice, with `lector.cli`.
- **The bridge slice (settled):** the wrapper, the error code and the empty answer that mean a tab has gone, and the starting order are in §4.1 and §5. Safari's repaint of a replaced highlight was found by the owner's listening run, not the smoke script, which checks the page and not the screen.
- **The close-out slice (settled):** the walk found nothing to fix. The judgements it carried were decided: a skip waits for Kokoro to make the sentence it lands on (slight, kept as designed); no click was heard on pause or stop; the highlight's one-tick lag and the wait after Ctrl-C weren't noticed. `scripts/check_offline.py` stays as the offline re-check for every later phase that adds a dependency.
