# Lector Phase 3 — Menu bar app

Status: design agreed 2026-12-12 (brainstormed through `start-phase`, 2026-12-11 to 12); amended 2026-12-13 (the shortcuts built in, the settings file Lector's to write) 2026-12-20 (the shortcuts as built) and 2026-12-20 again (slice 4b: Read page and Pause / Resume in place of Listen and Read front tab instead, and a chord for every reading command).

Companion documents: [roadmap](../../roadmap.md); [the product design](2026-11-07-lector-design.md), whose §5.1 (starting and stopping), §5.2 (the menu bar) and §5.5 (first run) this phase builds and cites as "design §N"; [the first phase's spec](2026-11-07-lector-phase-1-read-the-front-tab-design.md), which built the session, engine, player, tick, host and bridge this phase reuses, and whose invariants still hold; [the any-article phase's spec](2026-11-12-lector-phase-2-reading-any-article-design.md), which settled what gets read and how a reading follows its tab; [AGENTS.md](../../../AGENTS.md); and the spikes behind this spec, [prototypes/hotkey](../../../prototypes/hotkey/README.md) and [prototypes/login-item](../../../prototypes/login-item/README.md).

## 1. Purpose and scope

Lector today is a terminal command: `uv run lector read` reads the front Safari tab and exits. This phase makes it an app the owner reaches for without a terminal: it starts at login, waits in the menu bar with Kokoro loaded, and starts or pauses a reading from a global shortcut or its menu. It also gives the owner a way to flag a page that reads wrong, which the roadmap's report-driven extraction threads have been waiting for. It reuses the reading as built, and changes how a reading is started and ended, not how it reads.

In scope:

- **The app:** one long-running process (`lector app`) with a status item and its menu, Kokoro loaded once, and at most one reading at a time.
- **The global shortcuts** (design §5.1): ⌃⌥L Read page, ⌃⌥R Pause / Resume, ⌃⌥S Stop reading, ⌃⌥] Next sentence and ⌃⌥[ Previous sentence, built in; changing them waits for the shortcut recorder (§7). (Slice 4 built ⌃⌥L Listen and ⌃⌥⌘L Read front tab instead; slice 4b replaced them, §5.3.)
- **Stop reading**, from the menu (moved in from the on-page controls phase).
- **Saved settings:** one JSON file, the last value used wins (moved in from the on-page controls phase).
- **Messages without a terminal:** notifications for what needs acting on, and the last message as a line in the menu.
- **Install and launch at login:** `lector install` downloads Kokoro's weights if they're missing, builds `~/Applications/Lector.app` and its LaunchAgent; `lector uninstall` removes both.
- **First-run checks** (design §5.5): the Apple Events setting, the Automation permission and the downloads, each with a message saying exactly what to do.
- **Audio:** the output changing mid-reading pauses the reading; a long pause closes the output so the Mac can sleep.
- **Flag a page that reads wrong**, kept under `data/flags/` with a copy of the page.
- **The security review**, before the owner relies on Lector daily (the roadmap's *Security review* thread).
- **Type-checking `scripts/`** (roadmap), since the install step adds code there or beside it.
- **An interactive design session** for the icon and the menu's look.

`lector read` stays, sharing the reading code and the settings file: the walks and the smoke script use it.

## 2. Guiding principles

All the project principles in [AGENTS.md](../../../AGENTS.md) apply. This phase leans hardest on four:

- **Nothing leaves the Mac.** `lector install` is the only command that reaches the network, for the one-time downloads. The app's start, its readings and its menu make no network connection.
- **Never lose your place.** Read page on the page being read only pauses or resumes it, and Pause / Resume never changes pages, so a stray press of either is undone by pressing again. Only Stop reading, Read page in front of another page that has something to read, the end of the page, the page going away, or quitting Lector ends a reading; a page with nothing to read, or a Safari error, leaves it as it was. A change of audio output pauses rather than ends, and never plays an article out loud unannounced.
- **The voice doesn't know about Safari.** Stop reading and the pause on an output change are session commands in `lector.core`, so a later front end (media keys, a PDF reader) sends the same ones. The settings file, the menu, the shortcuts and the install live outside `lector.core`.
- **How it reads waits; where it reads acts now.** A speed or voice change from the menu follows the next-sentence rule like one from the page.

Phase-specific:

- **One process, one thread owns state.** The status item, the menu's actions, the shortcut handler and the tick all run on the main thread, and a shortcut or menu action reaches the reading as a command taken in the tick's command step, like a key on the page. Only Kokoro's load, the engine's synthesis and the audio callback run elsewhere, as today.
- **The owner's machine is installed by the owner.** The install command, `launchctl`, privacy prompts and Safari's settings are the owner's to run and answer. Code that writes into the home folder takes its paths as arguments, so tests run against a temporary folder.

## 3. Context: what shaped the design

- **The phase order was swapped** (owner, 2026-12-11). The roadmap had the on-page controls next and the menu bar last. Until the menu bar phase every reading starts from a terminal, which already shows the status line and takes Ctrl-C, and the on-page controls mostly repeat the ⌥-keys for someone at the keyboard. Building the menu bar first gives daily use sooner, starts the flagged pages the extraction threads wait on, and lets the popover be designed against real use. Stop reading and saved settings, which the menu needs, moved in; the on-page controls phase keeps the rest. The two spikes run at that phase's start before the swap are recorded in the roadmap for it.
- **Spike: the global shortcut mechanism** (pinned; [prototypes/hotkey](../../../prototypes/hotkey/README.md), 2026-12-11). Carbon's `RegisterEventHotKey` is what the Swift shortcut libraries (KeyboardShortcuts, HotKey, MASShortcut) still use, and it needs no Accessibility or Input Monitoring permission; event taps and `NSEvent` global monitors do. PyObjC 13 has no wrapper for it, and `quickmachotkey` (2025.7.28) has no way to unregister a shortcut, so the spike called HIToolbox through `ctypes`. **On the owner's Mac (macOS 15.8):** both ⌃⌥L and ⌃⌥⇧L registered with no prompt; a press reached the spike with Safari and with VS Code in front, and nothing reached the front app; registering a chord the process already holds fails with -9878, but a chord another app holds registers without complaint and both apps act on the press (the owner's other menu bar app uses ⌃⌥⇧L, so the default became ⌃⌥⌘L); ⌥L alone registered, so macOS 15.0's refusal of Option-only shortcuts doesn't bite here. **Presses made while the spike's own menu was open were held back and all delivered when it closed.** The owner checked other menu bar apps: Amethyst's shortcut, pressed with a menu open, closes the menu and acts at once, which is the behaviour to match (§9).
- **Spike: the login item mechanism** (pinned; [prototypes/login-item](../../../prototypes/login-item/README.md), 2026-12-12). Research: `SMAppService` needs a signing identity and isn't reported working with an ad-hoc signature; a LaunchAgent in `~/Library/LaunchAgents` needs none. macOS attributes the Automation permission to the "responsible code", so a LaunchAgent running the virtual environment's Python asks as Python, as today. Four throwaway apps tested what changes that, on the owner's Mac: an app whose program is a shell script that `exec`s Python asked as "python3.15"; one whose script runs Python as a child gave no prompt (Python's grant from the step before covered it); **one whose program is a small compiled launcher that `posix_spawn`s Python and waits asked as "LectorSpawn"**; and the same launcher under a fresh bundle id, started only by a LaunchAgent bootstrapped from `~/Library/LaunchAgents`, asked as "LectorAgent", raised a "Background Items Added" notification naming it, and was listed under Allow in the Background as "LectorAgent (Item from unidentified developer.)" once System Settings was reopened. `clang` and `codesign` come with the Command Line Tools and macOS, so no Xcode is needed.
- **Kokoro in memory** (measured 2026-12-11): loading takes 3.3 s and holds about 1.75 GB once loaded, about 4% of the owner's 48 GB. **Adopted** (owner): load it when the app starts and keep it; unloading after an idle stretch is in the roadmap for if memory ever matters.
- **Rejected shapes for the app:** running `lector read` per reading (Kokoro would load each time); a menu bar process plus a reading service (a crash while reading couldn't take the menu down, but it needs inter-process messages and splits the question of which process holds the Safari permission).

## 4. Data model and contracts

No database. Two files the app owns (settings, flags) and one bundle it builds (`Lector.app`).

### 4.1 What changes, and which slice introduces it

**A reading started and ended from inside the run loop.** Today `host.read` runs AppKit's main loop until its one reading ends, then returns. The reading's lifetime (the engine, the audio output, the `Reader`, the page) becomes something a caller starts and that ends itself in a tick, inside a run loop that keeps running; `lector read` runs the loop until its one reading ends, and the app runs it until Quit. The close order stays the first phase's: the page destroyed (unless gone), then the output, then the engine. The engine takes a synth it doesn't own, so Kokoro outlives every reading. **As built (slice 1):** `OpenReading` in `lector.app.host` opens the engine, the audio output and the `Reader`, and in the tick that ends the reading closes them in that order, leaving the page first unless it has gone. Its `tick` never raises, since an exception out of a run-loop timer stops the timer: an error from the reading or from leaving the page is kept as `error` for the caller. It waits for the sentence the engine is making, so a reading's end can take up to about half a second with Kokoro. **Quit is the exception (slice 3):** the app is about to exit, so it abandons the engine (`Engine.abandon`) and doesn't wait; the synth worker is a daemon thread, and exiting while it is inside Kokoro was clean in 8 of 8 trials. A reading ended any other way still waits, because the next reading shares the synth. `read` is `run` around one `OpenReading`; the app will tick several in turn. `lector read` is unchanged apart from the lock below.

**The session's two new commands** (`lector.core.session`):

- **Stop reading** (`StopReading`) ends the reading. The session's `End` action gains a reason, `"finished"` or `"stopped"`, so the reader's `Ended` reasons gain `"stopped"`; it also cancels what the engine was asked to make. `lector read` says "Stopped." for it, with exit status 0, where Ctrl-C stays `"interrupted"` and 130.
- **Pause** (`PauseReading`) pauses a playing reading and does nothing to a paused one (unlike `Toggle`); the reader gives it when the audio output changes (§5.5).
- **The app gives the reader commands** through `Reader.give` (and `OpenReading.give`), taken in the tick's command step after the page's own, so a pause from the menu and a toggle on the page in one tick mean the same thing every time.

**The page–app contract:** `InitAnswer` gains `title`, the page's `document.title` with whitespace collapsed, for the menu's first line. It arrives with its first reader, as the first phase's spec planned for each field. Python's `parse_init` checks it. **As built (slice 3):** `Tab.start` answers an `InitAnswer(title, sentences)`, both sides and the contract's example carry the title, the page script collapses its whitespace, and Python's `parse_init` requires it to be text.

**The settings file**, `~/Library/Application Support/Lector/settings.json`:

```json
{
  "voice": "af_heart",
  "speed": 1.1,
  "changes": "next"
}
```

- **Lector writes the file; the owner isn't expected to** (owner, 2026-12-13). Every setting in it is changed from the menu or the page, and the file only keeps the choices between runs.
- One value per setting; the last one used wins (design §5.3). A change made from the menu, or during a reading from the page (⌥= or ⌥−, in the app or under `lector read`), is written when it is made. `lector read` starts from the file too; its `--voice`, `--speed` and `--changes` apply to that run only and aren't written.
- **Two writers share the file** (the app and `lector read`, and the owner can still open it), so a change re-reads the file and writes only the key that changed, keeping every other value as it stands, including one the app can't use. The app reads the file at start and again at each reading's start.
- **The shortcuts aren't in the file this phase** (owner, 2026-12-13): the chords are built in, and the shortcut recorder (roadmap) brings their setting together with the menu item that changes it, so no setting is ever changed by typing into the file.
- A missing file means the defaults, written on the first change. A missing key takes its default; an unknown key is ignored. A file that can't be read, or a value out of range (a speed outside 0.5–2.0, an unknown voice), never stops the app: that value takes its default and a notification says which. A change to a file that can't be read isn't written, so nothing in it is lost; the change holds for that reading only, and a message says it wasn't saved.
- Written to a temporary file and renamed over the old one, so a crash never leaves half a file.
- Follow along arrives with the on-page controls phase; the file's shape takes new keys without a version number.
- **As built (slice 2):** `lector.app.settings` has `load(path)`, which answers the settings and a sentence for each value or whole file it set aside; `save(path, key, value)`, which re-reads the file, replaces the one key and renames a temporary file over it, raising `NotSaved` with the file untouched when it can't read or write; and `Remember`, given the reading after every tick, which saves each setting that changed since the tick before and keeps a failed save as `problem`. A speed is snapped to its 0.05 step by the session's now-public `snap_speed`, so the snap at a reading's start isn't taken for a change. `lector read` loads the file once it holds the reading lock, prints what the file gets wrong to standard error, lays the command line's settings over it for that run, and prints a change that couldn't be saved after the reading ends. The voice rule (a name starting `a` or `b`) is shared by the file and the flags; checking a voice against the downloaded ones is the menu's.

**A flagged page**, `data/flags/<YYYY-MM-DD-HHMMSS>/` in the project (gitignored, like the corpus):

- `flag.json`: the page's address and title, when it was flagged, the sentence being read (its index and text) and whether the reading was still going, the reading's sentence texts, and the owner's note (optional, possibly empty).
- `page.html`: a copy of the page in the corpus capture's format (`page/capture.ts`), so the review view can show it with what was read marked; absent when the page has gone by the time of the flag.
- Kept apart from `data/corpus/`, because every capture there is checked by `uv run pytest` and a page flagged for reading wrong would turn the gates red with no code changed. Moving a flag into the corpus is a deliberate step, with a verdict.

**`Lector.app` and its LaunchAgent**, built by `lector install`:

- `~/Applications/Lector.app`: an `Info.plist` (bundle id `local.lector`, name Lector, `LSUIElement` so there's no Dock icon, `NSAppleEventsUsageDescription`) and `Contents/MacOS/Lector`, a small C launcher compiled with `clang` at install time that `posix_spawn`s this project's `.venv/bin/python -m lector app`, waits, and exits with its status. Signed ad hoc with `codesign --sign -`.
- `~/Library/LaunchAgents/local.lector.plist`: `ProgramArguments` the launcher, `RunAtLoad` true, `KeepAlive` `{SuccessfulExit: false}` (a crash restarts Lector, and Quit, which exits cleanly, doesn't), `ProcessType` Interactive, `LimitLoadToSessionType` Aqua, `AssociatedBundleIdentifiers`, and standard output and error to `~/Library/Logs/Lector/`.
- macOS keys the Automation grant to the launcher's code, so a new Python from `uv` doesn't reset it, but a rebuilt launcher may. `lector install` therefore leaves an existing launcher alone when what it would build is identical.
- The launcher holds the project's path, so moving or renaming the project folder breaks the app until `lector install` runs again.
- **The app runs this project folder's code as it stands** (owner, 2026-12-12). The package is installed in editable mode, so the app's Python is whatever the folder held when it started, and the page script is read from the folder at each reading's start. Checking out another branch, a task part-way through approval, or a `git pull` reaches the app: its Python at its next start, its page script at its next reading (a gate run rebuilds the page script too). Starting Python directly skips `uv run`'s rebuild, so after a change to `page/` the app injects the page script last built until `uv sync` or a gate run builds it again. Quitting and reopening Lector after `uv sync` brings both in step. A self-contained release the owner could use while development goes on was weighed and deferred (§7).

**The shortcut binding** (`lector.app`, PyObjC-free apart from the run loop): `RegisterEventHotKey`, `UnregisterEventHotKey`, `InstallEventHandler` and `GetEventParameter` through `ctypes` on `GetEventDispatcherTarget`, as the spike did, with the handler's callback object kept alive for the app's life. A shortcut that fails to register is a notification naming it, not a crash. **As built (slice 4):** `lector.app.shortcuts.Shortcuts` takes the chords from `lector.app.menu.SHORTCUTS` (the menu's model owns them, so the menu and the hot keys can't disagree), installs one handler when made, and has `hold()` (registers each chord not held, answering a message for each refused), `let_go()` and `close()`. Hot keys are numbered from 1 under the signature `'LcTr'`; a press of any other signature or number is left to other handlers; an exception from a press is printed and the event still taken, since ctypes hands Carbon a garbage status otherwise. A refused chord is `Control.say`'s message (the menu's line and standard error) until the messages slice makes it a notification.

**One reading at a time, across the app and `lector read`:** an advisory lock (`flock`) on a file under `~/Library/Application Support/Lector/`, held for a reading's life, so a crashed holder never leaves it stuck. A second reading, from either, is refused with a message. A second copy of the app quits at once (a lock of its own, the same kind). **As built (slice 1):** `lector.app.lock.one_reading(path)` takes the `flock` or raises `AlreadyReading`; `lector read` holds `READING_LOCK` for its whole run, before Safari is asked. **As built (slice 3):** `one_app(path)` takes `APP_LOCK` or raises `AlreadyRunning` ("Lector is already running."); `lector app` holds it for its whole run, and the app takes `READING_LOCK` for each reading it starts, so `lector read` is refused while the app reads, and the other way round.

### 4.2 Invariants

The first phase's invariants 1–8 and the any-article phase's 1–6 all still hold. This phase could plausibly break these:

1. **`lector.core` stays free of AppKit, Safari and the app**: the new session commands are plain commands; the settings file, the menu and the shortcuts are outside it. The import-boundary test still passes.
2. **Only the main thread touches the session or calls `NSAppleScript`.** A shortcut or menu action becomes a command the next tick takes in its command step; Kokoro's load on its worker thread touches neither.
3. **Every run-loop timer is in the common modes**, so the tick keeps running while the menu is open.
4. **Only `lector install` reaches the network.** A warm app start, every reading and every menu action make no connection (`scripts/check_offline.py` covers the app).
5. **One reading at a time.** Pause / Resume, and Read page on the page being read, never end a reading; only Stop reading, Read page in front of another page with something to read, the end, the page going away or Quit end one.
6. **Quit closes everything the reading opened**, in the first phase's order, through `stop:` and never `terminate:`, so no `finally` is skipped.
7. **The audio output is open only while a reading is playing or paused for under a minute.** An idle app holds no output, so the Mac can sleep.
8. **An unusable settings file never stops the app**, and a change rewrites only its own key, so no value the owner typed is lost.
9. **The app never closes a Safari window or tab**, and changes no Safari setting.

### 4.3 Ownership and the safety boundary

- **The owner's install:** `lector install`, `lector uninstall`, `launchctl`, the Automation and notification prompts, and Safari's Apple Events setting are the owner's (AGENTS.md's owner-only operations). The agent never runs the install against the real home folder: the install code takes its paths, and tests build into a temporary folder and check the result (`codesign --verify`, `plutil -lint`) without loading anything.
- **The "Launch at login" menu item** writes or removes the LaunchAgent's plist when the owner chooses it; it doesn't `launchctl bootout` the app that is running.
- **Flags are personal data:** they can hold logged-in pages. They live under `data/` (gitignored), and nothing derived from them is committed.
- **The owner's Safari:** the app acts only on the tab it reads and on the tab being flagged. The agent's real-Safari checks follow AGENTS.md's rule for windows a script opens.
- **The log** (`~/Library/Logs/Lector/`) holds page addresses and errors, never page text beyond a sentence quoted in an error.
- **The agent's work reaches the owner's app** (§4.1): a gate run rebuilds the page script the app reads at its next reading. The agent says so when the owner's app may be reading, and a slice whose change needs the app restarted says so at approval.

## 5. Behaviour, surfaces and interaction with what exists

### 5.1 Installing and starting

- **Setup from a clone**, as the README has it (the spaCy wheel stays a setup step, since `uv sync` needs it before anything runs), then `uv run lector install`: it downloads Kokoro's weights if they're missing, builds `~/Applications/Lector.app` and writes the LaunchAgent, and prints the one `launchctl bootstrap` command that starts Lector now (it starts at every login from then on). `uv run lector uninstall` removes the app and the LaunchAgent and prints the `launchctl bootout` command. Neither runs `launchctl` itself.
- **At start** the app takes its lock, reads the settings, registers the shortcuts, shows its status item, and loads Kokoro on a worker thread. The menu works at once and says "Loading the voice…" until Kokoro is ready; a ⌃⌥L before then starts the reading when it is. Missing weights are a notification naming `uv run lector install`.
- **Opening Lector.app by hand** also starts it, and a second copy quits at once.

### 5.2 The menu (design §5.2)

The look, and the icon, are settled in an interactive design session; this is what it holds:

```
 When a Walmart closes, what happens to…        now playing: the page's title
 Sentence 12 of 58 · 1.10× · af_heart           "Not reading" when idle; a pending value marked
 Nothing to read on this page.                  the last message, until the next reading
 ─────────────────────────────
 Read page                          ⌃⌥L         the label never changes (§5.3)
 Pause                              ⌃⌥R         "Resume" when paused; disabled with nothing reading
 Stop reading                       ⌃⌥S
 Next sentence                      ⌃⌥]
 Previous sentence                  ⌃⌥[
 ─────────────────────────────
 Voice                                  ▸       the downloaded English voices
 Speed   −  ━━━━●━━━━━  +   1.10×               a slider in 0.05 steps, 0.5–2.0
 When changes apply                     ▸       Next sentence ✓ / Immediately
 Launch at login                        ✓
 Flag this page as read wrong…
 ─────────────────────────────
 Quit Lector
```

- The menu's first lines are redrawn from the reading in the tick, as the terminal's status line is today. Items that don't apply (Stop reading with nothing reading) are disabled, and built controls only: nothing unbuilt is shown greyed out.
- **Not in the menu this phase:** follow along (nothing to follow until the on-page controls phase), the debug panel (dropped; the log does its job), and changing the shortcuts (built in until the recorder).
- The status item is a monochrome template image; it doesn't change for an error. Whether it changes while reading is the design session's.
- **As built (slice 3):** `lector.app.menu` is the pure model (`State` in, a tuple of `Line`, `Item` and `Separator` out); `lector.app.control.Control` holds the logic and no AppKit; `lector.app.status_menu` draws it on an `NSStatusItem` with the placeholder SF Symbol `speaker.wave.2`. The menu has the title line, the status line (or "Loading the voice…"), the last message, then Listen / Pause / Resume, Stop reading, Next sentence, Previous sentence, Read front tab instead, and Quit Lector. A title or message over 60 characters is cut with an ellipsis. The shortcuts are shown beside their items from slice 4 (§5.3), and messages go to the menu and standard error until the messages slice. A choice acts at once on the main thread; steering (pause, skip, stop) is a command the reading takes at its next tick. The 40 ms tick runs only while the voice loads or a reading exists, in the common run-loop modes so the lines redraw while the menu is open. Listening while the voice loads puts the page script in at once and starts reading when the voice is ready. SIGINT and SIGTERM quit through PyObjC's `MachSignals`. Each reading logs `Audio output: <default device> (PortAudio knows of: …)` to standard error. Slice 4b replaced Listen / Pause / Resume and Read front tab instead with Read page and Pause / Resume (§5.3).

### 5.3 The shortcuts (design §5.1)

**The commands (owner, slice 4b, 2026-12-20).** After slice 4's walk the owner merged Listen and Read front tab instead into one command, Read page, and gave pause its own command, so that every reading command has one job and its own chord:

| Command | Chord | What it does |
|---|---|---|
| **Read page** | ⌃⌥L | **Nothing reading:** start reading the front Safari tab. **The front tab is the page being read:** pause the reading, or resume it if paused. **The front tab is another page:** put the page script in it and find its sentences while the reading carries on; if it has something to read, end the reading and read the new page from its first sentence; if not, leave the new page as it was, keep the reading, and say "Nothing to read on this page." A Safari error also leaves the reading as it was. |
| **Pause / Resume** | ⌃⌥R | Pause the reading, or resume it if paused, whichever page or app is in front. It never changes pages. Disabled, and its chord does nothing, with nothing reading. |
| **Stop reading** | ⌃⌥S | End the reading. |
| **Next sentence** | ⌃⌥] | Skip to the next sentence. |
| **Previous sentence** | ⌃⌥[ | Design §5.3's rule, the same from the chord and the menu (owner, 2026-12-20): more than 1.5 s into a sentence it restarts the sentence, otherwise it goes back one. |

- **"The front tab"** is the current tab of Safari's front window, even when another app is in front. Pressing Read page from an editor while Safari shows a different page replaces the reading; Pause / Resume is the command that never does.
- **The same page** is the one whose page script holds the reading's token: Read page asks the front tab for it in one `do JavaScript` call (about 3 ms). Comparing window and tab numbers was decided against (the reading's position goes stale when tabs move), and so was comparing addresses (wrong when the same article is open twice).
- **Check, then swap:** a replacement starts the new page (page script in, sentences found) before the old reading is ended, so a page with nothing to read costs nothing. Ending first, as Read front tab instead did, lost the old reading; checking a page and then starting it again would put the page script in twice.
- **Read page's label never changes**, because knowing what it would do means asking Safari each time the menu opens. ⌃⌥⌘L is no longer held.
- **While a reading waits for the voice** (the first seconds after launch), Read page on its page does nothing, since there is nothing to pause yet, and on another page replaces it as above; Pause / Resume is disabled.
- **Pause / Resume is ⌃⌥R, not ⌃⌥P (owner's walk, 2026-12-21).** An open menu takes Control-P and Control-N as navigation, the Emacs-style "previous line" and "next line", before it tries a key equivalent: with the menu open, ⌃⌥P moved the highlight to the first line and ⌃⌥N to the last, and chose nothing, while ⌃⌥L, K, J, R and U (probe, `prototypes/hotkey/menu_keys.py`) and ⌃⌥S, ⌃⌥] and ⌃⌥[ (the app's menu) chose their items. Both worked with the menu closed. So the built-in chords avoid P and N, and a test pins that. The cause is inferred from the pair, not measured. **Fixing it properly waits for the shortcut recorder** (roadmap, *Shortcut behaviour*): a chord the owner picks could be any Emacs key, so the recorder's phase either takes the key before the menu's tracking does (a local event monitor, or the run-loop observer KeyboardShortcuts uses) or refuses those keys.
- **As built (slice 4b):** `SafariTab.in_front()` asks the front tab's page script for its token (`_front_place` is the lookup `front` shares), and `Control._read` is the three cases above. `_start(tab, replacing=...)` starts the new page first, then passes the reading lock across (`held.pop_all()`) and closes the old reading with `_close_now`, which Quit shares with `abandon=True`; the slice-3 `_instead` mechanism is gone. The menu's choices are `read`, `pause`, `stop`, `next`, `previous` and `quit`, and `SHORTCUTS` holds the five chords, with `KEY_CODES` (now public) giving each key's place for Carbon. One fix beyond the spec: after the voice fails to load, a press used to create a reading that waits forever and wipe the voice's message; `_start` now says the voice's error again and touches nothing. A message said while a reading carries on (Read page in front of a page with nothing to read) stays until the next reading starts; the owner left that for the messages slice and the on-page controls phase.
- **Chords on the owner's layout:** Carbon registers a key by its position, and the menu shows a key equivalent by its character; on the owner's US layout P, S, [ and ] agree. Carbon can't tell Lector that another app holds a chord, so the owner checked these against their own apps (2026-12-20); ⌃⌥ with the arrows (Rectangle's defaults) and ⌃⌥Space (macOS's next input source) were avoided.
- The press is taken before the front app sees it. The chords are built in this phase (§4.1). Carbon can't tell Lector that another app holds the same chord, so a clash shows only as both apps acting; the default avoids the owner's one known clash.
- **With Lector's menu open,** a shortcut closes the menu and acts at once, as Amethyst's do (owner's check, 2026-12-11). The spike's handler held presses until the menu closed. **As built (slice 4):** each chord is shown beside its item as the item's key equivalent, and the menu's delegate unregisters the hot keys in `menuWillOpen:` and registers them again in `menuDidClose:` (before a chosen item's action runs). With the hot keys let go, a press reaches the open menu as an ordinary key press, AppKit matches it to the item showing the chord, and the menu closes and chooses it as a click would (a disabled item ignores it, as it does with the menu closed). Checked in the owner's menu bar by the prototype (`prototypes/hotkey/menu_open.py`) and the walk. None of the Swift libraries closes its menu on a press; KeyboardShortcuts also lets go of its hot keys while a menu tracks, and matches raw key-downs itself instead.
- **Where reading starts:** at the first sentence. Starting at the selection stays with the on-page controls phase.

### 5.4 Messages

- **A notification** for whatever needs the owner to act or would otherwise go unnoticed: nothing to read on this page, a reading that failed (with Safari's or the engine's reason), Safari not running or with no window, "Allow JavaScript from Apple Events" off or the Automation permission refused (each saying exactly where to switch it on), Kokoro not downloaded, a shortcut that didn't register, a setting the file got wrong, the audio output changing (the reading paused), Lector restarted after a crash.
- **The last message stays as a line in the menu** until the next reading starts. A normal end ("Finished.", "The page went away.", "Stopped.") is only that line, with no notification.
- Errors also go to the log.

### 5.5 A reading in the app

- **It starts** as `lector read` starts one today: the front tab is found and the page script injected before anything else, so the tab is the one in front when the shortcut was pressed, and a Safari problem shows at once.
- **It ends** at the end of the page, by Stop reading, by Read page in front of another page with something to read, when its page goes away (the any-article phase's tab search still finds a moved tab), or by Quit. The page is left as it was, and the audio output and engine close; Kokoro stays loaded.
- **The audio output changes** (headphones unplugged, AirPods disconnected, the default output switched): the reading pauses, and a notification says so. ⌃⌥R (or ⌃⌥L with its page in front) resumes it on the new output. It never carries on out loud unannounced.
- **A long pause:** after a minute paused, the output closes so the Mac can sleep; resuming opens it again.
- **Settings during a reading:** a voice or speed change from the menu is the session's `SetVoice` or `SetSpeed`, applied by the next-sentence rule (or at once, with "Immediately"), and written to the settings file.

### 5.6 Flagging a page

- **Flag this page as read wrong…** is enabled while a reading is going and after one ends, until the next starts, for the page it read. It opens a small window with a one-line note field (optional) and Flag and Cancel.
- Flagging saves `data/flags/<time>/` (§4.1): what was read, where the reading was, the note, and a copy of the page if its tab still shows it. The reading isn't interrupted.
- The review view (`prototypes/`) shows a flag as it shows a capture, with what was read marked, so the owner can judge it later.

### 5.7 First-run checks (design §5.5)

- Checked when they matter, not at login: a ⌃⌥L that meets "Allow JavaScript from Apple Events" off, or an Automation refusal, gets a notification saying exactly what to switch on and where. The error Safari gives for each is the slice's to pin down, with the owner switching the setting off for the check (Safari's settings are the owner's).
- Kokoro's weights are checked when the app starts (§5.1).

### 5.8 Interactive design session

- **The icon and the menu's look:** the owner judges a throwaway status item in their own menu bar, light and dark, idle and reading, and the menu's layout with its slider. The prototype is kept under `prototypes/`.

## 6. Testing

Under `uv run pytest`, as before; nothing touches the owner's Safari, plays sound, registers a shortcut the owner uses, or writes outside a temporary folder.

- **Session:** Stop reading and Pause, as pure input and output, including Pause on a paused reading and Stop with audio pending.
- **The reading's lifetime:** started and ended inside a running loop against a fake page, synth and player, in every way it can end; the close order; a second reading after the first, with the same synth; `lector read`'s behaviour unchanged (its tests pass).
- **Settings:** reading, defaults, every kind of bad value, the atomic write, last-used-wins from the menu and from the page, `lector read`'s flags not written, and a change keeping every other key as the file holds it (a key the app doesn't know, a value it can't use).
- **Shortcuts:** the ctypes binding registering and unregistering a chord no one uses, and the handler mapping an id to a command; the error for a chord the process already holds.
- **The menu:** what it shows, as a pure function of the app's state (idle, loading, reading, paused, a pending value, a message), so AppKit only draws it.
- **Messages:** which events notify and which only set the menu line.
- **Install:** into a temporary home: the bundle's `Info.plist` and the plist lint clean, the launcher compiles and `codesign --verify` passes, an unchanged reinstall leaves the launcher byte-identical, uninstall removes both; nothing is loaded.
- **Flags:** the folder's files from a fake reading and a fake page, and a flag whose page has gone.
- **Audio output change:** the reader against a fake player that reports its device gone, which pauses the reading.
- **Offline:** `scripts/check_offline.py` extended to the app's start and a reading.
- **Real Safari, on request, not a gate:** the smoke script still passes with the reading code moved. The app's own walk is the owner's.
- **Type-checking:** `basedpyright` includes `scripts/`.

## 7. Explicitly deferred, by name — and decided against

- **To the on-page controls phase** (now after this one): the popover, the word highlight, follow along (and its menu item), ⌥-click, starting at the selection, voice changes from the page, and "when changes apply" on the page. The highlight spike and the panel-placement spike run at that phase's first start (2026-12-11) are recorded in the roadmap entry for it: a sentence's range found again when a page rebuilds its text (seen on the New Yorker, confirmed in the owner's Safari), the Walmart failure not reproduced, and the panel as one `<lector-ui>` element under `<html>`.
- **To the roadmap:** a shortcut recorder for changing the shortcuts from the menu, which also gives them their place in the settings file (until then they're built in; owner, 2026-12-13); global versions of the page's ⌥-keys, to the *Shortcut behaviour, revisit after use* thread (the plain ⌥-keys can't be taken system-wide without breaking word and paragraph movement in every text field, and ⌃⌥ versions claim six more chords); unloading Kokoro after an idle stretch, if memory ever matters; the keyboard's own play/pause key, with *Media integration*.
- **To *Downloadable release packages*:** a self-contained `Lector.app` built from a tagged commit, so the owner can use a stable build while development goes on in the folder, and anyone could install without a clone (owner, 2026-12-12: run from the folder now). The design sketched: uv's standalone Python and a relocatable virtual environment with Lector installed non-editable inside the bundle, the launcher finding them relative to itself, the whole bundle signed ad hoc, Kokoro's weights downloaded at first run, and the app writing its own LaunchAgent. Unverified, for a spike when it's picked up: torch, spaCy and misaki from a moved environment on Python 3.15; espeak-ng's data path inside the bundle (about 125 characters, near AGENTS.md's limit); Python's cache writes breaking the bundle's signature; and macOS still asking as Lector. Each new build re-asks for the Automation permission, since its signature changes. Decided against meanwhile: a second clone kept only for the app, a stand-in for a release rather than one.
- **Decided against:** `SMAppService` (needs a signing identity; untested with ad-hoc signing); a shell-script launcher (macOS asks as "python3.15"); event taps and `NSEvent` global monitors (need Accessibility or Input Monitoring); `quickmachotkey` (no unregister); a separate reading process or a process per reading (§3); a dialog box for messages (too loud for something a shortcut triggers); an icon change for errors (owner); the debug panel (the log does its job; a panel nobody needs is machinery ahead of need).

## 8. Exit criteria

1. `lector install`, run by the owner, builds Lector.app and its LaunchAgent; Lector starts at login, appears in System Settings as Lector, and macOS asks for Safari's Automation permission as Lector.
2. The shortcuts and the menu start, pause, skip and stop readings on articles from the owner's corpus, in the owner's Safari, with any app in front; Read page in front of another article replaces a reading; a speed or voice change from the menu follows the next-sentence rule and is still there after Lector restarts.
3. With "Allow JavaScript from Apple Events" switched off by the owner, ⌃⌥L gets a notification saying exactly what to turn on; a page with nothing to read gets its notification and menu line.
4. Unplugging headphones mid-reading pauses it with a notification, and ⌃⌥R resumes it on the speakers.
5. A flagged page is saved under `data/flags/` and shows in the review view with what was read.
6. A warm start and a reading make no network connection (`scripts/check_offline.py`).
7. The security review's findings are each fixed or homed.
8. All six gates are green, with `scripts/` type-checked.
9. The owner uses Lector daily for a week without opening a terminal.

## 9. Open questions deferred to their slices

- **The reading's lifetime (first slice, settled 2026-12-13):** `OpenReading` (§4.1) is what a caller starts and the tick ends; `lector read` runs the loop around one and the app will tick several; the lock is an `flock` the system frees when its holder dies (§4.1).
- **The shortcuts slice (settled 2026-12-20):** how a shortcut acts at once while Lector's menu is open: the chords as key equivalents, and the hot keys let go while the menu is open (§5.3).
- **Slice 4b (settled 2026-12-20, owner):** what the commands are and their chords: Read page and Pause / Resume in place of Listen and Read front tab instead, a chord for each reading command, and Previous sentence's 1.5 s rule kept everywhere (§5.3).
- **The menu slice:** how the menu redraws its first lines while open (settled in slice 3: a timer in the common run-loop modes, checked by the owner with the menu held open); the slider as a menu item's view (slice 10); where the list of downloaded voices comes from (the Hugging Face cache's `voices/` folder, English only; slice 10).
- **The messages slice:** whether a notification posted by Python started from Lector's launcher counts as Lector for macOS's notification permission and centre. If not, the fallback is the menu line plus a sound, or the notification posted through the launcher; checked first, with the owner answering the prompt.
- **The install slice:** whether `clang` gives a byte-identical launcher from the same source and paths (so a reinstall keeps the grant), and what the install does when it doesn't; the downloads' commands and their check; what `lector uninstall` leaves (the settings, the log).
- **The first-run slice:** the errors Safari answers for the Apple Events setting off and for an Automation refusal, captured with the owner switching each.
- **The audio slice:** how a change of output reaches the player (PortAudio's stream error or finished callback, or a CoreAudio default-device listener), and the one-minute close.
- **The flag slice:** how the capture code reaches the app (it's bundled for `scripts/` today, not the package); the note window; how the review view lists flags.
- **The security review:** its scope is the roadmap thread's list (the page's view of `window.__lector` and the token, synthetic key events and an `isTrusted` check, the Automation grant now held by Lector.app, the corpus and flags on disk, the log), with each finding fixed in the slice or homed.
