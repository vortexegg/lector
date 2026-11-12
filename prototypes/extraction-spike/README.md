# Spike: capturing pages, and Readability on the live page

Throwaway code from the Reading any article phase's `start-phase` (2026-11-12). None of it is app code. It answered three questions the phase spec rests on, and then ran an 80-article comparison that chose the extractor. The findings are in [the phase spec](../../docs/superpowers/specs/2026-11-12-lector-phase-2-reading-any-article-design.md) §3; this README says what each file did and how to rerun it.

## Questions and answers

- **S1: does a captured page replay offline with the same extraction?** Yes, if the capture records the live page's computed `display: none` and `visibility: hidden` as attributes on a clone and re-applies them with one rule (`capture('marked')` in `spike.ts`). Plain `outerHTML` loses the page's CSS and changes which blocks are visible.
- **S2: can Readability drive a highlight on the live page?** Yes, by searching each of its paragraphs in order through the live page's text (`readabilityAligned()`), not by mapping nodes, which Readability's retry and its new paragraphs break.
- **S3: esbuild and TypeScript 7.** `npm run build` type-checks with `tsc` and bundles with esbuild into one IIFE.
- **Which extractor?** `collect.py`, `broad.py`, `outline.py` and `rubric.md` ran the first phase's extractor, Readability and a hybrid over 80 public pages, and agents judged the outlines against the owner's rules. Readability won on the body; the header and the skip rules are Lector's to add.

## Files

| File | What it does |
| --- | --- |
| `spike.ts` | The page-side code: `capture`, `readability` (node mapping, abandoned), `readabilityAligned`, `blockVisibility`, and `compare`, which outlines every visible line of a page and marks which candidate reads it |
| `webkit_spike.py`, `webkit_spike2.py` | S1 and S2 in Playwright's WebKit on six public articles |
| `safari_spike.py` | S1 in real Safari: opens a window of its own per article, captures, closes it, then replays in WebKit |
| `diff_spike.py` | Prints where the first phase's extractor and Readability disagree on the captured pages |
| `collect.py` | Draws the 80-page sample from 30 sites' feeds and Hacker News into `sample.json` |
| `broad.py`, `outline.py` | Run the three candidates over the sample and write an outline per page for judging |
| `rubric.md` | The owner's rules, as given to the judges |

## Run it

```bash
cd prototypes/extraction-spike
npm install && npm run build
../../.venv/bin/python -I collect.py     # or reuse sample.json
../../.venv/bin/python -I broad.py       # then outline.py
```

The page tests' WebKit (`uv run playwright install webkit`) must be installed. `safari_spike.py` drives real Safari in windows it opens and closes, so run it only with the owner's agreement.

## Prototype versus real

All of it is prototype code, and its outputs (captured pages, outlines, verdicts) aren't committed: they hold other sites' article text. What to consult at plan time:

- The `marked` capture format, including why it records computed style rather than layout boxes (`display: contents` wrappers have no boxes, yet their children show).
- The in-order text alignment, and its known flaw: the outline code iterates code points but indexes UTF-16, which shifted line boundaries after emoji. Count in UTF-16 units throughout.
- The outline's leaf-block rule missed the own text of a block that holds nested blocks; the real extractor must not.
- Playwright for Python passes a route handler `(route)` or `(route, request)` according to how many parameters it declares, and a default argument counts, so bind values with a factory, not `lambda r, html=html:`.
