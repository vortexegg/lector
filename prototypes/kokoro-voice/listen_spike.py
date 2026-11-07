#!/usr/bin/env python3
"""THROWAWAY SPIKE — listen to a web article with Kokoro TTS, fully local.

Purpose: judge Kokoro's voices and fine speed steps before designing the real tool.
Not production code: no tests, minimal error handling.

Usage:
  uv run listen_spike.py                 # reads the front Safari tab's URL
  uv run listen_spike.py <url>           # reads a given URL
  uv run listen_spike.py <url> --speed 1.1 --voice af_bella

Keys:
  space  pause / resume          ← / p   previous sentence (restart if mid-sentence)
  → / n  next sentence           [ / ]   previous / next paragraph
  + / -  speed ±0.05             v / V   next / previous voice
  m      toggle when speed/voice changes apply: next sentence (default) / immediately
  r      replay sentence         q       quit
"""

import argparse
import os
import re
import select
import subprocess
import sys
import termios
import threading
import time
import tty
import urllib.request
import warnings

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
warnings.filterwarnings("ignore")

import logging

logging.disable(logging.WARNING)

import numpy as np
import sounddevice as sd
import trafilatura
from kokoro import KModel, KPipeline

SR = 24000
REPO = "hexgrad/Kokoro-82M"
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.0 Safari/605.1.15"
)
# (voice id, lang code) — 'a' = American English, 'b' = British English.
# Ordered roughly by the Kokoro model card's quality grades.
VOICES = [
    ("af_heart", "a"), ("af_bella", "a"), ("af_nicole", "a"), ("af_aoede", "a"),
    ("af_kore", "a"), ("af_sarah", "a"), ("am_fenrir", "a"), ("am_michael", "a"),
    ("am_puck", "a"), ("bf_emma", "b"), ("bf_isabella", "b"), ("bm_george", "b"),
    ("bm_fable", "b"),
]

# Split after . ! ? … (optionally followed by a closing quote/bracket) when the
# next thing looks like a sentence start.
SENT_SPLIT = re.compile(
    r'(?:(?<=[.!?…])|(?<=[.!?…]["”’)\]]))\s+(?=["“‘(\[]?[A-Z0-9])'
)


# ---------- text ----------

def front_safari_url() -> str:
    out = subprocess.run(
        ["osascript", "-e", 'tell application "Safari" to get URL of front document'],
        capture_output=True, text=True, check=True,
    )
    return out.stdout.strip()


def load_article(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
    meta = trafilatura.extract_metadata(html)
    text = trafilatura.extract(html, include_comments=False, include_tables=False) or ""
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    # crude boilerplate filter for the spike (real tool would use Safari's DOM + Readability)
    paras = [p for p in paras if not ("cookie" in p.lower() and len(p) < 400)]
    sentences = []  # (paragraph index, sentence text)
    for pi, p in enumerate(paras):
        for s in SENT_SPLIT.split(p):
            if s.strip():
                sentences.append((pi, s.strip()))
    title = (meta.title if meta and meta.title else url)
    return title, paras, sentences


# ---------- synthesis ----------

class Synth:
    """Kokoro on CPU (measured faster than MPS on M4 Pro for sentence-sized input)."""

    def __init__(self):
        self.model = KModel(repo_id=REPO).eval()
        self.pipes = {}
        self.lock = threading.Lock()

    def _pipe(self, lang):
        if lang not in self.pipes:
            self.pipes[lang] = KPipeline(lang_code=lang, repo_id=REPO, model=self.model)
        return self.pipes[lang]

    def __call__(self, text, voice, lang, speed):
        """Returns (audio float32 array, words [(text, whitespace, start_s, end_s)], gen_seconds)."""
        t0 = time.time()
        audio_parts, words, offset = [], [], 0.0
        with self.lock:
            for r in self._pipe(lang)(text, voice=voice, speed=speed):
                if r.audio is None:
                    continue
                a = r.audio.numpy().astype(np.float32)
                for tk in (r.tokens or []):
                    st = None if tk.start_ts is None else tk.start_ts + offset
                    en = None if tk.end_ts is None else tk.end_ts + offset
                    words.append((tk.text, tk.whitespace or "", st, en))
                audio_parts.append(a)
                offset += len(a) / SR
        audio = np.concatenate(audio_parts) if audio_parts else np.zeros(SR // 10, np.float32)
        return audio, words, time.time() - t0


# ---------- playback ----------

class Player:
    def __init__(self):
        self.buf = None
        self.pos = 0
        self.paused = False
        self.done = threading.Event()
        self.stream = sd.OutputStream(
            samplerate=SR, channels=1, dtype="float32", callback=self._cb, blocksize=1024
        )
        self.stream.start()

    def _cb(self, out, frames, _t, _status):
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

    @property
    def seconds(self):
        return self.pos / SR


# ---------- app ----------

class App:
    def __init__(self, title, paras, sentences, voice, speed, speed_mode="next"):
        self.title, self.paras, self.sents = title, paras, sentences
        self.vi = next((i for i, (v, _) in enumerate(VOICES) if v == voice), 0)
        self.speed = speed
        self.speed_mode = speed_mode  # "next": apply at next sentence; "now": restart sentence
        self.playing = False          # current sentence's audio is loaded and playing
        self.playing_speed = speed
        self.playing_voice = VOICES[self.vi][0]
        self.cur = 0
        self.cache = {}  # (idx, voice, speed) -> (audio, words, gen_s)
        self.cache_cv = threading.Condition()
        self.synth = Synth()
        self.player = Player()
        self.quit = False
        self.last_rtf = None
        threading.Thread(target=self._prefetch, daemon=True).start()

    def key(self, i):
        return (i, VOICES[self.vi][0], self.speed)

    def _prefetch(self):
        """Generate current sentence first, then the next few, for current voice/speed."""
        while not self.quit:
            todo = None
            start = self.cur + (1 if self.playing else 0)
            for i in range(start, min(self.cur + 4, len(self.sents))):
                if self.key(i) not in self.cache:
                    todo = i
                    break
            if todo is None:
                time.sleep(0.05)
                continue
            k = self.key(todo)
            voice, lang = VOICES[self.vi]
            res = self.synth(self.sents[todo][1], voice, lang, self.speed)
            with self.cache_cv:
                self.cache[k] = res
                self.cache_cv.notify_all()

    def wait_audio(self, k):
        with self.cache_cv:
            while k not in self.cache and not self.quit:
                self.render(status="generating…")
                self.cache_cv.wait(0.2)
            return self.cache.get(k)

    # --- display ---
    def render(self, words=None, wi=None, status=""):
        pi, sent = self.sents[self.cur]
        voice = VOICES[self.vi][0]
        B, R, D, X = "\x1b[1m", "\x1b[7m", "\x1b[2m", "\x1b[0m"
        lines = [
            f"{B}{self.title}{X}",
            f"{D}voice {voice}  ·  speed {self.speed:.2f}x"
            + (f" (playing {self.playing_speed:.2f}x, switches next sentence)"
               if self.playing and self.playing_speed != self.speed else "")
            + (f" (playing {self.playing_voice}, switches next sentence)"
               if self.playing and self.playing_voice != voice else "")
            + f"  ·  changes apply: {self.speed_mode}"
            + f"  ·  sentence {self.cur + 1}/{len(self.sents)}"
            f"  ·  paragraph {pi + 1}/{len(self.paras)}"
            + (f"  ·  gen RTF {self.last_rtf:.2f}" if self.last_rtf else "")
            + (f"  ·  {status}" if status else "")
            + ("  ·  ⏸ PAUSED" if self.player.paused else "")
            + X,
            f"{D}space pause  ←/→ sentence  [/] paragraph  +/- speed  m speed mode  v/V voice  r replay  q quit{X}",
            "",
        ]
        # show current paragraph: other sentences dim, current bold, current word reversed
        body = []
        for j, (pj, s) in enumerate(self.sents):
            if pj != pi:
                continue
            if j != self.cur:
                body.append(f"{D}{s}{X}")
            elif words:
                parts = []
                for k, (t, ws, _, _) in enumerate(words):
                    parts.append((f"{R}{t}{X}{B}" if k == wi else t) + ws)
                body.append(B + "".join(parts) + X)
            else:
                body.append(f"{B}{s}{X}")
        lines.append(" ".join(body))
        sys.stdout.write("\x1b[H\x1b[J" + "\r\n".join(lines) + "\r\n")
        sys.stdout.flush()

    # --- control ---
    def para_start(self, i):
        pi = self.sents[i][0]
        while i > 0 and self.sents[i - 1][0] == pi:
            i -= 1
        return i

    def handle(self, k):
        """Returns 'next' | 'jump' | None."""
        n = len(self.sents)
        if k == " ":
            self.player.paused = not self.player.paused
            return None
        if k in ("q", "\x03"):
            self.quit = True
            return "jump"
        if k in ("n", "RIGHT"):
            self.cur = min(self.cur + 1, n - 1)
            return "jump"
        if k in ("p", "LEFT"):
            if self.player.seconds < 1.5 and self.cur > 0:
                self.cur -= 1
            return "jump"
        if k == "]":
            pi = self.sents[self.cur][0]
            j = self.cur
            while j < n - 1 and self.sents[j][0] == pi:
                j += 1
            self.cur = j
            return "jump"
        if k == "[":
            start = self.para_start(self.cur)
            self.cur = self.para_start(start - 1) if (self.cur == start and start > 0) else start
            return "jump"
        if k in ("+", "=", "-", "_"):
            step = 0.05 if k in ("+", "=") else -0.05
            self.speed = round(min(2.0, max(0.5, self.speed + step)), 2)
            return "jump" if self.speed_mode == "now" else None
        if k == "m":
            self.speed_mode = "now" if self.speed_mode == "next" else "next"
            return None
        if k in ("v", "V"):
            self.vi = (self.vi + (1 if k == "v" else -1)) % len(VOICES)
            return "jump" if self.speed_mode == "now" else None
        if k == "r":
            return "jump"
        return None

    def run(self):
        while not self.quit and self.cur < len(self.sents):
            self.playing = False
            res = self.wait_audio(self.key(self.cur))
            if res is None:
                break
            audio, words, gen_s = res
            self.last_rtf = gen_s / max(len(audio) / SR, 0.01)
            was_paused = self.player.paused
            self.player.load(audio)
            self.player.paused = was_paused
            self.playing_speed = self.speed
            self.playing_voice = VOICES[self.vi][0]
            self.playing = True
            last_wi = -2
            action = None
            while action is None:
                t = self.player.seconds
                wi = next(
                    (i for i, (_, _, st, en) in enumerate(words)
                     if st is not None and en is not None and st <= t < en),
                    last_wi if last_wi >= 0 else None,
                )
                if wi != last_wi:
                    self.render(words, wi)
                    last_wi = wi if wi is not None else -1
                if self.player.done.is_set():
                    if self.cur >= len(self.sents) - 1:
                        self.quit = True
                    self.cur += 1
                    action = "next"
                    break
                k = read_key(0.03)
                if k:
                    action = self.handle(k)
                    if action is None:
                        self.render(words, wi)
        self.player.buf = None


def read_key(timeout):
    r, _, _ = select.select([sys.stdin], [], [], timeout)
    if not r:
        return None
    c = sys.stdin.read(1)
    if c == "\x1b":
        r, _, _ = select.select([sys.stdin], [], [], 0.01)
        if r:
            seq = sys.stdin.read(2)
            return {"[C": "RIGHT", "[D": "LEFT", "[A": "UP", "[B": "DOWN"}.get(seq)
        return None
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?")
    ap.add_argument("--voice", default="af_heart", choices=[v for v, _ in VOICES])
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--speed-mode", choices=["next", "now"], default="next",
                    help="when speed changes take effect (toggle live with 'm')")
    ap.add_argument("--wav", help="non-interactive: render first N sentences (--count) to this WAV and exit")
    ap.add_argument("--count", type=int, default=5)
    args = ap.parse_args()

    url = args.url or front_safari_url()
    print(f"Fetching {url} …")
    title, paras, sents = load_article(url)
    if not sents:
        sys.exit("No article text found.")
    print(f"{len(sents)} sentences in {len(paras)} paragraphs. Loading Kokoro …")

    if args.wav:
        import soundfile as sf
        synth = Synth()
        lang = dict(VOICES)[args.voice]
        gap = np.zeros(int(SR * 0.25), np.float32)
        parts, total_gen = [], 0.0
        for _, s in sents[: args.count]:
            a, _, g = synth(s, args.voice, lang, args.speed)
            parts += [a, gap]
            total_gen += g
        audio = np.concatenate(parts)
        sf.write(args.wav, audio, SR)
        print(f"wrote {args.wav}: {len(audio) / SR:.1f}s audio, generated in {total_gen:.1f}s")
        return

    app = App(title, paras, sents, args.voice, args.speed, args.speed_mode)
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        sys.stdout.write("\x1b[?25l")  # hide cursor
        app.run()
    finally:
        app.quit = True
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        sys.stdout.write("\x1b[?25h\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
