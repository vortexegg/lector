# Lector Phase 1 — Slice Index

A living overview of the slices that make up Phase 1 (Read the front tab). This is **not** the detailed implementation: each slice's step-by-step plan is written just-in-time (see [../../../AGENTS.md](../../../AGENTS.md)). Source of truth for the design is [../specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md](../specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md).

Last updated: 2026-11-11 — slices 1 to 6 done; slice 7 in progress.

## Conventions

- **Eight slices.** The work changes character often (toolchain, a pure state machine, a model on a thread, an audio callback, a browser script, an AppKit host, Safari), and each of those is easiest to review alone. Pure pieces come before the shell that drives them; the Safari seam comes last, onto parts already tested headless.
- **Migrations:** none. This phase has no store or settings file.
- **Interactive design sessions:** none. The look on the page was settled in the safari-ui prototype; the popover is the any-article phase's.
- **Every slice ends green on every gate** and is independently reviewable and revertible. Each gets its own branch off an up-to-date `main`, merged back with a plain fast-forward by the owner.
- **Do not run `start-phase` for this phase.** Its brainstorm happened 2026-11-07. Use `continue-slice`.

## Slices

### Slice 1 — Skeleton (_done_)

- **Plan:** [2026-11-07-lector-phase1-slice1-skeleton.md](2026-11-07-lector-phase1-slice1-skeleton.md)

- **Goal:** both toolchains exist and all six gates run green on trivial code, with the page script compiled into the Python package on install.
- **Introduces:** `pyproject.toml` (Python 3.15, hatchling, the dev dependencies; runtime dependencies land with the slices that first import them), `.python-version`, `uv.lock`; the `src/lector/` package with empty `core/`, `safari/` and `app/` subpackages; `hatch_build.py`; `page/` with a trivial TypeScript file; `package.json`, `package-lock.json`, `tsconfig.json`, `biome.json`; Python Playwright with WebKit installed; `.gitignore` additions (the compiled page script, `node_modules/`); the README's *Development* section; the import-boundary test (spec §4.2 invariant 1).
- **Tests:** one trivial test per gate; the import-boundary test; a test that the compiled page script exists in the package and loads in WebKit.
- **Done when:** a fresh clone gets a working environment from `npm ci` and `uv sync`; editing the TypeScript and running `uv run` picks up the change, or (on fallback) the staleness check refuses with a clear message; all gates green. Settles spec §9's skeleton questions and records the outcome in AGENTS.md's stack notes.
- **Result (2026-11-08):** landed as planned in four tasks over commits `53c7f0d`, `dd840e0`, `ef00829` and `36d8c94`. The compile-on-`uv sync` mechanism works, so the fallback (explicit build plus a startup staleness check) wasn't built. Gates at close: `pytest` 2 passed (the import boundary, and the compiled script in WebKit), `ruff check` clean, `ruff format --check` 23 files, `basedpyright` 0 errors, `tsc` clean, Biome 5 files. A fresh checkout works from `npm ci` then `uv sync`, and stops with a clear message if `npm ci` is skipped. Deviations: no runtime dependencies were added (re-homed below); the ignore blocks went into `.gitignore` above its old placeholder comment, which was then deleted; one extra stack note in AGENTS.md (ruff counts Markdown files). The plan's file counts were off by one for a reason unrelated to the code: ruff's total includes Markdown, and the plan file itself post-dated the scratch base. Re-homed: `kokoro`, `misaki` and `en_core_web_sm` to the engine slice; `sounddevice` and `numpy` to the player slice; PyObjC to the tick-shell slice; the `lector` console script to the bridge slice.

### Slice 2 — Session (_done_)

- **Plan:** [2026-11-08-lector-phase1-slice2-session.md](2026-11-08-lector-phase1-slice2-session.md)

- **Goal:** the reading state machine implements every rule of design §5.3–5.4 as a pure function.
- **Introduces:** `lector.core.session`: `Sentence`, `ReadingSettings`, the state, events, actions and `step` (spec §4.1); the Python `Command` types the contract will share.
- **Tests:** pure unit tests for each rule: toggle, sentence and paragraph skips at both ends, pending speed and voice in `"next"` mode, restart in `"now"` mode, the 1.5 s previous rule, jump, the end of the reading, read-ahead requests using pending values.
- **Done when:** every rule in spec §4.2 items 3–4 has a test; all gates green.
- **Result (2026-11-08):** landed as planned in four tasks over commits `bc4e44a`, `2db8698`, `aa58104` and `45ecfbe`. Gates at close: `pytest` 50 passed (48 in `tests/core/test_session.py`, the import boundary, the page script in WebKit), `ruff check` clean, `ruff format --check` 26 files, `basedpyright` 0 errors, `tsc` clean, Biome 5 files. Deviations: the spec's `Request` and `Cancel` became one action, `Synthesize(due, ahead)` (a single ordered list stalled at sentence boundaries on short documents, found in scratch); `Position` became a field on `CommandGiven`; `Stop` was added; `End` has no reason. New names: `Rendition`, `Reading`, `CommandGiven`, `loaded`, `due`, `ahead`. The import-boundary test now imports every module under `lector.core`, which it hadn't (the old one would have passed with `session.py` importing AppKit). Spec §4.1 and §9 are amended to match. Re-homed: the tick's event order (player's finished flag, then page commands, then cache answers) is a tick-shell requirement with a test, since reversed it skips a sentence after a restart (reproduced against the session); a `SetSpeed` or `ChangeSpeed` value of NaN raises in the session, so the page-script slice's Python contract types must validate values before they become commands; the session assumes a paragraph's sentences are adjacent, which the page-script slice's fixtures must pin.

### Slice 3 — Engine (_done_)

- **Plan:** [2026-11-09-lector-phase1-slice3-engine.md](2026-11-09-lector-phase1-slice3-engine.md)

- **Goal:** sentences become audio with token timings on a worker thread, read ahead, cached, and offline.
- **Introduces:** the dependencies `kokoro`, `misaki[en]` and `en_core_web_sm` (declared, so `uv sync` installs the spaCy model); `lector.core.engine`: the `Synth` protocol, `Speech`, the Kokoro synth (`HF_HUB_OFFLINE=1` before import, CPU, chunk offsets for long sentences), the fake synth, the worker with priorities, cancellation and the cache.
- **Tests:** worker behaviour against the fake (priority order, cancelled requests dropped, cache hits, cache keyed by index, voice and speed); one real-Kokoro sentence offline, skipped when weights are absent.
- **Done when:** the real test passes on the owner's Mac with networking forced off; all gates green.
- **Result (2026-11-09):** landed as planned in five tasks over commits `6301119`, `37d6912`, `9b575e3`, `8157e30` and `b1b4fb2`, plus README commits `f6c329d` and `4677c2b`. Gates at close: `pytest` 69 passed with 3 torch warnings (12 in `tests/core/test_engine.py`, 7 in `tests/core/test_kokoro.py`, 48 session, the import boundary, the page script in WebKit; about 9 s warm, the Kokoro model loads once), `ruff check` clean, `ruff format --check` 31 files, `basedpyright` 0 errors, `tsc` clean, Biome 5 files. The seven real-Kokoro tests run with every connection refused and fail naming the address if anything leaks (checked by planting a leak in scratch). The owner heard `scripts/listen.py` read the sample. Deviations: `en_core_web_sm` is a local wheel in the gitignored `wheels/` folder, not a declared URL, because uv revalidated the URL against GitHub on every `uv run` and failed whenever GitHub did; `KokoroSynth` collapses whitespace before synthesis, because Kokoro read the words either side of a line break as one; `numpy` arrived here, since the engine needs it; `scripts/listen.py` was added (not in the original scope) so the engine could be heard four slices early. One unexplained 10-minute hang in a planted-leak run didn't reproduce in three reruns; the plan records what to capture if it recurs. Spec §3, §4.1 and §9 and AGENTS.md's stack notes are amended. Re-homed: see the lines added to slices 4, 6, 7 and 8 below, and the menu bar phase's install step, which takes over the wheel and Kokoro downloads that the README's setup does by hand today.

### Slice 4 — Player (_done_)

- **Plan:** [2026-11-09-lector-phase1-slice4-player.md](2026-11-09-lector-phase1-slice4-player.md)

- **Goal:** one sentence's audio plays from a callback, pauses as silence, and reports position and completion.
- **Introduces:** the dependency `sounddevice` (`numpy` arrived with the engine); `lector.core.player`: the callback player over `sounddevice`, with the device opened by a thin shell so the logic is testable without one. `scripts/listen.py` then drops its `--with sounddevice`.
- **Tests:** the callback called directly: position advances by frames, pause writes zeros and holds position, the finished flag at the buffer's end, a block that straddles the end, and an empty buffer (Kokoro returns one for text with nothing to say) finishing at once.
- **Done when:** all gates green, and a muted run against the real output device opens and closes the stream cleanly.
- **Result (2026-11-09):** landed as planned in four tasks over commits `8543d3f`, `e742d71`, `19b9ef4` and `0c12ed0`, plus README commit `703a5e5`. Gates at close: `pytest` 83 passed with 3 torch warnings (14 in `tests/core/test_player.py`, 12 engine, 7 Kokoro, 48 session, the import boundary, the page script in WebKit; about 10 s), `ruff check` clean, `ruff format --check` 34 files, `basedpyright` 0 errors, `tsc` clean, Biome 5 files. The real-device test plays 0.2 s of zeros through the default output in about 0.4 to 0.7 s and skips when there is no output device. The owner heard `scripts/listen.py` read the sample through the player. Deviations: a `pyproject.toml` filter for sounddevice 0.5.6's NumPy 2.5 deprecation warning (about 10 warnings per run from the real-device test, fixed upstream but unreleased), found in scratch. Decisions the plan made that the index didn't: `BLOCK_FRAMES = 512` (measured against 0, 256 and 1024), a track per `play` instead of a shared position (the safari-ui prototype's `load()` raced the callback), a callback that never raises and surfaces `PlayerError` on the reader's thread, and one stream per reading because a running stream holds a no-idle-sleep assertion. Spec §4.1 and §9 and AGENTS.md's stack notes are amended. Re-homed: see the lines added to slices 6 and 8 below, the menu bar phase's close-the-stream-after-a-long-pause, and the any-article phase's output-latency correction of `position_s`.

### Slice 5 — Page script (_done_)

- **Plan:** [2026-11-09-lector-phase1-slice5-page-script.md](2026-11-09-lector-phase1-slice5-page-script.md)

- **Goal:** the page script finds the article, splits it into sentences, highlights the current one, turns ⌥-keys into commands, and leaves the page untouched.
- **Introduces:** the TypeScript page script in `page/` (extraction heuristic from the safari-ui prototype, `Intl.Segmenter`, the Custom Highlight API, ⌥-key handling, `init` / `tick` / `destroy` on `window.__lector`); the TypeScript contract types; the Python contract types in `lector.safari`; `tests/contract/` examples; `tests/page/fixtures/`.
- **Tests:** WebKit through Python Playwright on the fixtures: sentence and paragraph counts, highlight ranges for a given `cur`, each ⌥-key producing its command, the DOM identical before injection and after `destroy`; both sides round-tripping every contract example.
- **Done when:** all gates green, including `tsc` and Biome on the page script.
- **Result (2026-11-10):** landed as planned in four tasks over commits `538849a`, `e5e1626`, `89f6dc2` and `d46afda`, plus the plan commit `ec9a22c`. Gates at close: `pytest` 149 passed with 3 torch warnings (39 in `tests/safari/test_contract.py`, 28 in `tests/page/test_page_script.py`, 48 session, 14 player, 12 engine, 7 Kokoro, the import boundary; about 11 s), `ruff check` clean, `ruff format --check` 37 files, `basedpyright` 0 errors, `tsc` clean, Biome 6 files. In scratch, 16 mutations of the page script and the contract each turned at least one test red, and the page and contract tests passed 10 runs of 10. Deviations, all found in scratch: the page segments line breaks as spaces, because `Intl.Segmenter` ends a sentence at a line feed (the prototype's bug too); `setSpeed` and `speed` values are range-checked, not only finite, because `SetSpeed(1e307)` raises `OverflowError` in the session as NaN raises `ValueError`; there are four contract examples, not three, each with its producer (`commands.json` became `tick-answer.json`, holding the seven ⌥-key commands, and `init-request.json` was added); `parse_init` refuses a paragraph number that goes backwards; and the contract was trimmed to `{token}` in, `{sentences: [{t, p}]}` out and `{cur}` per tick, since nothing reads the spec's other fields yet. Also decided: the highlight is styled from an adopted style sheet, so the DOM is untouched; sentence breaks after titles are joined; keys ignore ⇧, repeats and text fields. Spec §4.1, §4.2 invariant 7 and §9, the roadmap and AGENTS.md's stack notes are amended. Re-homed: see the lines added to slices 6 and 7 below, and the any-article phase's extraction hardening in the roadmap (`<br>`, abbreviations that can end a sentence, a page that changes after `init`, a mid-sentence footnote marker). Nothing in real Safari has been checked yet: that's slice 7's smoke test.

### Slice 6 — Tick shell (_done_)

- **Plan:** [2026-11-10-lector-phase1-slice6-tick-shell.md](2026-11-10-lector-phase1-slice6-tick-shell.md)

- **Goal:** an AppKit-hosted 40 ms tick drives the session, engine and player end to end against a fake page.
- **Introduces:** the dependency `pyobjc-framework-Cocoa`; `lector.app`: the AppKit host (accessory activation policy), the common-modes tick, the wiring between the main thread, the synth worker and the player, ending a reading, Ctrl-C reaching the run loop. It builds one `Engine(synth, texts)` per reading around a `KokoroSynth` made once; each tick polls `engine.get(due)` and keeps that `Speech` for `Play`, and closes the engine when the reading ends (a request after `close` is ignored); a `SynthesisError` from `request` or `get` ends the reading with its message. It makes one `Player` per reading and opens `output(player)` for its length, sends `player.position_s` with each `CommandGiven` (0 while the current sentence's audio isn't loaded) and `SentenceFinished(player.finished)` after the tick's commands, and ends the reading on a `PlayerError` from either read, the way it does for `SynthesisError`.
- **Contract:** the tick sends `TickState(reading.current)` and reads commands with `parse_commands`; a `ContractError` ends the reading with its message, as `SynthesisError` and `PlayerError` do.
- **Tests:** the tick against a fake page and fake Safari: commands reaching the session, actions reaching the engine and player, a `"gone"` answer ending the reading, Ctrl-C shutting down cleanly, and the event order within a tick: commands, then the finished sentence, then audio (a key in the tick a sentence finishes means the sentence after it).
- **Done when:** a test run reads a fixture's sentences through the fake page with the fake synth and fake player to the end; all gates green.
- **Result:** `lector.app.reader` (`Reader`, `Page`, `Ended`) and `lector.app.host` (`read`, `run`, `repeat`), 17 tests in `tests/app`, gates green at 166 passed and 43 files formatted. The 16-sentence fixture reads to `Ended("finished")` on the real run loop, with Ctrl-C, a gone page and an unexpected error each closing the page, output and engine in order. Deviations from the plan: the event order is commands, finished, audio, not finished first (the session-only reproduction didn't hold against the real player), with a command's position 0 while unloaded; the loop stops with `stop:` plus a posted event, because `AppHelper` ends in `terminate:` and skips `finally`; `Reader.tick` never raises, because an exception in a timer block silently stops the timer; the terminal status line moved to the next slice. Spec §4.1 and §9 are amended.

### Slice 7 — Safari bridge and `lector read` (_in progress_)

- **Plan:** [2026-11-11-lector-phase1-slice7-bridge.md](2026-11-11-lector-phase1-slice7-bridge.md)

- **Goal:** `uv run lector read` reads the front Safari tab aloud with the sentence highlight and the ⌥-keys.
- **Introduces:** `lector.safari`'s bridge (in-process `NSAppleScript`, front window and tab, inject, `init`, the token-checked tick wrapper, Safari errors meaning the tab is gone, `destroy`); `lector.cli` with a `lector` console script and `--voice`, `--speed`, `--changes` and the terminal status line; the muted real-Safari smoke script in `scripts/`. `lector read` quiets the torch warnings Kokoro prints while loading, and checks `--voice` early: `KokoroNotDownloaded` becomes a one-line message and an unknown first letter of the voice name (only `a` and `b` have a pipeline) is refused.
- **Contract:** it calls `init` with `InitRequest(token).to_json()` and `tick` with `TickState(...).to_json()`, and reads the answers with `parse_init` and `parse_commands`. The wrapper compares `__lector.token`, which the page keeps but never checks. When `parse_init` finds no sentences, `lector read` ends with a one-line message, since `session.start` refuses an empty reading. The smoke script checks what Playwright's WebKit can't vouch for: the adopted style sheet colouring the highlight, `CSS.highlights`, `Intl.Segmenter`'s splits, and the ⌥-key codes, in real Safari.
- **Tests:** the bridge's script building and answer parsing against a fake `NSAppleScript`; the smoke script run on request in a temporary window on a fixture page.
- **From the tick shell:** the bridge implements `lector.app.reader.Page` (`tick(TickState) -> str`, answering `GONE` when the page has gone, and `destroy()`), and `destroy` must tolerate a page that has already gone, since `read` skips it only when the tick reported `GONE`, not when a later Safari error shows the page went. `lector.cli` draws the terminal status line from `Reader.reading` (it needs a way to run once per tick, so the CLI owns the redraw), handles a Ctrl-C that arrives outside `read` (while Kokoro loads) and a `PortAudioError` from a device that won't open, which `read` raises after closing the engine, and prints a `failed` reading's message.
- **Done when:** the smoke script passes; the owner hears the test article read with the highlight and keys working; all gates green.

### Slice 8 — Close-out (phase exit walk)

- **Goal:** the phase's exit criteria hold against the running system.
- **Introduces:** fixes the walk finds, as added TDD tasks; docs; the roadmap's "done" mark and learnings.
- **Done when:** every exit criterion below is walked and holds, chaining operations across slices rather than repeating each slice's own check (for example: pause, change speed while paused, skip back across a paragraph, resume, then reload the page mid-sentence). Fixes found by the walk land in this slice. The walk also judges the wait after a skip: Kokoro can't be interrupted, so a skip that lands while it is making a long sentence waits for it (about 3 s worst case, for a 33 s sentence); if it's noticeable, the fix is a design decision, not a bug. It also judges the click on pause and stop: the player cuts the audio instantly with no fade.

## Exit criteria

1. With the test article in the front tab, `uv run lector read` starts speaking within about a second of the model finishing loading.
2. The sentence highlight follows the audio through the article.
3. Every ⌥-key works on the page; a speed change in `"next"` mode lets the current sentence finish; `--changes now` restarts it; previous follows the 1.5 s rule.
4. The reading ends cleanly at the last sentence, on Ctrl-C, and on reload, navigation and closing the tab, and the page is left as it was.
5. A warm run makes no network connections, checked by watching the process's connections during a reading.
6. `lector.core` passes the import-boundary test.
7. All six gates are green.
