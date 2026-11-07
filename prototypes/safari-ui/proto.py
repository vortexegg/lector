#!/usr/bin/env python3
"""PROTOTYPE — on-page Safari controls + highlight, driven by a local Kokoro engine.

Injects overlay.js into the front Safari tab, reads the article's sentences from the
live DOM, and plays them with Kokoro. A ~40 ms loop calls __listen.tick(state) via
AppleScript `do JavaScript` (in-process NSAppleScript, ~3 ms per call) to push
playback state to the page and drain the page's UI commands.

Run:  uv run proto.py            (front Safari tab must be showing an article)
Stop: ✕ on the page, Ctrl-C here, or navigate away.
Requires Safari ▸ Settings ▸ Developer ▸ "Allow JavaScript from Apple Events".
"""

import json
import logging
import os
import signal
import sys
import threading
import time
import warnings
from pathlib import Path

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
warnings.filterwarnings("ignore")
logging.disable(logging.WARNING)

import numpy as np
import sounddevice as sd
from Foundation import NSAppleScript

SR = 24000
REPO = "hexgrad/Kokoro-82M"
VOICES = [
    ("af_heart", "a"), ("af_bella", "a"), ("af_nicole", "a"), ("af_aoede", "a"),
    ("af_kore", "a"), ("af_sarah", "a"), ("am_fenrir", "a"), ("am_michael", "a"),
    ("am_puck", "a"), ("bf_emma", "b"), ("bf_isabella", "b"), ("bm_george", "b"),
    ("bm_fable", "b"),
]
LANG = dict(VOICES)
TICK_S = 0.04
OVERLAY = Path(__file__).with_name("overlay.js")
# Same-length substitutions so Kokoro's token text can be found in the page's text.
SAME_LEN = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', " ": " "})


# ---------- Safari bridge ----------

class Bridge:
    def __init__(self):
        r = self._run(
            'tell application "Safari" to return (id of front window as text) & "," & '
            '(index of current tab of front window as text)'
        )
        self.win, self.tab = r.split(",")

    @staticmethod
    def _run(src):
        res, err = NSAppleScript.alloc().initWithSource_(src).executeAndReturnError_(None)
        if err:
            raise RuntimeError(err.get("NSAppleScriptErrorMessage", str(err)))
        return res.stringValue() if res is not None else None

    def js(self, code):
        esc = code.replace("\\", "\\\\").replace('"', '\\"')
        return self._run(
            f'tell application "Safari" to do JavaScript "{esc}" in tab {self.tab} of window id {self.win}'
        )


# ---------- synthesis ----------

class Synth:
    def __init__(self):
        from kokoro import KModel, KPipeline
        self._KPipeline = KPipeline
        self.model = KModel(repo_id=REPO).eval()
        self.pipes = {}

    def __call__(self, text, voice, speed):
        lang = LANG[voice]
        if lang not in self.pipes:
            self.pipes[lang] = self._KPipeline(lang_code=lang, repo_id=REPO, model=self.model)
        t0 = time.time()
        parts, words, offset = [], [], 0.0
        for r in self.pipes[lang](text, voice=voice, speed=speed):
            if r.audio is None:
                continue
            a = r.audio.numpy().astype(np.float32)
            for tk in r.tokens or []:
                if tk.start_ts is not None and tk.end_ts is not None:
                    words.append((tk.text, tk.start_ts + offset, tk.end_ts + offset))
            parts.append(a)
            offset += len(a) / SR
        audio = np.concatenate(parts) if parts else np.zeros(SR // 10, np.float32)
        return audio, words, time.time() - t0


def u16(s, i):
    return len(s[:i].encode("utf-16-le")) // 2


def align(raw, words):
    """Map Kokoro tokens to [start_s, end_s, utf16_start, utf16_end] within the page's sentence text."""
    hay = raw.translate(SAME_LEN)
    out, pos = [], 0
    for txt, st, en in words:
        txt = txt.translate(SAME_LEN)
        if not any(c.isalnum() for c in txt):
            continue
        j = hay.find(txt, pos)
        if j < 0 or j - pos > 40:
            continue
        out.append([round(st, 3), round(en, 3), u16(raw, j), u16(raw, j + len(txt))])
        pos = j + len(txt)
    return out


# ---------- playback ----------

class Player:
    def __init__(self):
        self.buf, self.pos, self.paused = None, 0, False
        self.done = threading.Event()
        self.stream = sd.OutputStream(samplerate=SR, channels=1, dtype="float32",
                                      callback=self._cb, blocksize=1024)
        self.stream.start()

    def _cb(self, out, frames, _t, _s):
        b = self.buf
        if b is None or self.paused:
            out.fill(0)
            return
        n = max(0, min(frames, len(b) - self.pos))
        out[:n, 0] = b[self.pos:self.pos + n]
        out[n:, 0] = 0
        self.pos += n
        if self.pos >= len(b):
            self.done.set()

    def load(self, audio):
        self.buf = None
        self.pos = 0
        self.done.clear()
        self.buf = audio

    def stop(self):
        self.load(None)


# ---------- engine ----------

class Engine:
    def __init__(self, sents, voice="af_heart", speed=1.0, mode="next"):
        self.sents = sents                      # [{t, p, tag}]
        self.texts = [" ".join(s["t"].translate(SAME_LEN).split()) for s in sents]
        self.voice, self.speed, self.mode = voice, speed, mode
        self.cur = 0
        self.need_load = True                   # current sentence not yet playing
        self.playing_speed = speed
        self.playing_voice = voice
        self.done = False
        self.seq = 0
        self.words_out = None
        self.status = "loading voice model…"
        self.logq = []
        self.cache = {}
        self.cv = threading.Condition()
        self.synth = None
        self.player = Player()
        self.quit = False
        threading.Thread(target=self._prefetch, daemon=True).start()

    def log(self, line):
        self.logq.append(line)

    def key(self, i):
        return (i, self.voice, self.speed)

    def _prefetch(self):
        t = time.time()
        self.synth = Synth()
        self.log(f"engine: Kokoro loaded in {time.time() - t:.1f}s (CPU)")
        self.status = ""
        while not self.quit:
            start = self.cur + (0 if self.need_load else 1)
            todo = next((i for i in range(start, min(self.cur + 4, len(self.sents)))
                         if self.key(i) not in self.cache), None)
            if todo is None:
                time.sleep(0.03)
                continue
            k = self.key(todo)
            audio, words, g = self.synth(self.texts[todo], k[1], k[2])
            with self.cv:
                self.cache[k] = (audio, align(self.sents[todo]["t"], words), g)
            self.log(f"gen s{todo + 1} {k[1]} {k[2]:.2f}x: {g:.2f}s for {len(audio) / SR:.1f}s audio"
                     f" ({len(words)} tokens)")

    # --- state machine, called every tick ---
    def step(self):
        if not self.need_load and self.player.done.is_set():
            if self.cur >= len(self.sents) - 1:
                if not self.done:
                    self.done = True
                    self.log("finished")
            else:
                self.cur += 1
                self.need_load = True
        if self.need_load and not self.done:
            with self.cv:
                res = self.cache.get(self.key(self.cur))
            if res is None:
                if self.synth is not None:
                    self.status = "generating…"
                return
            audio, words, _ = res
            paused = self.player.paused
            self.player.load(audio)
            self.player.paused = paused
            self.playing_speed = self.speed
            self.playing_voice = self.voice
            self.need_load = False
            self.status = ""
            self.seq += 1
            self.words_out = words

    def state(self):
        s = {
            "seq": self.seq, "cur": self.cur, "n": len(self.sents),
            "paused": self.player.paused or self.need_load, "done": self.done,
            "pos": round(self.player.pos / SR, 3), "speed": self.speed,
            "playingSpeed": self.playing_speed, "voice": self.voice,
            "playingVoice": self.playing_voice, "mode": self.mode,
            "status": self.status, "log": self.logq,
        }
        self.logq = []
        if self.words_out is not None:
            s["words"] = self.words_out
            self.words_out = None
        return s

    def goto(self, i):
        self.cur = max(0, min(i, len(self.sents) - 1))
        self.done = False
        self.player.stop()
        self.need_load = True

    def handle(self, c):
        cmd = c.get("cmd")
        n = len(self.sents)
        if cmd == "toggle":
            if self.done:
                self.goto(0)
                self.player.paused = False
            else:
                self.player.paused = not self.player.paused
        elif cmd == "next":
            self.goto(self.cur + 1)
        elif cmd == "prev":
            restart = (self.player.pos / SR) >= 1.5 or self.cur == 0
            self.goto(self.cur if restart else self.cur - 1)
        elif cmd == "nextPara":
            p, j = self.sents[self.cur]["p"], self.cur
            while j < n - 1 and self.sents[j]["p"] == p:
                j += 1
            self.goto(j)
        elif cmd == "prevPara":
            start = self._para_start(self.cur)
            self.goto(self._para_start(start - 1) if self.cur == start and start > 0 else start)
        elif cmd == "jump":
            self.goto(int(c["i"]))
            self.player.paused = False
        elif cmd in ("speed", "setSpeed"):
            new = self.speed + c["delta"] if cmd == "speed" else c["value"]
            self.speed = round(min(2.0, max(0.5, new)), 2)
            if self.mode == "now":
                self.goto(self.cur)
        elif cmd == "mode":
            self.mode = c["mode"]
        elif cmd == "voice":
            # Like speed: by default the current sentence finishes in the old voice.
            self.voice = c["voice"]
            if self.mode == "now":
                self.goto(self.cur)
        elif cmd == "close":
            self.quit = True

    def _para_start(self, i):
        p = self.sents[i]["p"]
        while i > 0 and self.sents[i - 1]["p"] == p:
            i -= 1
        return i


def main():
    bridge = Bridge()
    href = bridge.js("location.href")
    print(f"Attaching to Safari tab: {href}")
    r = bridge.js(OVERLAY.read_text())
    if r != "ok":
        sys.exit(f"overlay injection failed: {r!r}")
    info = json.loads(bridge.js(
        f"JSON.stringify(__listen.init({json.dumps({'voices': [v for v, _ in VOICES]})}))"
    ))
    sents = info["sentences"]
    if not sents:
        sys.exit("No article text found on this page.")
    print(f"{len(sents)} sentences found. Controls are on the page; Ctrl-C here to stop.")

    eng = Engine(sents)
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    try:
        while not stop.is_set() and not eng.quit:
            t0 = time.perf_counter()
            eng.step()
            payload = json.dumps(eng.state())
            res = bridge.js(f"window.__listen ? JSON.stringify(__listen.tick({payload})) : 'GONE'")
            if res in (None, "GONE"):
                print("Page changed or overlay removed; stopping.")
                break
            for c in json.loads(res):
                eng.handle(c)
            time.sleep(max(0.0, TICK_S - (time.perf_counter() - t0)))
    finally:
        eng.quit = True
        eng.player.stop()
        try:
            bridge.js("window.__listen && __listen.destroy()")
        except Exception:
            pass
        print("Stopped.")


if __name__ == "__main__":
    main()
