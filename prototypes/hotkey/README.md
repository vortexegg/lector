# Prototype: global shortcuts with no permission

Throwaway code for the menu bar phase's pinned design spike, run at its `start-phase` (2026-12-11). None of it is app code.

**Question:** can Lector catch ⌃⌥L and its second shortcut from any app, with no Accessibility or Input Monitoring permission, on the run loop the app already uses?

## Run it

```bash
uv run python prototypes/hotkey/spike.py           # the owner: a "Lector spike" menu bar item, presses logged
uv run python prototypes/hotkey/spike.py --check   # the agent: registers, reports, quits after 2 s
```

Every press is printed and appended to `presses.log` (gitignored): which shortcut, which app was in front, and whether a menu was open.

## How it works

Carbon's `RegisterEventHotKey` on `GetEventDispatcherTarget`, with one `InstallEventHandler` for hot-key-pressed events, all called through `ctypes` from HIToolbox (PyObjC 13 has no wrapper). The Command Line Tools' SDK ships HIToolbox as exported symbols without its `CarbonEvents.h`, so the event constants (`'keyb'`, 5, `'----'`, `'hkid'`) come from the open-source Swift libraries; the key and modifier values (`kVK_ANSI_L` 0x25, shift 1<<9, option 1<<11, control 1<<12) are from the SDK's `Events.h`.

## What it showed (owner's Mac, macOS 15.8, 2026-12-11)

- Both ⌃⌥L and ⌃⌥⇧L registered with no permission prompt.
- A press reached the spike with Safari and with VS Code in front, and nothing reached the front app.
- Registering a chord the process already holds fails with -9878. A chord **another app** holds registers without complaint, and both apps act on the press: the owner's other menu bar app uses ⌃⌥⇧L, so Lector's second shortcut became ⌃⌥⌘L.
- ⌥L alone registered: macOS 15.0's refusal of Option-only shortcuts doesn't apply here.
- **With the spike's own menu open, presses were held back** and all delivered when the menu closed (five presses, five log lines at once). Other menu bar apps (Amethyst) close the open menu and act at once; the real app should match.

The spec is [the menu bar phase's design](../../docs/superpowers/specs/2026-12-12-lector-phase-3-menu-bar-app-design.md), §3.

## Follow-up: a shortcut while Lector's own menu is open (`menu_open.py`, 2026-12-18)

```bash
uv run python prototypes/hotkey/menu_open.py          # the shortcuts let go while the menu is open
uv run python prototypes/hotkey/menu_open.py --keep   # held while it is open
```

**Research first.** None of the Swift libraries closes its menu on a press: MASShortcut (which Amethyst uses; Amethyst has no hot-key code of its own) and soffes/HotKey do nothing about an open menu; sindresorhus/KeyboardShortcuts unregisters its hot keys while a menu tracks and matches raw key-downs itself in the event-tracking run-loop mode, leaving the menu open, and its docs warn that otherwise presses are "buffered up and triggered when the menu closes", which is what `spike.py` saw. All four install on `GetEventDispatcherTarget`.

**The prototype** shows ⌃⌥L and ⌃⌥⌘L beside their items as key equivalents and, by default, unregisters the hot keys in the menu delegate's `menuWillOpen:` and registers them again in `menuDidClose:`.

**What it showed (owner's Mac, 2026-12-18):** with the menu closed, both chords arrived as hot keys with Safari in front. With the menu open, ⌃⌥L and ⌃⌥⌘L each closed the menu at once and chose their item, once, with nothing delivered afterwards, and the hot key worked again once the menu had closed. A menu action arrives after `menuDidClose:`, so the hot keys are back before it runs. **With `--keep` the result was the same** (the menu closed and acted once, nothing held back): once an item shows the chord, the open menu takes the press either way. Why the held hot key then isn't also delivered wasn't found, so the app lets go while the menu is open, which has a known mechanism.

**Checked headlessly as well:** an `NSMenu` matches a key-down to an item's key equivalent only with exactly its modifiers (⌃⌥L picks the ⌃⌥L item, ⌃⌥⌘L the ⌃⌥⌘L item, ⌃L neither), through `performKeyEquivalent:`; and a synthetic hot-key event (`CreateEvent` with an `'hkid'` parameter, `SendEventToEventTarget` to the dispatcher target) reaches the installed handler with no `NSApplication` running, so the binding can be tested without pressing keys.

## Follow-up: which ⌃⌥ keys an open menu takes (`menu_keys.py`, 2026-12-21)

```bash
uv run python prototypes/hotkey/menu_keys.py
```

The menu bar slice 4b walk found that with Lector's menu open, ⌃⌥P moved the menu's highlight to the first line and chose nothing, though it paused with the menu closed. The probe is a "Probe" status item whose menu has one item per key equivalent, ⌃⌥ with L, P, N, K, J, R and U, and prints each item chosen. No hot keys are registered.

**What it showed (owner's Mac, 2026-12-21):** ⌃⌥L, K, J, R and U chose their items. **⌃⌥P moved the highlight to the first line and ⌃⌥N to the last, and chose nothing.** (The owner first misread N as K; corrected the same session.) Control-P and Control-N are Cocoa's Emacs-style previous and next line, so the likely cause is the open menu taking them as navigation before it tries a key equivalent. That is inferred from the pair, not measured; the other Emacs keys (A, B, D, E, F, H, T, Y) weren't tried. `NSMenu.performKeyEquivalent:` called directly matches ⌃⌥P to its item, so the matching is fine and the difference is in live menu tracking.

**What Lector did:** moved Pause / Resume to ⌃⌥R and pinned a test that no built-in chord is P or N. **Left for the shortcut recorder** (roadmap, *Shortcut behaviour*): a chord the owner records could be any such key, so that phase tries a local event monitor (does it see the key before the menu does?), the run-loop observer KeyboardShortcuts uses, or refuses the keys.
