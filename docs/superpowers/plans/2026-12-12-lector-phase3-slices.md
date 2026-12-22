# Lector Phase 3 — Slice Index

A living overview of the slices that make up Phase 3 (Menu bar app). This is **not** the detailed implementation: each slice's step-by-step plan is written just-in-time (see [../../../AGENTS.md](../../../AGENTS.md)). Source of truth for the design is [../specs/2026-12-12-lector-phase-3-menu-bar-app-design.md](../specs/2026-12-12-lector-phase-3-menu-bar-app-design.md).

Last updated: 2026-12-20 — slice 4b designed with the owner (Read page, Pause / Resume and five chords; spec §5.3); slice 4b added before messages (the commands' paradigm and the other commands' chords); slice 4 done; slice 3 done; slice 6 takes the App Nap check and the offline check of the app's start; slice numbers in the conventions corrected.

## Conventions

- **Thirteen numbered slices, and slice 4b.** (4b was added after slice 4, at the owner's request, so the numbers that other documents cite stay as they are.) The work changes character often (a refactor of the reading's lifetime, a pure settings module, an AppKit app, a ctypes binding, macOS notifications, an install that compiles and signs, owner-run Safari checks, a design session, audio devices, flags, a review), and each is small enough to review in one sitting. The order lets the owner start using Lector daily after slice 7, so the week of daily use in the exit criteria can run while the later slices land.
- **Migrations:** none. The settings file is created on the first change; flags are files under the gitignored `data/flags/`.
- **Interactive design sessions:** slice 9 (the icon and the menu's look).
- **Owner-run steps:** running `lector install` and `launchctl` (slice 6), answering the Automation and notification prompts (slices 5 and 6), switching Safari's Apple Events setting off and on (slice 8), unplugging headphones (slice 11), and every walk in the owner's Safari.
- **Every slice ends green on every gate** and is independently reviewable and revertible. Each gets its own branch off an up-to-date `main`, merged back with a plain fast-forward by the owner.
- **Do not run `start-phase` for this phase.** Its brainstorm happened 2026-12-11 to 12. Use `continue-slice`.

## Slices

### Slice 1 — A reading started and ended inside the run loop (_done_)

- **Plan:** [2026-12-12-lector-phase3-slice1-reading-lifetime.md](2026-12-12-lector-phase3-slice1-reading-lifetime.md)

- **Goal:** a reading becomes something a caller starts and that ends itself in a tick, inside a run loop that keeps running, and the session can stop a reading and pause one; `lector read` behaves as before.
- **Introduces:** the reading's lifetime as an object (engine, audio output, `Reader`, page, closed in the first phase's order) with a synth it doesn't own; the session's Stop reading and Pause commands, `End` with a reason, `Ended`'s `"stopped"`; the one-reading lock under `~/Library/Application Support/Lector/` (path injected in tests).
- **Tests:** the lifetime against a fake page, synth and player, ending every way it can, then a second reading with the same synth; the close order; the new session commands as pure input and output; the lock refusing a second reading; `lector read`'s tests unchanged.
- **Done when:** `lector read` reads in the owner's Safari as before (the smoke script passes); all gates green.
- **Result (2026-12-13):** landed in four code tasks and a close-out, commits `fb01e6a`, `3636188`, `003bd33` and `9efc7d1`, plus the plan commit `d71dcca`. **What changed:** the session has `StopReading` and `PauseReading` and `End(reason)`; `Reader.give` takes the app's commands after the page's; `OpenReading` (`lector.app.host`) opens the engine, audio output and reader and closes them in the tick it ends (page, then output, then engine), with the synth left open; `read` is `run` around one of them; `lector.app.lock` holds a `flock` that `lector read` takes before asking Safari, so a second reading is refused with "Lector is already reading a page." Nothing sends Stop reading or Pause yet. **Gates:** 643 passed and 16 expected failures (627 on `main`), ruff clean, 79 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files. **The owner's check in their Safari:** the smoke script, a reading to "Finished." with exit 0, Ctrl-C giving "Stopped." with 130 and a clean page, a second `lector read` refused at once while one runs, and the lock free again after Ctrl-C all went as expected. **Deviations from the plan:** none in the code. Mutation testing found that a first test of an error while leaving the page went through the run loop and would have hung the suite had the guard been removed, so it ticks the reading directly. **Re-homed:** nothing; Stop reading and Pause get their senders in slice 3 (the menu) and slice 11 (the audio output), and the app's own lock against a second copy is slice 3's.

### Slice 2 — Saved settings (_done_)

- **Plan:** [2026-12-13-lector-phase3-slice2-settings.md](2026-12-13-lector-phase3-slice2-settings.md)

- **Goal:** the voice, speed and when changes apply live in one settings file that Lector writes, the last value used wins, and `lector read` starts from it. The shortcuts are built in (owner, 2026-12-13); the shortcut recorder in the roadmap brings their setting.
- **Introduces:** the settings module outside `lector.core` (read, defaults, validation, atomic write); `lector read` reading the file, its flags applying to that run only, and a speed or voice change made during a reading written back.
- **Tests:** every bad value and a missing or unreadable file falling back to defaults with a reason; the atomic write; a page ⌥= during a `lector read` run written; a `--speed` flag not written.
- **Done when:** a speed change made with ⌥= in one `lector read` run is where the next run starts; all gates green.
- **Result (2026-12-14):** landed in four code tasks and a close-out, commits `27d9c5f`, `4554fd5`, `3ff17f5` and `fbd7d26`, plus the plan commit `bd9f39a` and `da64365`, which amended the spec, this index and the roadmap for the owner's ruling that **the shortcuts are built in and not in the settings file** (the file is Lector's to write, so no setting is changed by typing into it; the shortcut recorder will bring theirs). **What changed:** `lector.app.settings` has `load` (a default and a sentence for each missing, wrong or unreadable thing), `save` (re-reads, replaces one key, renames a temporary file over the old; `NotSaved` with the file untouched when it can't read or write) and `Remember` (given the reading after every tick, saves each setting changed since the tick before, and keeps a failed save as `problem`); the session's `snap_speed` is public; `lector read` starts from the file, lays its flags over it for that run only, says what the file gets wrong before the reading and an unsaved change after it, on standard error. **Gates:** 674 passed and 16 expected failures (643 on `main`), ruff clean, 82 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files. **The owner's check in their Safari:** all ten steps went as expected: a first run at 1.00×, ⌥= twice waiting for the next sentence, the file holding 1.1, the next run starting at 1.10×, `--speed 1.5` not saved while a ⌥− on top of it was, and a damaged file read as the defaults with the change reported unsaved and the file left as it was. **Deviations from the plan:** none in the code. `cli.py` was first edited in one region by mistake and then written whole, as the multi-region rule says. The README's `lector read` lines and the spec's §4.1 were amended for what was built. **Re-homed:** nothing; checking a voice against the downloaded ones is slice 10's, the app's use of `load` and `Remember` slice 3's, the problems as notifications slice 5's.

### Slice 3 — The menu bar app (_done_)

- **Plan:** [2026-12-14-lector-phase3-slice3-menu-bar-app.md](2026-12-14-lector-phase3-slice3-menu-bar-app.md)

- **Goal:** `uv run lector app` puts Lector in the menu bar with Kokoro loaded, and its menu starts, pauses, skips and stops a reading of the front Safari tab.
- **Introduces:** `lector app`; the app's lock (one copy); Kokoro loaded on a worker thread with "Loading the voice…"; the status item (a placeholder icon until slice 9) and the menu as a pure function of the app's state, drawn by AppKit; now playing, from `InitAnswer`'s new `title` (contract, both sides and the examples); Listen/Pause, Stop reading, next and previous sentence, Read front tab instead, Quit through `stop:`.
- **Tests:** the menu's model for idle, loading, reading, paused and a pending value; menu actions becoming commands in the tick's command step; `title` through the contract; Quit closing a reading in order; the second copy quitting.
- **Done when:** in the owner's Safari, the menu reads an article from start to Stop reading, then another, without Kokoro reloading; all gates green.
- **Result (2026-12-18):** landed in five code tasks and a close-out, commits `608027e`, `791d44c`, `ffa0ea2`, `7a7b1b4`, `52f0e96` and `85882ac` (the sixth, Task 5b, added after the walk), plus the plan commit and the README's `fa2ab7c`. **What changed:** `InitAnswer(title, sentences)` through the contract on both sides; `lector.app.lock` has `one_app`/`APP_LOCK`; `lector.app.menu` is the menu as a pure function of `State`; `lector.app.control.Control` (no AppKit) loads Kokoro on a worker thread, starts, pauses, resumes, skips, stops, replaces and quits readings of the front tab and ends each in a tick; `lector.app.status_menu` draws it on a status item with a placeholder icon, ticks only while something is going, and quits by its menu, Ctrl-C or SIGTERM; `lector app` runs it. After the walk: Quit abandons the sentence being made instead of waiting for it (`Engine.abandon`), and each reading logs the audio output it opens (`describe_output`). **Gates:** 733 passed and 16 expected failures (674 on `main`), ruff clean, 89 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files. **The owner's check in their Safari:** the 12-step walk went as expected apart from three findings (below); the smoke script passed (16 sentences, a silent reading in 5.8 s, Safari's answer p50 4.1 ms); after the Quit change, Quit felt fast enough. **Findings from the walk:** Previous sentence only restarts the current sentence (by design, the 1.5 s rule; pinned to the roadmap's playback fine-tuning, after the panel has the shortcuts); the first launch played through the laptop speakers and ignored the system volume with headphones selected (not reproduced; the log now names the device, and slice 11 tries to reproduce it); Quit paused noticeably (fixed in this slice, Task 5b). **Deviations from the plan:** Task 5b is new. **Re-homed:** the shortcuts beside menu items to slice 4, notifications to slice 5, the log file, the App Nap check and the app-start offline check to slice 6, the icon and menu wording to slice 9, voice, speed and "when changes apply" to slice 10, the first-launch audio bug to slice 11, Previous-sentence fine-tuning to the roadmap's playback commands item.

### Slice 4 — The global shortcuts (_done_)

- **Plan:** [2026-12-18-lector-phase3-slice4-shortcuts.md](2026-12-18-lector-phase3-slice4-shortcuts.md)

- **Goal:** ⌃⌥L and ⌃⌥⌘L, built in, drive the app from any app in front.
- **Introduces:** the Carbon binding through `ctypes` (from `prototypes/hotkey`); registering the two chords at start; a chord that fails to register reported (a log line until slice 5); a shortcut pressed with Lector's menu open closing the menu and acting (spec §9).
- **Tests:** registering and unregistering a chord no one uses; the handler's id mapped to the right command; the process's own duplicate refused.
- **Done when:** in the owner's Safari, both shortcuts start, pause and replace readings with Safari, a terminal and an editor in front, and with Lector's menu open (matching the owner's Amethyst check); all gates green.
- **Result (2026-12-20):** landed in four code tasks, commits `0750bb9`, `14fd099`, `c9a3851` and `f366575`, plus the README's `2c2d367`, the prototype `e3be88b` and the plan `77aa94e`. **What changed:** `lector.app.menu` has `Chord` and `SHORTCUTS` and `Item.chord`, so the shortcuts show beside Listen/Pause/Resume and Read front tab instead; `lector.app.shortcuts.Shortcuts` registers them as Carbon hot keys through `ctypes`; the status item draws each chord as its item's key equivalent and its menu's delegate lets the hot keys go while the menu is open and holds them again once it has closed; `run_app` holds them from start to quit, a press is the same `choose` as a click, and a chord that won't register is `Control.say`'s message (`_say` made public). **How the open menu was settled:** research found no library closing its menu on a press (Amethyst's code has none; KeyboardShortcuts lets go of its hot keys and matches raw key-downs), so the slice's prototype tried key equivalents with the hot keys let go or held, and in the owner's menu bar both closed the menu and chose the item once with nothing delivered afterwards; the app lets go, which has a known mechanism. **Gates:** 749 passed and 16 expected failures (733 on `main`), ruff clean, 92 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files. **The owner's check in their Safari:** the 9-step walk matched in every step, including every press with the menu open. **Deviations from the plan:** none. **Feedback:** the owner wants to change the paradigm of what Listen and Read front tab instead (and their shortcuts) do; it waits for the phase that gives the other commands shortcuts (roadmap's *Shortcut behaviour, revisit after use*). **Re-homed:** a refused chord as a notification to slice 5 (already in its list); the chords' recorder and the paradigm change to the roadmap.

### Slice 4b — The commands' paradigm and the other commands' shortcuts

- **Plan:** [2026-12-20-lector-phase3-slice4b-commands.md](2026-12-20-lector-phase3-slice4b-commands.md)

- **Goal:** the owner changes what Listen and Read front tab instead do, and every other reading command (pause, stop, next sentence, previous sentence) gets a fixed global chord, shown beside its menu item. Added 2026-12-20, after the owner's walk of slice 4, so the commands are judged together before messages and the install build on them.
- **Decided with the owner (2026-12-20, spec §5.3):** **Read page** (⌃⌥L) merges Listen and Read front tab instead: it reads the front tab with nothing reading, pauses or resumes when the front tab is the page being read (its page script holds the reading's token), and in front of another page starts that page first and ends the reading only if the new page has something to read. **Pause / Resume** (⌃⌥R) never changes pages and is disabled with nothing reading. Stop reading ⌃⌥S, Next sentence ⌃⌥], Previous sentence ⌃⌥[; ⌃⌥⌘L is let go. "Never lose your place" reworded for it (spec §2, AGENTS.md, design §5.1).
- **Introduces:** the commands' new choices in the menu's model and `Control`; a bridge call asking the front tab whether it holds a reading's token; check-then-swap replacement; five chords in `SHORTCUTS` and their key codes; the README's description of `lector app`.
- **Previous sentence's 1.5 s rule:** kept, the same from the chord and the menu (owner, 2026-12-20); the roadmap's *Fine-tune the playback commands* item is closed.
- **Deliberately not here:** a recorder for changing chords (a later phase, with the chords' place in the settings file) and global versions of the page's ⌥-keys (roadmap).
- **Tests:** each command's new behaviour through `Control`; every chord mapped to its choice and shown beside its item; no two chords alike.
- **Done when:** in the owner's Safari, each command does what the owner decided from its shortcut and its menu item, with any app in front and with the menu open; all gates green.
- **Result (2026-12-22):** landed in four code tasks plus a fifth added after the walk, commits `7304770`, `1b222a5`, `7dcfa08` and `0eda3b6`, plus the design `ec586c6`, the plan `8e947b5`, the README's `6229a16` and the probe `8cd475c`. **What changed:** `SafariTab.in_front()` (the front tab's page script holds the reading's token); `Control` reads, pauses or replaces by the front tab, starting a new page before ending the old reading and passing the reading lock across; the menu has Read page, Pause / Resume, Stop reading, Next sentence and Previous sentence, each with its chord (⌃⌥L, ⌃⌥R, ⌃⌥S, ⌃⌥], ⌃⌥[), held as Carbon hot keys; ⌃⌥⌘L is let go. **Gates:** 766 passed and 16 expected failures (749 before the slice), ruff clean, 93 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files. **The owner's walk in their Safari:** matched, apart from two findings: the stale "Nothing to read on this page." line (left for slice 5 and the on-page controls phase), and ⌃⌥P with the menu open moving the highlight to the first line instead of pausing (an open menu takes Control-P and Control-N as navigation; the probe `prototypes/hotkey/menu_keys.py` showed it). Pause / Resume moved to ⌃⌥R, re-walked and matched; the proper fix waits for the shortcut recorder (roadmap). **Deviations from the plan:** Task 4b added for the chord move; the failed-voice press fix (owner-approved) went into Task 2.

### Slice 5 — Messages

- **Goal:** what needs the owner's attention is a notification, and the last message is a line in the menu.
- **Introduces:** first, the check that a notification from Python under Lector's launcher counts as Lector (spec §9), with the fallback if not; then the messages of spec §5.4, each event mapped to a notification, a menu line or both; errors to the log.
- **Tests:** which events notify and which only set the menu line; each message's text; the menu line kept until the next reading.
- **From slice 4b's walk (2026-12-21):** a message that arrives while a reading carries on (Read page in front of a page with nothing to read) never clears, since the menu's line lasts until the next reading starts. The owner left it for now; this slice decides every message's lifetime, with the on-page controls phase as a candidate home for this one (roadmap).
- **Done when:** in the owner's Safari, a page with nothing to read and a reading whose tab closes each give the message the spec names; all gates green.

### Slice 6 — Install and launch at login

- **Goal:** `lector install` makes Lector start at login as Lector, and `lector uninstall` undoes it.
- **Introduces:** `lector install` and `lector uninstall` (the one-time downloads, `~/Applications/Lector.app` with its compiled launcher signed ad hoc, the LaunchAgent plist, the printed `launchctl` command); a reinstall that leaves an identical launcher alone; the "Launch at login" menu item; the app's log under `~/Library/Logs/Lector/`; `basedpyright` widened to `scripts/`; `scripts/check_offline.py` covering the app's warm start (exit criterion 6; from slice 3); a check that App Nap doesn't slow the tick once Lector runs as an app outside a terminal (from slice 3's research pass).
- **Tests:** install into a temporary home (plists lint clean, the launcher compiles, `codesign --verify`, a second install byte-identical), uninstall removing both, nothing loaded; `basedpyright` green over `scripts/`.
- **Done when:** the owner installs, logs out and in, and Lector is in the menu bar, listed as Lector in Login Items, and asks for Safari's Automation permission as Lector; a long article read with nothing else in front keeps its pace and highlight; all gates green. **The owner's week of daily use can start here.**

### Slice 7 — Security review

- **Goal:** the roadmap's security review, done before the owner relies on Lector daily, with each finding fixed or homed.
- **Introduces:** a written review of the threads' list (the page's view of `window.__lector` and the token, synthetic key events and an `isTrusted` check, the Automation grant held by Lector.app, the corpus, flags and log on disk), presented to the owner, then fixes the owner chooses as added tasks.
- **Tests:** for each fix, the test that would have caught the hole.
- **Done when:** every finding is fixed or homed in the roadmap with the owner's agreement; all gates green.

### Slice 8 — First-run checks

- **Goal:** a Safari setting that's off, a refused permission or a missing download gets a message saying exactly what to do.
- **Introduces:** the errors Safari answers for "Allow JavaScript from Apple Events" off and for an Automation refusal, captured with the owner switching each (spec §9); their messages; the check for Kokoro's weights at start.
- **Tests:** each Safari error mapped to its message, against a fake `NSAppleScript`; a missing download at start.
- **Done when:** with the setting switched off by the owner, ⌃⌥L gives the message naming it, and switching it back reads again; all gates green.

### Slice 9 — The icon and the menu's look 👀

- **Goal:** the status item's icon and the menu's layout as the owner judges them in their own menu bar.
- **Introduces:** an interactive design session on a throwaway status item (light and dark, idle and reading, the menu with its speed slider), kept under `prototypes/`; then the agreed icon as a template image and the layout in the app.
- **Tests:** the menu's model still describes what is drawn; the icon is a template image.
- **Done when:** the owner has judged the icon and menu in their menu bar and the app shows the agreed design; all gates green.

### Slice 10 — Settings in the menu

- **Goal:** the voice, speed and "when changes apply" can be changed from the menu, during a reading or not, and are kept.
- **Introduces:** the voice submenu from the downloaded English voices; the speed slider in 0.05 steps; the "when changes apply" submenu; each change a session command during a reading (the next-sentence rule) and written to the settings file.
- **Tests:** the voice list from a fake cache; a menu change becoming the right command and the right write; a pending value marked in now playing.
- **Done when:** in the owner's Safari, a speed and a voice change from the menu wait for the next sentence (or restart it, with "Immediately") and survive a restart of Lector; all gates green.

### Slice 11 — Audio output changes and long pauses

- **Goal:** a change of audio output pauses the reading, and a long pause lets the Mac sleep.
- **Introduces:** how the player learns its output changed or went (spec §9), turned into the session's Pause with a message; resuming on the new output; closing the output after a minute paused and opening it again on resume.
- **Also (from slice 3's walk, 2026-12-17): try to reproduce the first-launch output bug, and harden against it.** The first `lector app` launch played through the laptop speakers while the headphones were the selected output, and ignored the system volume; after quitting and starting a new instance it played through the headphones and followed the volume. `lector read` never showed it. Not reproduced and the cause is unknown; one candidate is PortAudio reading its device list once, when it starts, which a long-lived app would keep stale. Slice 3 logs the output device's name at the start of each reading so the next occurrence shows which device was used; this slice tries to reproduce it (headphones connected before and after launch, and after sleep) and, if confirmed, restarts PortAudio's device scan before each reading while no stream is open.
- **Tests:** the reader against a fake player that reports its device gone; the one-minute close and reopen with a fake clock; no output held by an idle app.
- **Done when:** unplugging headphones mid-reading pauses it with a notification and ⌃⌥L resumes on the speakers; a reading paused for a minute shows no audio assertion in `pmset -g assertions`; all gates green.

### Slice 12 — Flag a page

- **Goal:** the owner can flag the page being read, or just read, as read wrong, and see it later in the review view.
- **Introduces:** the capture code available to the app (spec §9); "Flag this page as read wrong…" with its note window; `data/flags/<time>/` with `flag.json` and `page.html`; the review view listing flags.
- **Tests:** a flag's files from a fake reading and page; a flag whose page has gone saved without its copy; the folder name.
- **Done when:** a page flagged in the owner's Safari shows in the review view with what was read marked; all gates green.

### Slice 13 — Close-out (phase exit walk)

- **Goal:** the phase's exit criteria hold against the running system.
- **Introduces:** fixes the walk finds, as added TDD tasks; docs; the roadmap's "done" mark and learnings.
- **Done when:** every exit criterion below is walked and holds in the owner's Safari, chaining operations across slices rather than repeating each slice's own check (for example: a reading started by ⌃⌥L, its speed changed from the menu, headphones unplugged, resumed by ⌃⌥L, flagged, then replaced by ⌃⌥⌘L), and the owner's week of daily use is done. Fixes found by the walk land in this slice.

## Exit criteria

1. `lector install`, run by the owner, builds Lector.app and its LaunchAgent; Lector starts at login, appears in System Settings as Lector, and macOS asks for Safari's Automation permission as Lector.
2. Both shortcuts and the menu start, pause, skip and stop readings on articles from the owner's corpus, in the owner's Safari, with any app in front; Read front tab instead replaces a reading; a speed or voice change from the menu follows the next-sentence rule and is still there after Lector restarts.
3. With "Allow JavaScript from Apple Events" switched off by the owner, ⌃⌥L gets a notification saying exactly what to turn on; a page with nothing to read gets its notification and menu line.
4. Unplugging headphones mid-reading pauses it with a notification, and ⌃⌥L resumes it on the speakers.
5. A flagged page is saved under `data/flags/` and shows in the review view with what was read.
6. A warm start and a reading make no network connection (`scripts/check_offline.py`).
7. The security review's findings are each fixed or homed.
8. All six gates are green, with `scripts/` type-checked.
9. The owner uses Lector daily for a week without opening a terminal.
