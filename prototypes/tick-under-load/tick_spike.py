"""Throwaway spike: does a 40 ms main-run-loop tick into Safari hold up while
Kokoro generates on a worker thread and an audio callback runs?

Opens its own temporary Safari window on a local page, drives it from an
AppKit app with a status item, and prints timing per phase. Audio is silence.
"""

import os
import queue
import statistics
import sys
import tempfile
import threading
import time
import warnings

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
warnings.filterwarnings("ignore")

import numpy as np
import sounddevice as sd
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSMenu,
    NSMenuItem,
    NSStatusBar,
    NSVariableStatusItemLength,
)
from Foundation import NSAppleScript, NSDate, NSDefaultRunLoopMode, NSRunLoop, NSRunLoopCommonModes, NSTimer
from PyObjCTools import AppHelper

TICK_S = 0.040
PHASES = [  # (name, seconds, synth_on, open_menu)
    ("baseline (no synth)", 8.0, False, False),
    ("synth running", 20.0, True, False),
    ("synth + menu open", 4.0, True, True),
    ("synth running, after menu", 6.0, True, False),
]
TEXT = (
    "The tick has to keep its rhythm while the voice model works in the background. "
    "On the third of March, Dr. Smith paid $1,250 for 2.5 kilograms of tea. "
    "Each sentence is generated ahead of time, so playback never waits. "
    "A long sentence, like this one, which wanders through several clauses before it finally reaches its end, "
    "takes a little longer to synthesize than a short one. "
    "Short ones are quick. "
)
SENTENCES = [s.strip() + "." for s in TEXT.split(". ") if s.strip()]


def applescript(src):
    result, err = NSAppleScript.alloc().initWithSource_(src).executeAndReturnError_(None)
    if err is not None:
        raise RuntimeError(str(err))
    return result.stringValue() if result is not None else None


def js_string(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


class Spike:
    def __init__(self):
        self.window_id = None
        self.phase = None
        self.samples = {}  # phase -> dict of lists
        self.last_tick = None
        self.default_mode_fires = 0
        self.synth_on = threading.Event()
        self.stop = threading.Event()
        self.audio_q = queue.Queue(maxsize=8)
        self.underflows = 0
        self.callbacks = 0
        self.pipeline = None

    # Safari -----------------------------------------------------------------

    def open_window(self):
        page = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False)
        page.write("<!doctype html><title>Lector tick spike</title>" + "<p>" + TEXT * 4 + "</p>" * 1)
        page.close()
        self.page_path = page.name
        self.window_id = applescript(
            'tell application "Safari"\n'
            f'  make new document with properties {{URL:"file://{page.name}"}}\n'
            "  delay 1\n"
            "  return (id of front window) as text\n"
            "end tell"
        )
        self.do_js(
            "window.__tick = {n: 0, cmds: [], tick(s) { this.n++; const st = JSON.parse(s);"
            " document.title = 'tick ' + this.n + ' ' + st.phase; const c = this.cmds; this.cmds = [];"
            " return JSON.stringify(c); }}; 'ok'"
        )

    def do_js(self, js):
        return applescript(
            f'tell application "Safari" to do JavaScript {js_string(js)} in current tab of window id {self.window_id}'
        )

    def close_window(self):
        if self.window_id:
            try:
                applescript(f'tell application "Safari" to close window id {self.window_id}')
            except Exception as e:  # noqa: BLE001
                print("close failed:", e)
        if getattr(self, "page_path", None):
            os.unlink(self.page_path)

    # Main-thread tick ---------------------------------------------------------

    def on_tick(self, _timer):
        now = time.perf_counter()
        s = self.samples.setdefault(self.phase, {"interval": [], "call": []})
        if self.last_tick is not None:
            s["interval"].append((now - self.last_tick) * 1000)
        self.last_tick = now
        state = '{"phase": "%s", "pos": %.3f}' % (self.phase, now)
        t0 = time.perf_counter()
        self.do_js(f"window.__tick.tick({js_string(state)})")
        s["call"].append((time.perf_counter() - t0) * 1000)

    def on_default_mode_timer(self, _timer):
        self.default_mode_fires += 1

    # Worker thread: Kokoro ----------------------------------------------------

    def synth_worker(self):
        i = 0
        gen = []
        while not self.stop.is_set():
            if not self.synth_on.is_set():
                time.sleep(0.05)
                continue
            text = SENTENCES[i % len(SENTENCES)]
            i += 1
            t0 = time.perf_counter()
            chunks = [r.audio.numpy() for r in self.pipeline(text, voice="af_heart", speed=1.1)]
            dt = time.perf_counter() - t0
            audio = np.concatenate(chunks).astype(np.float32)
            gen.append((self.phase, dt, len(audio) / 24000))
            try:
                self.audio_q.put(audio, timeout=0.5)
            except queue.Full:
                pass
        self.gen = gen

    # Audio callback: consumes generated audio, outputs silence ----------------

    def audio_cb(self, outdata, frames, _time, status):
        self.callbacks += 1
        if status.output_underflow:
            self.underflows += 1
        if not hasattr(self, "_buf") or len(self._buf) < frames:
            try:
                self._buf = np.concatenate([getattr(self, "_buf", np.zeros(0, np.float32)), self.audio_q.get_nowait()])
            except queue.Empty:
                pass
        if hasattr(self, "_buf"):
            self._buf = self._buf[frames:]
        outdata[:] = 0  # muted: never play the generated audio

    # Phases -------------------------------------------------------------------

    def run_phases(self, phase_idx=0):
        if phase_idx >= len(PHASES):
            self.finish()
            return
        name, secs, synth, menu = PHASES[phase_idx]
        self.phase = name
        self.last_tick = None
        self.callbacks_at_start = self.callbacks
        (self.synth_on.set if synth else self.synth_on.clear)()
        print(f"phase: {name} ({secs:.0f}s)", flush=True)
        nxt = NSTimer.timerWithTimeInterval_repeats_block_(secs, False, lambda t: self.run_phases(phase_idx + 1))
        NSRunLoop.mainRunLoop().addTimer_forMode_(nxt, NSRunLoopCommonModes)
        if menu:
            self.default_mode_fires = 0
            closer = NSTimer.timerWithTimeInterval_repeats_block_(secs - 0.3, False, lambda t: self.menu.cancelTracking())
            NSRunLoop.mainRunLoop().addTimer_forMode_(closer, NSRunLoopCommonModes)
            # Opening the menu blocks here in the event-tracking run loop until cancelTracking.
            self.status_item.button().performClick_(None)
            self.menu_default_fires = self.default_mode_fires

    def finish(self):
        self.stop.set()
        self.synth_on.clear()
        self.close_window()
        print()
        for name, *_ in PHASES:
            s = self.samples.get(name, {"interval": [], "call": []})
            iv, cl = s["interval"], s["call"]
            if not iv:
                print(f"{name}: no ticks")
                continue
            q = statistics.quantiles(iv, n=100)
            late = sum(1 for x in iv if x > 60)
            print(
                f"{name:28s} ticks={len(iv):4d}  interval ms p50={q[49]:.1f} p95={q[94]:.1f} p99={q[98]:.1f} "
                f"max={max(iv):.1f}  >60ms={late}  do-JS ms p50={statistics.median(cl):.1f} max={max(cl):.1f}"
            )
        print(f"default-mode timer fires while menu open: {getattr(self, 'menu_default_fires', 'n/a')} "
              f"(a {TICK_S * 1000:.0f} ms timer would fire ~{PHASES[2][1] / TICK_S:.0f} times)")
        time.sleep(0.6)
        gen = getattr(self, "gen", [])
        if gen:
            rtf = [dt / audio for _, dt, audio in gen]
            print(f"sentences generated={len(gen)}  RTF median={statistics.median(rtf):.2f} max={max(rtf):.2f}")
        print(f"audio callbacks={self.callbacks} underflows={self.underflows}")
        # AppKit's terminate path calls C exit(), which skips Python's buffer flush.
        sys.stdout.flush()
        AppHelper.stopEventLoop()


def main():
    spike = Spike()
    t0 = time.perf_counter()
    offline = os.environ.get("HF_HUB_OFFLINE") == "1"
    from kokoro import KPipeline

    spike.pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    list(spike.pipeline("Warm up.", voice="af_heart"))
    print(f"model loaded and warm in {time.perf_counter() - t0:.1f}s (HF_HUB_OFFLINE={'1' if offline else 'unset'})")

    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    spike.status_item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
    spike.status_item.button().setTitle_("Tick")
    spike.menu = NSMenu.alloc().init()
    spike.menu.addItem_(NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Tick spike running", None, ""))
    spike.status_item.setMenu_(spike.menu)

    spike.open_window()
    worker = threading.Thread(target=spike.synth_worker, daemon=True)
    worker.start()
    stream = sd.OutputStream(samplerate=24000, channels=1, dtype="float32", callback=spike.audio_cb)
    stream.start()

    tick = NSTimer.timerWithTimeInterval_repeats_block_(TICK_S, True, spike.on_tick)
    NSRunLoop.mainRunLoop().addTimer_forMode_(tick, NSRunLoopCommonModes)
    dflt = NSTimer.timerWithTimeInterval_repeats_block_(TICK_S, True, spike.on_default_mode_timer)
    NSRunLoop.mainRunLoop().addTimer_forMode_(dflt, NSDefaultRunLoopMode)

    start = NSTimer.timerWithTimeInterval_repeats_block_(0.5, False, lambda t: spike.run_phases())
    NSRunLoop.mainRunLoop().addTimer_forMode_(start, NSRunLoopCommonModes)
    try:
        AppHelper.runEventLoop(installInterrupt=True)
    finally:
        stream.stop()
        if not spike.stop.is_set():
            spike.close_window()


if __name__ == "__main__":
    sys.exit(main())
