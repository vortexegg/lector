# Prototype: the header and the page's structure

Throwaway code from the header design session, the Reading any article phase's slice 6b (plan: [2026-12-01-lector-phase2-slice6b-header-structure.md](../../docs/superpowers/plans/2026-12-01-lector-phase2-slice6b-header-structure.md)). None of it is app code. The session is closed (2026-12-04); the agreed rules are in the spec's §5.1 (*Header and page structure, as settled in slice 6b*) and are ported into `../../page/` by the plan's Part 3.

**Question it answers:** on whole pages, which of a page's lines are its byline and date, in what order is the header read, what is a site title, and what is a sidebar, so that what isn't the article isn't read as it. A byline or date is never read from metadata; one on the page is found and read where it stands.

## What it is

- **`page/`** is a copy of the page script (`../../page/`) as it was at the start of the session, with one change: `extract()` is split into `analyse()`, which keeps the pieces, the rule that skipped each, what Readability read from the page's metadata and the Readability blocks not found on the page, and an `extract()` that behaves as before. The session edits this copy.
- **`debug.ts`** runs `analyse()` on a replayed capture and answers the review view's result: every piece with its role and rule, the page's metadata (JSON-LD and `<meta>` tags), what each metadata claim does on the page (shown in a short line, and read as what), the fixed and sticky boxes and dialogs with the words read inside them, and the body read outside the box holding most of it.
- **`run.py`** replays every capture in `data/corpus/` offline in WebKit, writes `data/header/<id>.json`, and ranks the pages by flag.
- **`serve.py`, `index.html`, `review.ts`** are the extraction session's review view, copied. Added: the metadata and its claims in the panel, and a dashed magenta outline on each fixed or sticky box.

## Run it

```bash
cd prototypes/header
npm run build                                # a .ts edit needs a rebuild; no npm install (it uses the repo root's modules)
../../.venv/bin/python -I run.py             # every capture -> data/header/, then the flag counts
../../.venv/bin/python -I run.py --report    # the counts and the flagged pages, by link, again
../../.venv/bin/python -I run.py --parity    # the copy against ../../page/: differs on purpose now, on the pages the rules changed
../../.venv/bin/python -I run.py --verify    # the review pages rebuild the same text (loads site styles)
../../.venv/bin/python -I serve.py           # then open http://127.0.0.1:8765 in Safari
```

## The flags

A page's score is the sum of its flags' weights, and the list is ranked by it (most first; a checkbox puts it back in order of id). A flag means "look here", not "this is wrong".

| Weight | Flag |
| --- | --- |
| 10 | the page disagrees with the owner's saved verdict; a read range doesn't hold its text (a harness fault) |
| 8 | a name or date from the metadata shows in a short line of the page and that line isn't read as the byline, date, standfirst or headline |
| 6 | a byline or date is read with nothing to highlight (it comes from the metadata) |
| 5 | the headline is the site's name; the page script finds no article |
| 4 | text read inside a fixed or sticky box or a dialog; 40 or more words of body read outside the box holding most of the body |
| 3 | no headline found on the page; the headline differs from the metadata's title |
| 2 | under 15% or over 80% of the page's words are read |
| 1 | the capture's HTML reads back differently |

## Checks the harness passes

- Before any rule changed, the copy read exactly as `../../page/` did on every capture (`--parity`). It now differs on exactly the pages the rules changed (20 of 129 changed what is read).
- The review page rebuilds the offline run's text stream on every capture (`--verify`).
- Every placed piece's range holds exactly the text it claims (0 mismatches).

## Prototype versus real

Everything here is throwaway except `page/`, whose agreed changes are ported back into `../../page/` through the approval gate. The flags' weights, the claim-matching in `debug.ts` (a date is matched by its year, month and day in a line of 120 characters or fewer; a name by its text) and the review view are not meant to be ported.

## What the session settled, and what Part 3 ports

The rules, each measured on all 129 captures against the saved verdicts: nothing is read from metadata; the author on the page (a name line near the headline, with initials and a bare "Authors" label never a byline, a second author read too, and the header zone run through the first kept pieces); a wider section label; and a pop-up rule for fixed and sticky boxes. The copy's `header.ts` and `skip.ts` hold them, and `feedback.md` records each page's feedback, the causes found and each rule's reach. Part 3 ports `page/header.ts` and `page/skip.ts` changes only; the retry in `readArticle`, the dek rule and `withoutHiddenSeparator` came earlier in the session and port with them. Known gaps are in the roadmap's *Known gaps in page extraction*.

The review view carries harness fixes worth knowing if it is reused: it unlocks scroll, hides click-blocking layers, lifts scroll-reveal opacity, and paints no read text inside a fixed box (WebKit smears a custom highlight there), so what it shows is the data, not the paint.
