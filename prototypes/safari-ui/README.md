# Prototype: Safari-side controls and highlighting

Throwaway code from an interactive design session, written before the project was bootstrapped. None of it is app code.

**Question it answers:** what should the Safari side of "listen to this page" look and feel like? That covers where the controls live, how the spoken text is highlighted, whether the page follows along, and how you start reading from a chosen spot. It also tests one mechanism: can AppleScript `do JavaScript` drive an on-page UI fast enough?

## Run it

1. Open an article in Safari. Make sure the tab you want is the current one in the front window.
2. Safari ▸ Settings ▸ Developer ▸ **Allow JavaScript from Apple Events** must be on. It already is on this Mac.
3. Run:

   ```bash
   cd ~/Code/lector/prototypes/safari-ui
   uv run proto.py
   ```

Reading starts within a few seconds. To stop, click ✕ on the page, press Ctrl-C in the terminal, or navigate away.

## What to try

The **Prototype panel** at the top left switches between variants. Everything else stays the same, so a comparison isolates the thing being compared. Choices are remembered per site.

| Setting | Options |
| --- | --- |
| Controls | `bar` (floating bar at the bottom) · `pill` (compact, bottom right, expands on hover) · `popover` (imitates a Safari toolbar-extension popup) |
| Highlight | `both` (sentence plus the current word) · `sentence` · `word` · `none` |
| Follow scroll | Keeps the spoken sentence in view; pauses for 4 s after you scroll by hand. Also a checkbox in the popover ("Follow along on page"); turning it on snaps back to the current sentence. |
| Click to jump | `alt-click` (⌥-click a sentence to read from there) · `click` · `off` |
| Changes apply | `next` (speed and voice changes wait for the current sentence to finish; the default) · `now` (restart the sentence) |

Keyboard, with the page focused: ⌥Space play/pause · ⌥← / ⌥→ sentence · ⌥↑ / ⌥↓ paragraph · ⌥− / ⌥= speed.

The panel's event log shows every UI command, every sentence generation (time and audio length), and the average bridge tick interval.

## How it works

- `overlay.js` is injected into the tab. It finds the article in the **live DOM**: it picks the `article`/`main` element with the most paragraph text, or failing that the element directly holding the most `<p>` text, and drops nav, aside, footer and share widgets. It splits each block into sentences with `Intl.Segmenter` and highlights with the **CSS Custom Highlight API**, so the page's DOM is never modified. The UI lives in a shadow root so page CSS can't affect it.
- `proto.py` runs Kokoro (CPU) with a prefetch thread, plays audio through `sounddevice`, and calls `__listen.tick(state)` every 40 ms through in-process `NSAppleScript`, about 3 ms per call. A tick pushes playback state in and drains UI commands out. Word timing is sent once per sentence, and the page animates the word highlight locally from the playback position.
- Kokoro's tokens are matched to the page's sentence text to get UTF-16 offsets for the word highlight. Curly quotes are normalized on both sides.

## Prototype versus real

All of it is prototype code. Pieces worth consulting at plan time for **mechanism**:

- Live-DOM extraction plus `Intl.Segmenter` plus Custom Highlight ranges. Works on the test article: 307 sentences, no cookie banner.
- One state-push and command-drain tick, with word timing interpolated on the page.
- "Changes apply at the next sentence": the engine generates ahead only from `cur + 1` while a sentence is playing.
- **NSAppleScript is not thread-safe.** Two threads calling it at once gave error -1751. Keep all Safari calls on one thread.

Deliberately skipped: robust extraction across many sites, pages that load content lazily, iframes, multiple tabs, persistence beyond `localStorage` prefs, and PDFs.
