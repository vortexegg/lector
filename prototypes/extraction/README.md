# Prototype: what Lector reads

Throwaway code from the extraction design session, the Reading any article phase's slice 3 (plan: [2026-11-17-lector-phase2-slice3-extraction.md](../../docs/superpowers/plans/2026-11-17-lector-phase2-slice3-extraction.md)). None of it is app code.

**Question it answers:** on whole articles from the owner's own bookmarks, what should Lector read? Which skip rules, which header items and how they're found, what counts as no article, and whether code blocks are read. Each of the owner's captures ends with a `verdict.json`, which the later slices test against.

## What the session settled

The rules are written up in the spec's §5.1 and the slice index's Result note, and the reasoning behind each is in the plan's step 3. In short:

- **The body is Readability's, found on the live page by text.** Each piece Readability returns is placed by an order-preserving best fit over the visible text. Taking each piece's first occurrence after the last one derailed on repeated text. A piece Readability changed is read from its element on the live page. When Readability's choice holds no prose, the page's description is read where it shows. Headings Readability drops are put back.
- **The header finder** locates the headline, standfirst, byline and date near the top of the article, and the section label just above the headline. The label is found so it isn't taken for the headline, but it isn't read.
- **Skip rules**, each with a name: captions and credits, related links, infobox tables, calls to action, share buttons, tables of contents, breadcrumbs, boilerplate (navigation, footers, asides), and sections after the article (references, journal back matter, related links, comments, and author sections that aren't prose).
- **Every rule is judged by one test:** is the text solidly the article, possibly the article, or solidly page structure or information about the article? The middle kind is read: author bios and acknowledgements.
- **No article** means a bot check or block page, a gate that withholds the text, a wall over a teaser of fewer than 300 body words, or a body under 40 words. A page that isn't an article but holds text worth hearing is read.
- **Code is read as written**, decided by ear on brickle-12142.

## Run it

```bash
cd prototypes/extraction
npm install
npm run build                                # run.py doesn't build: rebuild after editing a .ts file
../../.venv/bin/python -I run.py            # extract every capture offline -> data/extraction/
../../.venv/bin/python -I run.py --verify   # check the review pages rebuild the same text (loads site styles, so slow)
../../.venv/bin/python -I serve.py          # then open http://127.0.0.1:8765 in Safari
../../.venv/bin/python -I listen.py brickle-12142 --code read   # plays sound
```

It needs the corpus under `data/corpus/` (slice 2's capture scripts) and the page tests' WebKit (`uv run playwright install webkit`). A full run takes about 37 s for the 128 captures: 20 ms per page at the median, 120 ms at most, in WebKit.

## The review view

The left column lists the articles in order of number, so a page stays put when a rerun changes its flags, with a filter box and a badge for each verdict: agrees, disagrees or none yet. A link ending in `#<id>` (`http://127.0.0.1:8765/#brickle-4006`) opens that article. The right side shows the article as it was captured, with its site's style sheets loaded:

| Mark | Meaning |
| --- | --- |
| amber | a header item: headline, standfirst, byline, date or section label |
| blue | the body |
| purple | code |
| red, struck through | skipped by a rule (hover to see which) |
| grey, struck through | dropped by the owner |
| green | added by the owner |

Click a read piece to drop it, a skipped one to read it, untinted text to add its line (as the role chosen in the panel), and ⌥-click a read piece to change its role. Items read without a highlight (in the page's metadata but not visible on it) have checkboxes in the panel. **Save: read as marked** writes `data/corpus/<id>/verdict.json`.

## Files

| File | What it does |
| --- | --- |
| `stream.ts` | The page's text as one stream, whitespace collapsed, in UTF-16 units, with the text node and offset behind each character. Depends only on the DOM, so the review page rebuilds exactly the offline run's stream |
| `extract.ts` | The hybrid: Readability on a clone, its pieces found in order in the visible text, named skip rules, the header finder, and the "no article" rule |
| `order.ts` | The order things are read in, shared by the extractor and the verdict |
| `review.ts` | The review page: custom highlights, clicks, the verdict panel |
| `run.py` | Runs `extract.ts` over every capture offline in WebKit; computes the flags; `--verify` checks the review pages |
| `serve.py` | The review server, on 127.0.0.1; `save_verdict` also writes a verdict from a script |
| `listen.py` | Reads an article aloud with code read, skipped or announced |
| `probe-flex.html` | Shows WebKit bug 307455 (no custom highlight on text a flex box holds directly), served at `/probe/flex` |

## Prototype versus real

**Worth consulting when planning slices 4 and 5:**

- **`stream.ts` and `align()` in `extract.ts`** are the mechanism for spec §4.1 steps 1 and 2. The best fit is a weighted longest increasing subsequence over each piece's occurrences, held in a Fenwick tree, capped at 64 occurrences a piece. Two details matter beyond it. A piece found only in hidden text is placed between its neighbours and marked hidden, not read. A `<style>` inside the article (Wikipedia's) puts its rules in a range's `toString()`, so the range-covers-its-text check has to leave out `script` and `style`.
- **The recovery of a piece Readability changed.** Each element of the clone carries `data-lector-origin`, its index among the page's elements. A piece still unplaced is read as the whole of its live element, under conditions: the element holds no other piece, is visible, and lies between the piece's placed neighbours. It must also show the piece's words in order, and hold no math. The attribute goes on the clone only, so the live page is untouched.
- **The rules in `extract.ts`** (`RULES`, `skipSections`, `findHeader`, `withheldByGate`, `blockPage`, `restoredHeadings`, `continuedBody`) are the rules as they ended. Each comment says what a rule does and which page made it necessary. The constants at the top of each section are the thresholds the owner saw the reach of. Port the behaviour, not the structure: the file grew by iteration.
- **`order.ts`**: a byline or date above the headline is read after it, and the section label and an unplaced headline come first.
- **The verdict format** (`data/corpus/<id>/verdict.json`): `{id, article, read: [{role, text, at?}], notes, reviewed_at, prototype}`. `read` is in reading order, each `text` collapsed as the stream holds it, and `at` is the stream span when the item is on the page. A page that isn't an article has `"article": false` and an empty `read`. Notes the agent added on the owner's say-so are marked as such.

**Throwaway:** the review server and page (`serve.py`, `review.ts`, `index.html`), the flag weights in `run.py`, and `listen.py`. The review page also does things the app must never do to a live page: it loads a page's style sheets through `<base>`, unlocks its scroll, re-enables its disabled buttons, and hides or clicks through fixed layers. That's fine only because it works on a replayed capture.

**Shortcuts the app can't take:**

- It runs on replayed captures in Playwright's WebKit, not Safari. Visibility comes from `checkVisibility` over the capture's re-applied marks.
- It's one 1,190-line file with debug exports (`window.__extract.lineTexts`).
- Its piece text is Readability's whitespace-collapsed text, with no further normalization (non-breaking spaces, curly quotes, soft hyphens), which slice 4 owns.
- Tables are read as their cells' text in order, not row by row, which slice 5 owns.
