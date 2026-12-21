# Lector

Listen to Safari articles on your Mac, read aloud by a high-quality neural voice (Kokoro) that runs entirely on-device.

## About

### What it is

Press a shortcut on an article in Safari and Lector starts reading it aloud within about a second. A highlight follows the spoken sentence and word on the page. You can pause, skip by sentence or paragraph, start from any sentence, and nudge the speed in 0.05 steps (1.10×, 1.15×) without the audio stuttering. Controls live in a small panel on the page, in the menu bar, and on two global shortcuts.

It's a personal tool for one person at their desk: a Python menu bar app that runs the [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) voice locally and drives Safari from outside through AppleScript. An injected page script finds the article, draws the highlight and shows the controls. The full product design is in [docs/superpowers/specs/2026-11-07-lector-design.md](docs/superpowers/specs/2026-11-07-lector-design.md).

### Origin

On iOS, Safari's **Listen to Page** reads an article aloud with a good voice and simple controls, and it works fine away from the desk. Mac Safari doesn't have it. The Mac's fallback, Accessibility ▸ Spoken Content, isn't good enough: the voices sound poor (the Premium ones included), the speed control is too coarse, and the controls are limited. Even iOS jumps from 1× straight to 1.25×, when 1.1× or 1.15× is what you actually want.

A throwaway Kokoro script settled it. Its voice, with sentence and paragraph skipping and fine speed steps, beat every macOS Premium voice by a wide margin. The [prototypes](prototypes/) record that test and the Safari-side design session that followed.

**The name.** In Cuban cigar factories, a *lector* was paid to read newspapers and novels aloud to the workers while they rolled cigars. This tool does the same job: it reads to you while you work at your desk.

### Why not an existing tool

Nothing free and local does this in Safari (surveyed November 2026):

- **Spoken Content** (built in): poor voices, coarse speed, few controls. Making Kokoro a system voice would only fix the voice.
- **ReadRead** (local Kokoro, word highlight, PDFs): needs macOS 26, and reads in its own window rather than on the Safari page.
- **Myna** (local Kokoro): reads articles from Chrome only. The local Kokoro browser extensions (Chickadee, Audio Reader, catm) are Chromium-only too.
- **Speechify, NaturalReader, ElevenReader**: cloud voices. The article's text goes to a server, and the good voices cost a subscription.

### Guiding principles

- **Nothing leaves the Mac.** The only network use is the one-time downloads at setup. No cloud voice, no extraction service, no telemetry, and it never costs money.
- **How it reads waits; where it reads acts now.** A speed or voice change lets the current sentence finish. A skip or jump happens immediately. Playback never cuts off mid-sentence.
- **Never lose your place.** Read page on the page being read only pauses or resumes it, and Pause / Resume never changes pages, so a stray press of either is undone by pressing it again. Only Stop reading, or Read page in front of another page that has something to read, ends a reading.
- **Look, don't touch.** Highlighting never changes the page's DOM, and page CSS can't restyle Lector's controls.
- **The voice doesn't know about Safari.** The engine, player and session run headless, with no Safari or AppKit imports, so they're testable alone and a later PDF reader can reuse them.

### Stack

- **App:** Python 3.15, managed by `uv`. Kokoro-82M on the CPU (`kokoro`, with torch and spaCy), audio through `sounddevice`, and PyObjC for `NSAppleScript` and the menu bar's `NSStatusItem`.
- **Page script:** TypeScript, compiled to JavaScript inside the Python package when it's installed; the app injects that file into the page. It uses `Intl.Segmenter` and the CSS Custom Highlight API, and its UI lives in a shadow root. Node is needed to develop or install from source, never to run.
- **Checks:** pytest (including the page-script tests, run in WebKit through Playwright), ruff and basedpyright for Python; tsc and Biome for the page script.
- **Runs on:** macOS 15 on Apple Silicon, Safari with Settings ▸ Developer ▸ "Allow JavaScript from Apple Events" turned on. Installed as a per-user login item, not a bundled `.app`.

### Roadmap

Development proceeds in phases, each its own spec → plan → build cycle: **Read the front tab**, then **Reading any article**, then **On-page controls**, then **Menu bar app**. See [docs/roadmap.md](docs/roadmap.md). How we work: [AGENTS.md](AGENTS.md).

## Use

Turn on Safari's Settings ▸ Developer ▸ "Allow JavaScript from Apple Events". The first run asks macOS to let your terminal control Safari; allow it. Then open an article in Safari and, from the project folder:

```bash
uv run lector read                                   # the front tab, with the voice and speed last used (af_heart at 1.0 the first time)
uv run lector read --voice af_bella --speed 1.2      # for this run only; --speed is 0.5 to 2.0
uv run lector read --changes now                     # a speed change restarts the sentence, not the next one
```

Lector keeps the voice, the speed and when changes apply in `~/Library/Application Support/Lector/settings.json`, which it writes itself: a speed you change with ⌥− or ⌥= is where the next reading starts. What you give on the command line applies to that run only and isn't saved.

It finds the front tab, loads the voice (about 5 s), and reads from the first sentence, highlighting the sentence on the page. The terminal shows `sentence 12 of 307 · 1.10× · af_heart · paused`. With focus on the page, ⌥Space pauses and resumes, ⌥← and ⌥→ move by sentence, ⌥↑ and ⌥↓ by paragraph, and ⌥− and ⌥= change the speed by 0.05. Ctrl-C stops, and the page is left as it was. The reading also ends at the last sentence, or if the page reloads, navigates away or closes.

It reads the article on any page: the headline, standfirst, byline and date the page shows, then the body, with its headings, lists, tables and code as written. Captions, related and most-read lists, sign-up pitches and site boilerplate are skipped. Kokoro isn't given citation brackets or footnote numbers, and hears a web address in full without `https`, as "example dot com slash page". A page where nothing is found says `Nothing to read on this page.` A reading follows its tab when the tab is dragged to another place or window, or a tab before it closes, and works in private windows and tab groups.

`uv run lector app` puts Lector in the menu bar instead, as a speaker icon. Its menu reads the page, pauses and resumes the reading, stops it, moves a sentence forward or back, and quits; the first lines show the page's title and `Sentence 12 of 307 · 1.10× · af_heart`. From any app, ⌃⌥L reads the front Safari tab (with its page already being read, it pauses or resumes; with another page in front, it reads that page instead, unless the page has nothing to read), ⌃⌥R pauses or resumes whichever page is in front, ⌃⌥S stops the reading, and ⌃⌥] and ⌃⌥[ move to the next and previous sentence (the previous one restarts the sentence when it is more than 1.5 s in); each is shown beside its item in the menu and works with it open, and none needs a permission. The voice loads once, in the background, so the first reading waits for it and the rest start at once. Until the app is installed as a login item it runs from a terminal: Quit in the menu, or Ctrl-C, stops it, and a message (such as `Stopped.` or why a reading failed) shows in the menu and on standard error. Only one copy runs, and `lector read` refuses while the app is reading.

`uv run scripts/smoke_safari.py` checks the bridge and the page script in real Safari, in a window of its own that it opens and closes, without sound. It can't see what Safari paints, so after a change to how the page draws the highlight, listen with a real article and watch that each old sentence clears as the next one lights.

`uv run scripts/check_offline.py` runs `lector read` with the same options, on the front tab, and lists every hostname lookup and internet connection the process makes, however brief. It prints `No network use.` when a reading made none and exits 1 when it made any. It prints its process id first, so `lsof -i -p <pid>` can watch for anything native code does. Run it again whenever a dependency is added.

## Development

Needs macOS 15 on Apple Silicon, [uv](https://docs.astral.sh/uv/), and Node with npm (for the page script's compiler; Lector never runs it).

```bash
npm ci                              # TypeScript and Biome
curl -fsSL --retry 5 --retry-all-errors --create-dirs \
  -o wheels/en_core_web_sm-3.8.0-py3-none-any.whl \
  https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
                                    # once: spaCy's English model, which isn't on PyPI (uv sync needs it)
uv sync                             # Python 3.15, the dependencies, and the compiled page script
uv run hf download hexgrad/Kokoro-82M   # once: the voice, about 360 MB, into the Hugging Face cache
uv run playwright install webkit    # once per machine: the WebKit build the page tests use
```

`uv sync` bundles `page/main.ts` and the modules it imports with esbuild into `src/lector/safari/page_script.js` (gitignored) through `hatch_build.py`, and `uv run` recompiles it after any change under `page/`. Run `npm ci` before `uv sync`; the build stops with a message if you don't.

The gates, all green before every commit:

```bash
uv run pytest                 # Python tests, and the page-script tests in WebKit
uv run ruff check
uv run ruff format --check
uv run basedpyright
npm run check                 # tsc (type-check only)
npm run lint                  # Biome
```

The extraction corpus is the pages the reading is judged on, kept under the gitignored `data/corpus/`. `uv run scripts/capture_public.py` captures the public set (80 pages, about 7 minutes, in Playwright's WebKit). `uv run scripts/capture_corpus.py` captures a sample of your own brickle bookmarks from your own Safari, and is yours to run: `--dry-run` lists the sample without opening anything, and `--count 2` rehearses on two. It opens one Safari window and never closes it. A page already captured is kept, so a rerun fills the gaps; delete a capture's directory to take it again. `npm run build` also builds `scripts/capture.js`, the capture code. The replay test in `tests/page/test_corpus_replay.py` and the verdict test in `tests/page/test_corpus_verdicts.py` (each article you judged reads the body you said it should) skip when there are no captures or verdicts.

To hear the voice engine without Safari, run `uv run scripts/listen.py`. It speaks a sample, or your own text (`"Some text." --voice af_bella --speed 1.1`), through the player to the default output device.
