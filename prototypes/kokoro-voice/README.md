# Prototype: Kokoro voice and playback controls

Throwaway code from the first design session, written before the project was bootstrapped. None of it is app code.

**Question it answered:** is Kokoro-82M, running locally, good enough to replace macOS Spoken Content? And do fine speed steps plus sentence and paragraph skipping feel right? **Answer: yes.** The owner rated the voice and controls well above every macOS Premium voice. Testing it also settled the **"changes apply at the next sentence"** rule: speed and voice changes let the current sentence finish, and jumps act immediately.

## Run it

```bash
cd ~/Code/lector/prototypes/kokoro-voice
uv run listen_spike.py                       # reads the front Safari tab's URL
uv run listen_spike.py <url> --speed 1.1 --voice af_bella
uv run listen_spike.py <url> --wav out.wav --count 6   # non-interactive render
```

Keys: space pause · ←/→ sentence · [ / ] paragraph · + / − speed ±0.05 · v / V voice · m toggle when changes apply (next sentence or now) · r replay · q quit. The terminal shows the paragraph and highlights the current word using Kokoro's timestamps.

## Measured (M4 Pro, 48 GB, 2026-11-07)

| What | Result |
| --- | --- |
| Model load | ~3 s warm (7 s on the very first CPU load) |
| Generation speed, CPU | RTF ~0.10–0.13 once warm, so about 8–10× faster than real time per sentence |
| Generation speed, MPS | slower than CPU for sentence-sized input (RTF 0.18–0.57). Use CPU. |
| Word timestamps | `kokoro` 0.9.4 English pipeline: every `Result.tokens[i]` has `start_ts`/`end_ts` in seconds, already scaled for `speed`. Chunks need an offset added when a long sentence splits. |
| Speed | the native `speed=` parameter takes any float; 1.05 to 1.15 sounds natural |

## Prototype versus real

All of it is prototype code. Notes on the mechanisms:

- **Text source.** It fetches the URL again and runs `trafilatura`, plus a crude cookie-banner filter. The real app reads the live DOM (see `../safari-ui`), so this part is not carried forward.
- **Worth porting:**
  - The prefetch model: generate `cur` (or `cur + 1` while a sentence is playing) through `cur + 3`, cached by `(index, voice, speed)`.
  - The `sounddevice` callback player, with pause done by writing zeros.
  - "Back restarts the sentence if more than 1.5 s in, otherwise goes to the previous one."
- Python 3.12 or 3.13. `kokoro` pulls in torch and spaCy, and downloads `en_core_web_sm` and the model weights on first run (setup-time network only).
