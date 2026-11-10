# Lector master roadmap

A living record of what we intend to build, phase by phase. This is **not** a detailed implementation plan: it captures intent and things we learn along the way. Each phase gets its own spec → plan → build cycle; update this file whenever designing or building one phase teaches us something about a later one.

The product design this roadmap grows from is [the 2026-11-07 design](superpowers/specs/2026-11-07-lector-design.md). It holds the behaviour the owner decided (shortcuts, the next-sentence rule, the popover, the menu), and each phase spec cites it rather than restating it.

Last updated: 2026-11-07 (written by `start-project`)

## Working model

- Each phase = its own spec → plan → build cycle (`start-phase`, then `continue-slice`).
- Within a phase, work is broken into small, interactive **slices** implemented together through the approval gate (see [../AGENTS.md](../AGENTS.md)).
- Phases are intent, not plans. Several carry an explicitly pinned **design spike**, a question to settle during that phase's `start-phase` rather than now.
- Refer to phases by **name** in prose ("the menu bar phase"), never by number alone, so a restructure doesn't rot references.

## Phases

### Phase 1 — Read the front tab (in progress)

**Design spec:** [superpowers/specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md](superpowers/specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md) · **Slice index:** [superpowers/plans/2026-11-07-lector-phase1-slices.md](superpowers/plans/2026-11-07-lector-phase1-slices.md)

The thinnest real version of Lector: a terminal command that reads the article in the front Safari tab aloud, with a sentence highlight and keyboard control on the page. It comes first because it proves the whole chain on real pages (engine, session, bridge, page script, and the page–app contract) using the mechanisms the prototypes already showed work. It also confronts the threading question (§8.2 of the design) while the session and bridge are still being shaped, not after.

- **Skeleton first.** Python package and TypeScript page-script toolchains, the compile of the page script into the Python package, the test harnesses, one trivial test per gate, the README's *Development* section, all gates green.
- **The headless core**, built before anything touches Safari: engine (Kokoro on CPU, read-ahead, cache keyed by sentence, voice and speed), player (`sounddevice`, pause writes silence) and session (reading position, commands, the next-sentence rule, the 1.5 s previous-sentence rule). One importable package with no Safari or AppKit imports, tested with a fake synth and a fake player.
- **The bridge:** in-process `NSAppleScript` `do JavaScript`, every call on one thread, a ~40 ms tick that pushes playback state in and drains commands out. The host runs an AppKit run loop from the start, so the menu bar phase adds a status item to a loop that already works.
- **A minimal page script:** the prototype's live-DOM extraction heuristic, `Intl.Segmenter` sentences, the sentence highlight through the CSS Custom Highlight API, the ⌥-keys, and a `destroy` that leaves the page as it was. No popover yet.
- **A reading ends** at the last sentence, on Ctrl-C, or when its page closes, reloads or navigates away.
- **Design spike (answered 2026-11-07): the main-thread tick under load.** It holds, with the timer in the common run-loop modes. See the tick-spike note below.
- **Design spike (answered 2026-11-07): the Python version.** 3.15. See the Python note below.
- **Open question (answered 2026-11-07):** a warm start does reach the Hugging Face Hub; `HF_HUB_OFFLINE=1` stops it at no cost. The engine slice sets it. See the offline guarantee thread below.
- **Open question (answered 2026-11-09):** the page–app contract's `window.__listen` is now `window.__lector`, in the typed contract the page-script slice built.

**Done when:** a terminal command reads the owner's test article in live Safari, speech starts within about a second once the model is warm, the sentence highlight follows the audio, and every control from §5.3–5.4 of the design works from the ⌥-keys: pause, sentence and paragraph skip, speed ±0.05 at the next sentence, and the previous-sentence rule. After the reading ends, the page is left as it was.

### Phase 2 — Reading any article

Turns the thin core into the full on-page experience, and makes it hold up on the sites the owner actually reads. It comes second because extraction across real sites is the design's biggest unknown (§8.1), and the corpus that answers it should shape the page script before the menu bar phase builds settings and controls around it.

- **Design spike (pinned): the extraction corpus.** Sample a broad, varied set of saved articles from the brickle app's bookmark database (`~/Code/brickle`), capture each from the owner's **live Safari** through the bridge (the serialized DOM after load), and keep the captures gitignored with the capture script committed. Then choose between the prototype's heuristic and Mozilla Readability.js run on a clone of the live DOM, judged against the corpus. This can't be done now: it needs the bridge from the first phase, and the choice should rest on the corpus, not on one article.
- **Extraction hardening** for what the corpus turns up: lazy-loaded content, single-page-app navigation, paywall overlays, iframes, private windows and tab groups (§8.1, §8.3). The page-script slice left these for it, since each needs real pages to judge: a `<br>` inside a block (it isn't text, so `line one<br>line two` reads as "line oneline two"); abbreviations that can end a sentence, such as St., Jr., No. and vs. (the page script joins only titles that come before a name); a page that changes after `init` (sentences and ranges are a snapshot, so content that loads lazily isn't read, and a range into nodes the page later removes highlights nothing); and a footnote marker in the middle of a sentence, which the highlight covers though its text isn't read.
- **Text clean-up before synthesis:** footnote markers, URLs, bracketed citations, image captions; sentences longer than Kokoro's ~510-phoneme chunk; Kokoro's reading of numbers, abbreviations and acronyms (§8.4).
- **The word highlight:** Kokoro tokens aligned to the page's sentence text as UTF-16 offsets, animated on the page from the playback position. The player's `position_s` counts audio handed to the device, about 15 ms ahead of what's heard, so correct it by the output latency (`outputBufferDacTime` in the callback's time argument) before animating against it.
- **The popover** (§5.3 of the design): shadow-DOM panel at the top right, ■ Stop reading, progress, transport, speed slider, voice menu, the "Follow along on page" checkbox; draggable, collapses to a pill.
- **Follow along, ⌥-click to jump, and start at the selection.**
- **Tab identity:** something sturdier than `tab N of window id W`, such as a per-reading token checked on every tick.
- **Saved settings:** one value per setting, last used wins, a JSON file under `~/Library/Application Support/Lector/`.
- **The debug panel:** the prototype's variant switcher and event log, hidden until the menu bar phase gives it a toggle.
- **Open question:** where does the "when changes apply" setting live before the menu exists? Probably the settings file plus the debug panel.

**Done when:** the test article and the brickle corpus read with the popover, both highlights, follow along and ⌥-click, and the page-script tests pass in Playwright WebKit against the corpus.

### Phase 3 — Menu bar app

Makes Lector something the owner reaches for without a terminal. It comes last because it's a front end on a session and bridge that by then are proven on real sites, and its settings mirror controls the popover already has.

- **The status item:** a monochrome template icon only, with the dropdown's first line showing "now playing" (page title, sentence N of M), then play/pause, Stop reading and skip (§5.2).
- **The settings in the menu:** voice, speed, when changes apply, follow along, the two shortcuts, launch at login, show debug panel.
- **The global shortcuts** (§5.1): ⌃⌥L Listen and ⌃⌥⇧L Read this tab instead, both changeable, plus the matching menu items.
- **Launch at login** and **first-run checks** (§5.5): the Apple Events setting, Automation permission, and the one-time downloads: Kokoro (`uv run hf download hexgrad/Kokoro-82M`) and the spaCy model wheel into `wheels/`, which the README's setup does by hand until then.
- **Audio device changes** mid-reading, such as headphones plugged in or unplugged.
- **Close the audio stream after a long pause.** A paused reading still writes silence through an open stream, which keeps the Mac awake; the player's `output` is opened once per reading, so the menu bar phase decides how long a pause may hold it.
- **Design spike (pinned): the global shortcut mechanism.** Carbon `RegisterEventHotKey`, which needs no Accessibility permission, through `quickmachotkey` or a small binding of our own. Settle it against the real run loop the first phase built.
- **Design spike (pinned): the login item mechanism.** A LaunchAgent plist versus anything newer that works without a bundled `.app`.
- **Open question:** the icon's design (a speaker or waveform that changes while reading is the starting idea).

**Done when:** Lector starts at login, both shortcuts and the menu drive a reading on any article from the corpus, first-run checks catch a disabled Apple Events setting and say exactly what to turn on, and the owner uses it daily for a week without opening a terminal.

## Cross-cutting threads

Pinned during the 2026-11-07 brainstorm (see [the design](superpowers/specs/2026-11-07-lector-design.md) §9) and during `start-project`.

- **Offline guarantee.** No text leaves the Mac and nothing reaches the network once setup is done. The first phase confirms a warm start makes no network calls; every phase that adds a dependency re-checks it; the menu bar phase's first-run flow is the only place downloads happen.
- **Security review.** "Allow JavaScript from Apple Events" lets any app the owner has allowed to automate Safari run JavaScript in open pages, and Lector's page script runs inside logged-in pages. macOS also attributes Lector's Automation permission to the Python interpreter that runs it, not to "Lector", so other scripts run by that interpreter could inherit it. Fed by the first phase (the bridge), the any-article phase (the page script's exposure to page JavaScript) and the menu bar phase (permissions, the login item and first run). Review before the owner relies on it daily.
- **Shortcut behaviour, revisit after use.** ⌃⌥L starts reading the front tab when nothing is reading. Otherwise it toggles pause until the reading ends (end of page, Stop reading, or the page closes). ⌃⌥⇧L, "Read this tab instead", replaces the current reading. Re-check against the owner's criteria (least surprise, never lose your place) after a few weeks of daily use following the menu bar phase.
- **Voice engine health.** kokoro hasn't released since 0.9.4 (April 2025) and caps Python below 3.13. Watch for breakage as torch and spaCy move. Qwen3-TTS 0.6B is the first alternative to benchmark against Kokoro if Kokoro disappoints or rots; the engine boundary keeps a swap local.
- **Media integration (later version).** Now Playing, the keyboard's play/pause key, AirPods and headphone buttons, and pausing when headphones are unplugged. Deferred by the owner; the first build has the shortcut, popover and menu only. The session's command interface should stay general enough for a media-remote front end.
- **Official release as a native Mac app (later).** The Python app proves the approach first. If Lector is ever released properly, it becomes a native Swift Mac app, a Safari Web Extension (which needs a native container app anyway), or both, with the Python engine running as a helper process behind the Swift shell until a native engine earns its place. A native app also fixes things the Python app can't: macOS sees today's app as "Python", not "Lector", and it gives easy access to Now Playing and media keys (see *Media integration*). The extension route needs a spike first: native messaging or a local connection, and the unsigned-extension toggle. Fed by the menu bar phase (what a daily-use Python app still lacks) and the security review.
- **Downloadable release packages.** Support packaging a release as a download that installs without the development toolchain, in particular with the compiled page script already inside so installers don't need Node. **Revisit trigger:** anyone besides the owner installing from source. Ship the compiled script in the release package (as Python projects with JavaScript assets ship built files in their wheels); don't commit it to git. A bundled `.app` (py2app or similar, ~1 GB with torch) is one form this could take; the native Mac app is another.
- **PDF reader** on the same engine: its own later phase or a separate project. The engine boundary exists for it.

## Cross-cutting notes / things learned

- **2026-11-07 (brainstorm and prototypes): what the prototypes measured.** Kokoro on CPU runs 8–10× faster than real time once warm (RTF ~0.10–0.13), and MPS was slower for sentence-sized input, so use CPU. Model load is ~3 s warm. In-process `NSAppleScript` takes ~2–3 ms per `do JavaScript` call, while `osascript` takes ~120 ms, too slow for a tick. Two threads calling `NSAppleScript` at once failed with error -1751. Word timestamps come from `kokoro` 0.9.4's `Result.tokens` (`start_ts`/`end_ts`, already scaled for speed). Details in §6 of the design and the prototype READMEs.
- **2026-11-07 (brainstorm): existing tools, and why none fits.** ReadRead (local Kokoro, word highlight) needs macOS 26 and reads in its own window, not the Safari page. Myna (local Kokoro) reads articles from Chrome only. The local Kokoro browser extensions (Chickadee, Audio Reader, catm) are Chromium-only. KO Reader costs money. Speechify, NaturalReader and ElevenReader are cloud services.
- **2026-11-07 (brainstorm): routes decided against.** Kokoro as a macOS system voice would fix only the voice, leave Spoken Content's controls, and need Swift. A Shortcut can't do live pause, skip or speed. A bookmarklet or userscript can't reach a local engine past page CSP and mixed-content rules. A Safari Web Extension is deferred, not rejected (see *Later packaging*).
- **2026-11-07 (`start-project`): phase order reshaped.** The design's §10 proposed engine core → Safari reading → menu bar app, with the first phase reading a text file. Reshaped, with the owner's agreement, so the first phase reads the live front tab end to end, because a first phase that never touches Safari proves nothing about the real seam and leaves the threading risk to the last phase.
- **2026-11-07 (`start-project`): stack research.** Current as of today: PyObjC 13.0, ruff 0.17, basedpyright 1.40, pytest 9.2, Python Playwright 1.64 with `pytest-playwright` 0.10; TypeScript 7.0 (the native Go compiler), esbuild 0.28, Biome 2.6. Rejected: `rumps` (no release since 0.4.0 in October 2022, and PyObjC is already a dependency), Astral's `ty` (still 0.0.x; revisit at 1.0), ESLint (Biome lints and formats one small script with no plugin setup). Playwright's WebKit is a patched upstream WebKit, not Safari, so a muted smoke test in real Safari stays part of verification.
- **2026-11-07 (Read the front tab `start-phase`): Python 3.15.** kokoro and misaki 0.9.4 declare `requires-python <3.13`, but uv ignores upper bounds on dependencies' `requires-python` (documented), and kokoro 0.9.4 synthesizes correctly with word timings on 3.12, 3.13, 3.14 and 3.15; torch 2.15, spaCy 3.8.18, blis and thinc all ship `cp315` macOS wheels. Pinned to 3.15 per the latest-stable rule. The design's "the stack doesn't support 3.15" was out of date.
- **2026-11-07 (Read the front tab `start-phase`): the tick spike.** One process holds a 40 ms main-run-loop tick (p50 40.0 ms, max 45.5 ms, none over 60 ms) while Kokoro generates on a worker thread and the audio callback runs, including with a menu open, as long as the timer is in the common run-loop modes; a default-mode timer fired 20 of ~100 times while the menu was open. Kokoro ran at RTF 0.15 median alongside it. A warm start contacts the Hugging Face Hub unless `HF_HUB_OFFLINE=1`, and loads just as fast with it. See [prototypes/tick-under-load/](../prototypes/tick-under-load/README.md).
- **2026-11-07 (Read the front tab `start-phase`): the page script is TypeScript, compiled into the Python package.** Owner's choice, after walking through the options. The compiled JavaScript is gitignored and written into the Python package; a hatchling build hook compiles it during `uv sync`, with uv's `cache-keys` re-running it when the TypeScript changes (to verify in the skeleton slice; fallback: an explicit `npm run build`, run by the test suite too, plus a startup check that refuses a compiled file older than its source). Rejected: committing the compiled file (every page-script change reviewed twice, plus a drift gate; release packages solve the no-Node install better, see *Downloadable release packages*), compiling at app startup (makes Node a runtime dependency), plain JavaScript with JSDoc types checked by `tsc` (verified to work with TypeScript 7, no build at all; set aside for TypeScript's own syntax). Page tests run under pytest through Python Playwright, so one runner covers both languages and the contract can be tested across the boundary; `@playwright/test` in Node was dropped.
- **2026-11-07 (Read the front tab `start-phase`): espeak-ng and long paths.** misaki's espeak-ng fallback ignores its data path when the virtual environment sits at a long path (~170 characters failed, ~100 worked) and exits the process with status 1. Scratch verification must keep its virtual environment at a short path.
