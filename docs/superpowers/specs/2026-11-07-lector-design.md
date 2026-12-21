# Lector: product design

Status: brainstormed and agreed with the owner on 2026-11-07. This is the input for `/start-project`, which turns it into the README and roadmap. Each phase still gets its own spec from `/start-phase`.

Two kinds of decision appear below. **Owner** means the owner decided or explicitly approved it. **Claude's call** means the agent chose it and nobody has challenged it yet; treat it as a default you can revisit.

## 1. Why this exists

On iOS, Safari's "Listen to Page" reads an article aloud with a good voice and simple controls. The owner uses it away from the desk and is happy with it. **Mac Safari doesn't have it.** The Mac's fallback is Accessibility ▸ Spoken Content, and the owner finds it unacceptable: the voices sound poor (the Premium ones included), and the speed control is too coarse and the controls too limited.

Lector fills that gap for one person at their desk. It reads the current Safari article aloud with a high-quality neural voice that runs entirely on the Mac, with controls at least as good as iOS's.

**The name:** in Cuban cigar factories a *lector* read newspapers and novels aloud to the workers while they rolled cigars. That's this tool's job too: reading to the owner while they work.

**Success looks like this:** on an article in Safari, the owner presses a shortcut and hears natural speech within about a second. They can pause, skip by sentence or paragraph, and nudge the speed to 1.10× or 1.15× without the audio stuttering. A highlight follows the spoken words. They reach for it every time they'd otherwise read a long article on the Mac.

## 2. Goals, non-goals and anti-goals

**Goals**

- Read the main text of the front Safari tab aloud with Kokoro-82M, running locally.
- Start, pause and resume; skip forward and back by sentence and by paragraph; start from any sentence.
- Speed in 0.05 steps from 0.5× to 2.0×, without quality loss. Kokoro's native `speed` parameter does this.
- Highlight the current sentence and the current word on the page, and optionally scroll to follow.
- Keep the speech engine independent of Safari, so a later PDF reader can reuse it.

**Non-goals**

- Listening away from the desk. iOS already covers that.
- Other browsers, iOS, and distribution to anyone but the owner (no App Store, no notarized builds).
- Saving audio files, playlists, or queuing several pages.
- Voice cloning or custom voices.
- PDFs in the first build. They're a later project on the same engine (§9).

**Anti-goals.** Any of these makes the tool a failure even if it otherwise works.

- **Text leaving the Mac while in use.** No cloud TTS, no fetching the page from a third-party extraction service, no telemetry. One-time downloads at setup (model weights, Python packages, spaCy's `en_core_web_sm`) are fine.
- **Costing money**, now or later.
- **Jarring playback.** A settings change must not cut off the sentence being spoken (see the next-sentence rule in §5.4). Gaps between sentences must stay short.
- **Breaking the page.** The page's DOM isn't modified for highlighting, and the UI can't be restyled by page CSS.

## 3. Constraints

- **Fluency goal and the page script's language** were settled on 2026-11-07. **Owner:** no fluency goal for now, and the page script is TypeScript, compiled into the Python package (see the roadmap's notes).

- **Hardware and OS:** MacBook Pro, M4 Pro, 48 GB, macOS 15.8 (Sequoia). Safari on this machine supports the CSS Custom Highlight API and `Intl.Segmenter`; both were checked live.
- **Languages the owner knows:** Python, TypeScript/JavaScript, Java, a little Rust, and no Swift or Xcode. **Owner:** the first build needs no Xcode or Swift.
- **Python version:** managed by `uv`. **Superseded (2026-11-07, Read the front tab `start-phase`):** this said 3.12 or 3.13, because the stack didn't support 3.15. A spike found kokoro 0.9.4 working on 3.12 through 3.15 with prebuilt wheels throughout, so the project pins 3.15. See the roadmap's Python note.
- **Safari setting:** Settings ▸ Developer ▸ "Allow JavaScript from Apple Events" must stay on (it already is). **Owner** accepted the trade-off: any app the owner has allowed to automate Safari can run JavaScript in open pages. macOS still asks per app before allowing automation.
- **Workflow:** the project follows the owner's agentic-workflow kit (`AGENTS.md`): phases, slices, per-file approval for functional code, and the owner commits.

## 4. Architecture

**Owner:** a menu bar app (the "design A" route). A Python process runs the voice engine and plays audio. It drives Safari from outside through AppleScript, injecting a page script that finds the text, draws the highlight and shows the controls. A Safari Web Extension was considered and deferred (§9).

```
 ┌───────────── Safari tab ─────────────┐        ┌──────────── Lector (Python, menu bar app) ─────────────┐
 │ page script (injected)               │        │ Menu bar UI: icon, menu, settings, global shortcut     │
 │  • find the article in the live DOM  │        │ Session: reading position, commands, state machine     │
 │  • split into sentences              │◄──────►│ Safari bridge: in-process NSAppleScript `do JavaScript`│
 │  • sentence + word highlight         │  tick  │ Engine (Safari-agnostic, reusable for PDFs):           │
 │  • popover controls (shadow DOM)     │ ~40 ms │   Kokoro on CPU, read-ahead, per-sentence word timing  │
 │  • ⌥-keys, ⌥-click to jump           │        │ Player: sounddevice output, pause = silence            │
 └──────────────────────────────────────┘        └────────────────────────────────────────────────────────┘
```

### 4.1 The parts

| Part | Responsibility | Knows about Safari? |
| --- | --- | --- |
| **Engine** | Turns a sentence into audio plus word timing. Reads ahead and caches by `(sentence, voice, speed)`. | No. The PDF project reuses it. |
| **Player** | Plays one sentence buffer at a time, pauses, reports position. | No |
| **Session** | One reading of one document: the sentence list, current position, voice and speed now and pending, commands (next, previous, jump, …). | No. It takes a list of sentences with paragraph indexes. |
| **Safari bridge** | Finds and addresses the tab, injects the page script, runs the tick. | Yes |
| **Page script** | Extraction, segmentation, highlighting, popover UI, keys, click-to-jump. Holds no playback logic. | Lives in the page |
| **Menu bar app** | Icon, menu, settings, global shortcut, login item, first-run checks. | Through the bridge |

**Claude's call:** the engine, player and session form one importable package with no Safari or AppKit imports, so tests and the future PDF reader can drive them headless.

### 4.2 The page–app contract (proven in the prototype)

- **Inject:** the bridge runs the page script, which sets `window.__listen` and returns `"ok"`.
- **Init:** `__listen.init({voices})` returns `{sentences: [{t, p, tag}]}`, where `t` is the sentence text exactly as it appears on the page, `p` is the paragraph (block) index, and `tag` is the element's tag.
- **Tick:** about every 40 ms, `__listen.tick(state)` returns the list of UI commands queued since the last tick. `state` carries `seq, cur, n, paused, done, pos, speed, playingSpeed, voice, playingVoice, mode, status, log[]`, plus `words` once per new sentence.
  - `words` is a list of `[start_s, end_s, utf16_start, utf16_end]`, relative to that sentence's text. The page animates the word highlight locally from `pos`, so word changes don't wait for a tick.
- **Commands:** `toggle, next, prev, nextPara, prevPara, jump{i}, speed{delta}, setSpeed{value}, voice{voice}, mode{mode}, close`.
- **Destroy:** `__listen.destroy()` removes the UI, highlights and listeners and leaves the page as it was.

The page never initiates contact with the app. Everything flows through the app's tick, which avoids Safari's mixed-content and CSP limits on pages calling `localhost`.

## 5. Behaviour

### 5.1 Starting and stopping (owner-approved proposal)

- **A reading** is one page being read, from start until it **ends**. It ends when it reads past the last sentence, the owner presses **Stop reading**, or its page closes, reloads or navigates away. Pausing doesn't end it.
- **Amended 2026-12-20 (owner, menu bar slice 4b).** The two shortcuts below, Listen and Read this tab instead, were built as designed and then replaced, after the owner used them, by **Read page** (⌃⌥L) and **Pause / Resume** (⌃⌥R), with Stop reading, Next sentence and Previous sentence on ⌃⌥S, ⌃⌥] and ⌃⌥[. **Read page** reads the front Safari tab when nothing is reading; pauses or resumes the reading when the front tab is its page; and in front of another page, checks that page first and replaces the reading only if it has something to read. **Pause / Resume** pauses or resumes whichever page or app is in front, and never changes pages. The menu bar phase's spec §5.3 has the details; the original design follows, for the record.
- **⌃⌥L, Listen** (owner; replaced 2026-12-20, above):
  - **No reading in progress:** start reading the front Safari tab.
  - **A reading in progress, playing or paused:** toggle pause, whichever tab or app is in front. A stray press is undone by pressing again, and this shortcut never discards a reading.
- **⌃⌥⇧L, Read this tab instead** (owner; the exact chord is Claude's call; replaced 2026-12-20, above): end any reading in progress and start reading the front Safari tab. With nothing reading, it does the same as ⌃⌥L.
- **Stop reading** (owner) is a separate control from pause. It's in the popover and in the menu. Afterwards the next Read page starts fresh on the front tab.
- The shortcuts can be changed in settings (built in until the shortcut recorder; roadmap). The menu offers each command with its shortcut beside it.
- **Where reading starts:** if text is selected, at the sentence containing the selection's start. Otherwise at the first sentence.
- **Only one page reads at a time.**
- Audio continues while the owner switches tabs or apps.
- Closing, reloading or navigating the tab ends the session and removes the overlay.

### 5.2 The menu bar (owner)

- **The menu bar itself shows only an icon**, a monochrome template image that adapts to light and dark like other menu bar icons. **Claude's call:** a speaker or waveform symbol that changes slightly while reading.
- **The first line of the dropdown is "now playing":** page title and "sentence N of M". Next come play/pause, **Stop reading** and skip.
- **Settings in the menu** (owner-approved):
  - voice
  - speed
  - **when changes apply**: next sentence (default) or immediately with a restart of the sentence (owner)
  - follow along
  - the two keyboard shortcuts
  - launch at login
  - show debug panel
- Then Quit.

### 5.3 On the page (owner)

- **Popover-style panel** at the top right of the page, containing:
  - title row with **■ Stop reading**. Claude's call: this replaces the prototype's ✕, so there's exactly one way to end a reading from the page, and collapsing to the pill is how to get the panel out of the way without stopping.
  - progress bar and "sentence N of M"
  - ⏮ previous paragraph · ◀ previous sentence · play/pause · ▶ next sentence · ⏭ next paragraph
  - speed − / value / + and a 0.5–2.0 slider in 0.05 steps
  - voice menu
  - **"Follow along on page" checkbox, on by default** (owner)
- **Claude's calls, approved:**
  - No pointer arrow, since there's no toolbar button for it to point at.
  - The panel can be dragged.
  - It collapses to a small play/pause pill.
- **Highlight (default "both"):** the current sentence gets a soft yellow background and the current word a stronger orange. Both use the CSS Custom Highlight API, so the page's DOM is never modified.
- **Follow along:** keeps the spoken sentence in view. It holds off for 4 s after the owner scrolls by hand. Turning it on snaps back to the current sentence.
- **⌥-click** a sentence to read from there (default).
- **Keys** while the page has focus:
  - ⌥Space play/pause
  - ⌥← / ⌥→ sentence
  - ⌥↑ / ⌥↓ paragraph
  - ⌥− / ⌥= speed
- **Previous sentence:** more than 1.5 s into a sentence, it restarts that sentence. Otherwise it goes to the one before.
- **The prototype's variant switcher and event log** become a hidden debug panel, toggled from the menu (Claude's call, approved).
- **Settings are global, not per site** (Claude's call, approved). Follow, speed, voice and change mode persist across sessions. **Claude's call:** in a JSON file under `~/Library/Application Support/Lector/`.
- **Claude's call: one value per setting, and the last one used wins.** There's no separate "default" and "this session" value. Changing speed on the page changes what the menu shows and what the next page starts with, and the reverse is true too. The value is written to disk when it changes.

### 5.4 The next-sentence rule (owner)

A change to **how** it reads, such as speed or voice, lets the current sentence finish and applies from the next one. A change to **where** it reads (skip, jump, previous) acts immediately. While a change is pending, the new value shows in the accent colour.

A menu setting switches to "immediately": the sentence restarts with the new value.

Mechanically, read-ahead generates from `cur + 1` while a sentence plays, so the next sentence is usually ready before it's needed.

### 5.5 First run (owner-approved proposal)

- Check that "Allow JavaScript from Apple Events" is on, and that macOS has granted Automation permission for Safari. If either is missing, explain exactly what to turn on.
- Download the Kokoro weights and `en_core_web_sm` once. After that, nothing goes over the network.

### 5.6 Packaging (Claude's call, owner-approved)

A `uv`-managed Python app installed as a per-user login item. A bundled `.app` (py2app or similar, roughly 1 GB because of torch) is deferred (§9).

## 6. What the prototypes established

Both prototypes live in `prototypes/`, each with a README.

- **`prototypes/kokoro-voice/`:** terminal player. The owner rated Kokoro well above every macOS Premium voice. Testing it settled the next-sentence rule.
- **`prototypes/safari-ui/`:** the real architecture in throwaway form. The owner chose the popover and default options here.

Facts measured on the owner's Mac:

| Finding | Detail |
| --- | --- |
| Kokoro speed | CPU RTF ~0.10–0.13 warm (8–10× faster than real time). MPS was slower for sentence-sized input, so use CPU. Model load ~3 s warm. |
| Word timing | `kokoro` 0.9.4 English tokens have `start_ts`/`end_ts`, already scaled by `speed`. Chunks within a long sentence need an offset. |
| Token-to-page alignment | Search each token sequentially in the page's sentence text, after a same-length substitution of curly quotes and NBSP. Offsets are converted to UTF-16 for JavaScript. Punctuation tokens are skipped. |
| Bridge latency | In-process `NSAppleScript` `do JavaScript` takes ~2–3 ms per call. `osascript` takes ~120 ms, too slow for a tick. |
| Threading | Two threads calling NSAppleScript at once failed with error -1751. Make every Safari call from one thread; Apple's guidance is the main thread. **Verify** that a main-thread AppKit timer gives a steady 40 ms tick alongside the menu bar run loop. |
| Extraction | On the test article: the `article`/`main` with the most `<p>` text (fallback: the element directly holding the most `<p>` text), leaf blocks `h1–h6, p, li, blockquote, dd`, with nav, aside, footer and share widgets dropped. Result: 72 blocks, 307 sentences, no cookie banner. **Only one site has been tested.** |
| Test article | `https://www.equator.org/articles/arundhati-roy-artificial-intelligence` (~5,000 words) |

## 7. Left to the builder

- **Menu bar framework:** `rumps` or PyObjC `NSStatusItem` directly.
- **Global shortcut mechanism:** e.g. Carbon `RegisterEventHotKey` through PyObjC, which needs no Accessibility permission, versus an event tap, which does.
- **Login item mechanism:** e.g. a LaunchAgent plist.
- **Settings file format and location details.**
- **Tab identity.** The prototype addresses `tab N of window id W`, which breaks if tabs are reordered. Something sturdier is needed, such as checking a per-session token stored in the page on every tick.
- **Extraction robustness across real sites.** Choose between the prototype's heuristic and Mozilla Readability.js, applied to the live DOM. **Claude's call on the corpus mechanism:** capture each page from the owner's **live Safari** through the bridge (serialized DOM after load), not with a fetch script. That covers sites behind a login or paywall, matches what the page script actually sees, and keeps the corpus gitignored as real data. Commit the capture script, never the captures.
- **Text clean-up before synthesis:** footnote markers, URLs, bracketed citations, image captions. Also handling for sentences longer than Kokoro's ~510-phoneme chunk (Kokoro splits them internally; the prototype concatenates the chunks).
- **Audio device changes** mid-session, such as headphones plugged in or unplugged.
- **Voice list order and naming in the UI.** The prototype offered 13 American and British English voices, `af_heart` first.

## 8. Risks and open questions

1. **Extraction on sites other than the test article** is the biggest unknown. Lazy-loaded content, single-page-app navigation, paywall overlays and iframes are all untested.
2. **The tick on the main thread** has to coexist with menu responsiveness. Each call is about 3 ms, so it should be fine, but nobody has measured it inside a real AppKit app.
3. **Private windows and tab groups:** untested whether `do JavaScript` reaches them.
4. **Kokoro text normalization** of numbers, abbreviations and acronyms in real articles hasn't been reviewed beyond the test article.

## 9. Later, by name

| Item | Home |
| --- | --- |
| PDF reader using the same engine | Its own later phase or separate project. The engine boundary in §4.1 exists for it. |
| Safari Web Extension packaging: toolbar button, no Apple Events setting | Later roadmap thread. The page script carries over; the bridge would become native messaging or a local connection, which needs a spike first. |
| Bundled `.app` | Later roadmap thread. |
| Alternative voices, e.g. Qwen3-TTS 0.6B if Kokoro ever disappoints | Roadmap thread. Benchmark against Kokoro first. |
| Media integration: Now Playing, the keyboard's play/pause key, AirPods and headphone buttons, pause when headphones are unplugged | **Owner:** deferred to a later version. Roadmap thread. The first build's controls are the shortcut, the popover and the menu only. Keep the session's command interface general enough that a media-remote front end can send the same commands. |
| Extraction test corpus drawn from the owner's brickle bookmarks | **Owner:** deferred. A broad, varied sample of saved articles from the brickle app's database (`~/Code/brickle`), captured through live Safari (§7). Pinned to the Safari reading phase. |
| Kokoro as a macOS system voice (`AVSpeechSynthesisProviderAudioUnit`) | **Decided against.** It would only fix the voice and leave the owner with Spoken Content's controls, and it needs Swift. |
| Shortcuts or Automator front end | **Decided against.** One-shot runs can't support live pause, skip or speed. |
| Bookmarklet or userscript front end | **Decided against.** Page CSP and mixed-content rules block talking to a local engine. |

## 10. Suggested phase outline (for `/start-project` to confirm)

1. **Engine and session core:** the Safari-agnostic package with a headless test harness (fake synth, fake player) and a CLI player like the prototype. Done when a CLI reads a text file with every control from §5.4 and §5.3's previous-sentence rule.
2. **Safari reading:** bridge plus page script, run from the CLI. Done when the test article and a corpus sampled from the owner's brickle bookmarks read with the popover, both highlights, follow and ⌥-click. Building that corpus is a pinned design spike for this phase.
3. **Menu bar app:** icon, menu, settings, shortcut, login item, first-run checks. Done when the owner uses it daily without a terminal.

**Testing approach (Claude's call):**
- Unit tests for alignment, segmentation hand-off and the session state machine, with no audio and no Safari.
- Page-script tests in Playwright WebKit against the gitignored site corpus.
- A manual, muted smoke test of the bridge in real Safari. The prototype's harness showed how.
