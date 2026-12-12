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
