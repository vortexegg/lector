# Prototype: starting at login, and whose name macOS asks in

Throwaway code for the menu bar phase's pinned design spike, run at its `start-phase` (2026-12-11 to 12). None of it is app code.

**Question:** how does an unbundled Python app start at login on macOS 15, and what makes macOS ask for Safari's Automation permission as "Lector" rather than "Python"?

## Run it

```bash
prototypes/login-item/build.sh    # builds four test apps and a LaunchAgent plist for each into build/ (gitignored)
open prototypes/login-item/build/LectorSpawn.app   # the owner: each app sends Safari one Apple event
```

Each app runs `probe.py` with the project's virtual environment's Python, which asks Safari to count its windows and appends a line to `results.log` (gitignored). They differ only in how Python is started:

| App | Its program | Bundle id |
| --- | --- | --- |
| LectorExec | a shell script that `exec`s Python | `local.lector.spike.exec` |
| LectorChild | a shell script that runs Python as a child | `local.lector.spike.child` |
| LectorSpawn | a compiled C launcher that `posix_spawn`s Python and waits | `local.lector.spike.spawn` |
| LectorAgent | the same launcher, a fresh id, started only by launchd | `local.lector.spike.agent` |

All are signed ad hoc (`codesign --sign -`). Loading a plist (`launchctl bootstrap`) and answering the prompts are the owner's.

## What it showed (owner's Mac, macOS 15.8.2, 2026-12-12)

- **LectorExec** asked as "python3.15": a process that replaces itself with Python is Python to macOS.
- **LectorChild** gave no prompt; Python's grant from the step before covered it, so it too counts as Python.
- **LectorSpawn** asked as "LectorSpawn".
- **LectorAgent**, with its plist copied to `~/Library/LaunchAgents` and bootstrapped there, asked as "LectorAgent", raised a "Background Items Added" notification naming it, and was listed in System Settings ▸ General ▸ Login Items & Extensions ▸ Allow in the Background as "LectorAgent (Item from unidentified developer.)", once System Settings was quit and reopened (an open pane doesn't refresh). An earlier run bootstrapped from `build/` raised no notification and wasn't listed.

So: a compiled launcher inside a hand-made app, started by a LaunchAgent in `~/Library/LaunchAgents`, gets the permission and the listing under the app's own name. `clang` and `codesign` need no Xcode. The research behind it, and why `SMAppService` wasn't used, are in [the menu bar phase's design](../../docs/superpowers/specs/2026-12-12-lector-phase-3-menu-bar-app-design.md), §3.

The owner can remove the test grants in System Settings ▸ Privacy & Security ▸ Automation.
