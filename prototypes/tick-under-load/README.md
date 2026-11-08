# Spike: the main-thread tick under load

Throwaway code from `start-phase` for the **Read the front tab** phase (2026-11-07). None of it is app code.

**Question it answered:** can one process keep a steady ~40 ms tick into Safari on AppKit's main run loop while Kokoro generates speech on a worker thread and an audio callback runs, including while a menu bar menu is open? **Answer: yes**, provided the tick timer is registered in the run loop's *common* modes.

## Run it

```bash
cd ~/Code/lector/prototypes/tick-under-load
uv run --python 3.15 tick_spike.py
```

It loads Kokoro, adds a "Tick" status item, opens its own Safari window on a temporary local page, runs four phases (about 40 s), prints a table, and closes the window. The audio stream writes only silence. Safari's "Allow JavaScript from Apple Events" must be on.

## What it does

- **Main thread:** `NSApplication` (accessory policy) with an `NSStatusItem`. A repeating 40 ms `NSTimer` in `NSRunLoopCommonModes` calls in-process `NSAppleScript` `do JavaScript` with a small JSON state, like the real tick. A second 40 ms timer in `NSDefaultRunLoopMode` only counts its fires.
- **Worker thread:** Kokoro (`af_heart`, speed 1.1) generating sentences back to back, pushing audio into a bounded queue.
- **Audio callback:** a `sounddevice` output stream consuming that queue and writing zeros.
- **Phases:** 8 s baseline with the synth idle; 20 s with the synth running; 4 s with the status item's menu held open (`performClick_` until `cancelTracking`); 6 s more with the synth running.

## Measured (M4 Pro, 48 GB, macOS 15, Python 3.15.2, 2026-11-07)

| Phase | Ticks | Interval p50 / p95 / p99 / max (ms) | Late (>60 ms) | `do JavaScript` p50 / max (ms) |
| --- | --- | --- | --- | --- |
| Baseline, synth idle | 199 | 40.0 / 41.5 / 41.9 / 42.0 | 0 | 3.6 / 25.1 |
| Synth running | 499 | 40.0 / 41.7 / 41.9 / 42.0 | 0 | 4.8 / 26.5 |
| Synth running, menu open | 99 | 40.0 / 41.4 / 41.8 / 41.8 | 0 | 4.6 / 23.9 |
| Synth running, after menu | 150 | 40.0 / 41.4 / 43.6 / 45.5 | 0 | 4.8 / 24.9 |

- **The default-mode timer fired 20 times in the 4 s menu phase**, against about 100 for an uninterrupted 40 ms timer. A timer registered only in the default mode stalls while a menu is tracking; the common-modes tick didn't miss a beat.
- **Kokoro alongside the tick:** 33 sentences, RTF median 0.15, max 0.28. Still several times faster than real time, so read-ahead has plenty of slack.
- **Audio:** 62,303 callbacks, 0 underflows.
- **Warm start and the network:** without `HF_HUB_OFFLINE=1`, loading `KPipeline(repo_id=...)` contacted the Hugging Face Hub (it warned about unauthenticated requests). With `HF_HUB_OFFLINE=1`, a warm start loads in ~4.6 s and synthesizes normally. On the very first run in a new environment, misaki also downloaded `en_core_web_sm` from GitHub.

## Prototype versus real

All of it is prototype code. Worth carrying into the plan:

- **The threading model:** the main thread owns the AppKit run loop and every Safari call; the synth runs on one worker thread; audio runs on PortAudio's callback thread; they talk through queues.
- **Register run-loop timers in `NSRunLoopCommonModes`.**
- **Set `HF_HUB_OFFLINE=1` before loading Kokoro** once setup has downloaded the weights, and install `en_core_web_sm` as a declared dependency rather than letting misaki fetch it at run time.
- **Flush stdout before `AppHelper.stopEventLoop()`:** AppKit's terminate path calls C `exit()`, so buffered output is lost otherwise. An early run of this spike printed nothing because of it.

Not measured here: the gap between sentences in a real player (the session and player didn't exist), the tick with a real page script doing extraction and highlight work, and a long reading's memory over time.
