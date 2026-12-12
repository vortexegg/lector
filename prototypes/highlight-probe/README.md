# Prototype: why the sentence highlight fails on two pages

Throwaway code for the on-page controls phase's pinned design spike, run at its `start-phase` (2026-12-11). None of it is app code.

**Question:** the owner's walk of the any-article phase's slice 6b (2026-12-07) saw the highlight fail in their Safari on two pages. On [The Conversation's Walmart article](https://theconversation.com/when-a-walmart-closes-what-happens-to-nearby-stores-294847) no sentence is ever highlighted, while [its extreme-weather article](https://theconversation.com/extreme-weather-risk-is-scaring-big-corporations-away-from-poorer-countries-that-hurts-the-companies-too-295591), built the same way, is. On [the New Yorker](https://www.newyorker.com/news/the-political-scene/how-the-2026-midterm-results-will-change-america) the highlight works, then stops after a scroll. The answer decides how the phase draws both highlights.

## Run it (the owner)

```bash
uv run python prototypes/highlight-probe/probe.py
```

It opens one Safari window, brings it to the front, and leaves it open for the owner to close. Ten steps each change one thing, print what the page reports, and ask what the owner sees. Answers and reports go to `results.json` beside it.

## What Playwright's WebKit showed first (2026-12-11, agent-run, on the live pages)

- **Walmart:** WebKit paints the highlight. The first three sentences sit in elements laid out exactly as on the extreme-weather page (an inline `strong` in an inline `h1`; an inline-block `time`; a block `p`), and no sentence's text sits directly in a flex box. Neither page touches the highlight registry or Lector's adopted style sheet (both were instrumented before the page's own scripts ran). So nothing WebKit can see tells the two pages apart.
- **New Yorker:** the page replaces its article's nodes the first time it is scrolled (at about 1,400 px, about 90,000 characters in one mutation), and never when left alone for 20 s. 1,679 of the 1,846 text nodes the 923 sentences point into leave the document; every one of the 860 sentences affected still has its text on the page, in new nodes. The highlight's range then points into nodes no longer in the page, so nothing is painted; sentences in the nodes that stayed still light, which is the "comes back at intervals" the owner saw.

The throwaway WebKit scripts aren't kept; `probe.py` is.

## What the owner's Safari showed (2026-12-11, `results.json`)

- **Walmart: not reproduced.** In the probe's fresh window (823 px wide) the headline and the first body sentence were highlighted, as on the extreme-weather page. The page reported Lector's highlight and sheet in place. Steps 4 and 5 (red and blue highlights) did nothing at all, because of a fault in the probe: Safari runs `do JavaScript` as a classic script, so step 3's top-level `const r` stayed declared and steps 4 and 5 threw on declaring it again (`action_result` null, no `probe-red` in the registry). The owner's "n" there says nothing about Safari. Each step's action now runs in a block.
- **New Yorker: confirmed.** After the owner scrolled away and back, 1,679 of the 1,846 kept text nodes had left the document, the same count as in WebKit. The standfirst's own nodes were among those kept, so it stayed lit (steps 9 and 10); a sentence in the replaced nodes has a range into nodes no longer in the page.
