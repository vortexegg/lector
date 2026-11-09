# Lector Phase 1 — Slice Index

A living overview of the slices that make up Phase 1 (Read the front tab). This is **not** the detailed implementation: each slice's step-by-step plan is written just-in-time (see [../../../AGENTS.md](../../../AGENTS.md)). Source of truth for the design is [../specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md](../specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md).

Last updated: 2026-11-09 — slices 1 and 2 done; slice 3 in progress.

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

### Slice 3 — Engine (_in progress_)

- **Plan:** [2026-11-09-lector-phase1-slice3-engine.md](2026-11-09-lector-phase1-slice3-engine.md)

- **Goal:** sentences become audio with token timings on a worker thread, read ahead, cached, and offline.
- **Introduces:** the dependencies `kokoro`, `misaki[en]` and `en_core_web_sm` (declared, so `uv sync` installs the spaCy model); `lector.core.engine`: the `Synth` protocol, `Speech`, the Kokoro synth (`HF_HUB_OFFLINE=1` before import, CPU, chunk offsets for long sentences), the fake synth, the worker with priorities, cancellation and the cache.
- **Tests:** worker behaviour against the fake (priority order, cancelled requests dropped, cache hits, cache keyed by index, voice and speed); one real-Kokoro sentence offline, skipped when weights are absent.
- **Done when:** the real test passes on the owner's Mac with networking forced off; all gates green.

### Slice 4 — Player

- **Goal:** one sentence's audio plays from a callback, pauses as silence, and reports position and completion.
- **Introduces:** the dependencies `sounddevice` and `numpy`; `lector.core.player`: the callback player over `sounddevice`, with the device opened by a thin shell so the logic is testable without one.
- **Tests:** the callback called directly: position advances by frames, pause writes zeros and holds position, the finished flag at the buffer's end, a block that straddles the end.
- **Done when:** all gates green, and a muted run against the real output device opens and closes the stream cleanly.

### Slice 5 — Page script

- **Goal:** the page script finds the article, splits it into sentences, highlights the current one, turns ⌥-keys into commands, and leaves the page untouched.
- **Introduces:** the TypeScript page script in `page/` (extraction heuristic from the safari-ui prototype, `Intl.Segmenter`, the Custom Highlight API, ⌥-key handling, `init` / `tick` / `destroy` on `window.__lector`); the TypeScript contract types; the Python contract types in `lector.safari`; `tests/contract/` examples; `tests/page/fixtures/`.
- **Tests:** WebKit through Python Playwright on the fixtures: sentence and paragraph counts, highlight ranges for a given `cur`, each ⌥-key producing its command, the DOM identical before injection and after `destroy`; both sides round-tripping every contract example.
- **Done when:** all gates green, including `tsc` and Biome on the page script.

### Slice 6 — Tick shell

- **Goal:** an AppKit-hosted 40 ms tick drives the session, engine and player end to end against a fake page.
- **Introduces:** the dependency `pyobjc-framework-Cocoa`; `lector.app`: the AppKit host (accessory activation policy), the common-modes tick, the wiring between the main thread, the synth worker and the player, ending a reading, Ctrl-C reaching the run loop.
- **Tests:** the tick against a fake page and fake Safari: commands reaching the session, actions reaching the engine and player, a `"gone"` answer ending the reading, Ctrl-C shutting down cleanly, and the event order within a tick (a restart followed by a cache hit and a stale finished flag must not skip a sentence).
- **Done when:** a test run reads a fixture's sentences through the fake page with the fake synth and fake player to the end; all gates green.

### Slice 7 — Safari bridge and `lector read`

- **Goal:** `uv run lector read` reads the front Safari tab aloud with the sentence highlight and the ⌥-keys.
- **Introduces:** `lector.safari`'s bridge (in-process `NSAppleScript`, front window and tab, inject, `init`, the token-checked tick wrapper, Safari errors meaning the tab is gone, `destroy`); `lector.cli` with a `lector` console script and `--voice`, `--speed`, `--changes` and the terminal status line; the muted real-Safari smoke script in `scripts/`.
- **Tests:** the bridge's script building and answer parsing against a fake `NSAppleScript`; the smoke script run on request in a temporary window on a fixture page.
- **Done when:** the smoke script passes; the owner hears the test article read with the highlight and keys working; all gates green.

### Slice 8 — Close-out (phase exit walk)

- **Goal:** the phase's exit criteria hold against the running system.
- **Introduces:** fixes the walk finds, as added TDD tasks; docs; the roadmap's "done" mark and learnings.
- **Done when:** every exit criterion below is walked and holds, chaining operations across slices rather than repeating each slice's own check (for example: pause, change speed while paused, skip back across a paragraph, resume, then reload the page mid-sentence). Fixes found by the walk land in this slice.

## Exit criteria

1. With the test article in the front tab, `uv run lector read` starts speaking within about a second of the model finishing loading.
2. The sentence highlight follows the audio through the article.
3. Every ⌥-key works on the page; a speed change in `"next"` mode lets the current sentence finish; `--changes now` restarts it; previous follows the 1.5 s rule.
4. The reading ends cleanly at the last sentence, on Ctrl-C, and on reload, navigation and closing the tab, and the page is left as it was.
5. A warm run makes no network connections, checked by watching the process's connections during a reading.
6. `lector.core` passes the import-boundary test.
7. All six gates are green.
