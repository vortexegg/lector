# Lector Phase 2 — Slice Index

A living overview of the slices that make up Phase 2 (Reading any article). This is **not** the detailed implementation: each slice's step-by-step plan is written just-in-time (see [../../../AGENTS.md](../../../AGENTS.md)). Source of truth for the design is [../specs/2026-11-12-lector-phase-2-reading-any-article-design.md](../specs/2026-11-12-lector-phase-2-reading-any-article-design.md).

Last updated: 2026-11-24 — slices 1 to 4 done; slice 5 started, with the "no article" checks dropped.

## Conventions

- **Nine slices.** The work changes character often (a toolchain, an owner-run capture, a design session, page-script extraction, a Python text transform, the tick and the bridge), and the design session has to come between the corpus and any extractor code entering the app. Slices 4 and 5 are cut apart so the body and the header each get their own review.
- **Migrations:** none. The corpus is files under the gitignored `data/`; there is no store or settings file this phase.
- **Interactive design sessions:** slice 3 (extraction, by looking and listening) and the opening of slice 6 (listening to clean-up). The prototype from slice 3 is kept under `prototypes/` and is the reference for slices 4 and 5.
- **Owner-run steps:** slice 2's capture of the owner's corpus (it reads the brickle database and drives the owner's Safari), and the real-Safari walks in slices 3, 6 and 9.
- **Every slice ends green on every gate** and is independently reviewable and revertible. Each gets its own branch off an up-to-date `main`, merged back with a plain fast-forward by the owner.
- **Do not run `start-phase` for this phase.** Its brainstorm happened 2026-11-12. Use `continue-slice`.

## Slices

### Slice 1 — Page script modules and esbuild (_done_)

- **Plan:** [2026-11-12-lector-phase2-slice1-esbuild.md](2026-11-12-lector-phase2-slice1-esbuild.md)

- **Goal:** the page script is split into modules and bundled by esbuild, with no change in behaviour.
- **Introduces:** the `esbuild` dev dependency; `page/` as modules with one entry; `npm run build` running esbuild and `npm run check` running `tsc --noEmit`; `tsconfig.json` for a bundler (`moduleResolution: "bundler"`, no emit). The bundle is still `src/lector/safari/page_script.js`, one IIFE whose completion value is `"ok"`.
- **Tests:** the existing page, contract and bridge tests, unchanged; the compiled-script test still loads it in WebKit; a check that the bundle defines nothing global but `window.__lector`.
- **Done when:** `npm ci` then `uv sync` builds the bundle on a fresh checkout, and editing a module and running `uv run` picks up the change; the smoke script passes in real Safari; all gates green. Settles spec §9's questions for this slice and records the outcome in AGENTS.md's stack notes.
- **Result:** landed in two tasks, plus docs. The build is `esbuild page/main.ts --bundle --format=iife --target=es2024` with a footer for `"ok"`; `tsc` only type-checks; `package.json` is now a uv cache key. The page script is five modules (`extract`, `sentences`, `highlight`, `keys`, `main`) with no change in behaviour. The one new test runs the bundle as a classic script and checks that `__lector` is the only global it adds. Gates: 229 passed, ruff and basedpyright clean, 55 files formatted, Biome 10 files. The real-Safari smoke script was not run: it opens and closes a Safari window, and the window-closing hazard is open until the tabs slice, so it waits for the owner's go-ahead.

### Slice 2 — Corpus capture (_done_)

- **Plan:** [2026-11-13-lector-phase2-slice2-corpus.md](2026-11-13-lector-phase2-slice2-corpus.md)

- **Goal:** the owner's corpus and a public set exist as captures that replay offline in the page tests.
- **Introduces:** `scripts/capture_corpus.py` (owner-run: samples brickle bookmarks read-only, one Safari window per article, saves the `marked` capture to `data/corpus/<id>/page.html` with `meta.json`); a public-capture script over the spike's URL list in Playwright's WebKit; the capture code as a page-script entry of its own; a replay helper and pytest fixture that serve a capture offline and skip when `data/corpus/` is absent.
- **Tests:** capture then replay on the hand-written fixtures gives the same sentences as live (spec §3, S1); the replay helper aborts every request; the capture leaves the live page unchanged; the brickle sampler against a small fake database.
- **Done when:** the owner has run the capture and `data/corpus/` holds their sample; the public set is captured; the first phase's extractor replays identically on both; all gates green.
- **Result:** landed in five tasks, plus docs and two fixes the owner's run forced. `scripts/corpus.py` (the capture record on disk, the settle wait, the capture loop, the replay helper), `page/capture.ts` (bundled to the gitignored `scripts/capture.js`), `scripts/capture_public.py` with its committed URL list, and the owner-run `scripts/capture_corpus.py`. A capture is `page.html`, `sentences.json` and `meta.json`, with `differs_at` recording where the HTML read back first differs from the page. The public set is 80 captures (79 replay as read live, public-76 skipped by `differs_at`; five others are marked and still replay). The owner's is 49 of 50: brickle-2376 is Safari's own error page on every run, and is now reported as a failure and not saved. Gates: 265 passed and 1 skipped before any captures exist; 393 passed and 1 skipped with both sets. **Deviations from the plan:** the owner's first `--dry-run` failed because the sampler read a schema assumed and not checked against their library (`item_saved_date`, and no `type` to filter on; corrected, and the plan's code with it). The replay test then found two capture defects: Safari's error page saved as an article, and a shown element a replay hid because the page's own `<style>` hides it and a sheet or script shows it, so each shown element now records its computed `display` (+9% HTML). One window, never closed (the owner's decision, after the window-closing fault), and the owner didn't see it open on any run. Four captures hold no sentences (brickle-9076, 1832, 1605 and 803), and brickle-1835, 3469, 866, 11236, 1212, 8358, 7990, 14127 and 804 hold one to three; the design session will see them as whole articles. **Re-homed:** the capture window's behaviour, to slice 8; what `sentences.json` means once the extractor changes, to slice 4; whether many marked pages mean capturing an element tree, to slice 3.

### Slice 3 — Extraction design session 👀🎧 (_done_)

- **Plan:** [2026-11-17-lector-phase2-slice3-extraction.md](2026-11-17-lector-phase2-slice3-extraction.md)

- **Goal:** the owner has agreed what Lector reads, on whole articles from their own corpus.
- **Introduces:** `prototypes/extraction/`: the hybrid (Readability's body aligned to the live text, a header finder, skip rules) and a review view that shows an article with what is read marked on it, failures first. The owner hears a code-heavy article read both ways. Nothing enters the app.
- **Tests:** none (prototype). The session runs against the corpus and the public set and reports, per article, what was read.
- **Done when:** the owner has reviewed the failures and the code-block example; the skip rules, the code-block decision, the "no article" rule and the header finder's rules are written into this index's Result note and the spec; each corpus article has a `verdict.json`; the prototype and its README are kept.
- **Result:** the owner judged their 48 bookmarks as whole pages in their own Safari over six days (2026-11-17 to 22). The prototype in `prototypes/extraction/` is the hybrid, a review page and a listening script. Each rule was measured on all 128 captures before it was kept. From 2026-11-21, any ruling on one page that would change a rule went back to the owner as the rule, its reach and options (now in AGENTS.md). The outcome, in the spec's §5.1:
  - **The test behind every rule:** solidly the article, possibly the article, or page structure and information about it. The middle kind (bios, acknowledgements) is read. A page that isn't an article but holds text worth hearing is read.
  - **Code** is read as written, chosen by ear over skipped and announced.
  - **The body:** Readability's blocks placed by an order-preserving best fit over the visible text. A block Readability cut into is read from its live element. The page's description replaces a choice with no prose (arXiv). Dropped headings are restored, and a body split over several containers is read whole.
  - **The header finder:** the headline (the title on the page, among Readability's first blocks, or an `<h1>`), a standfirst by class or a short sentence after the headline, a byline ranked by how surely it is one and widened to its author box, a date (a `<time>` or a date-shaped run, ranges included). A section label is found but not read.
  - **Skip rules:** captions, related, infobox tables, calls to action (by class, by text, and by a sign-up link in a short paragraph), share, contents, breadcrumbs, boilerplate, and sections after the article (references, journal back matter, related links, comments, and author sections that aren't prose).
  - **No article:** a bot check or block page, a subscriber gate that withholds text, a wall over a teaser under 300 words, or a body under 40 words. Pages that aren't articles aren't detected (K1).

  **Verdicts:** all 48 have a `verdict.json` (brickle-991, the plan's 49th, was a duplicate of 12291). The prototype agrees with 35. The 13 exceptions are 11 undetected non-articles (slice 5), brickle-7134 (an Internet Archive book, kept as saved) and brickle-9594 (Amazon, pinned in the roadmap). The element-tree question is closed: not worth it. **Gates** (nothing they cover was touched): 392 passed and 1 skipped, one fewer than on `main` because brickle-991's capture was removed; ruff clean; 65 files formatted, the plan's 64 plus the slice plan itself; basedpyright 0 errors; tsc clean; Biome 11 files. **Deviations from the plan:** steps 3 and 5 merged, with the owner correcting each article in the panel; the review page had to unlock scroll, re-enable disabled buttons and hide pop-ups before pages could be judged. **Re-homed:** to slice 4, invariant 4's check leaving out `script` and `style`, and whether `sentences.json` is retaken; to slice 5, the message for undetected non-articles and tables row by row; to the next slice that touches `scripts/capture_corpus.py`, refusing an `about:blank` capture; to the roadmap's extraction gaps, forum threads, store pages and text behind "Read more", kottke's site blurbs, WIRED's sign-up wall, photo stories and math; to the roadmap as a possible setting, whether bios are read.

### Slice 4 — Readability in the page script (_done_)

- **Plan:** [2026-11-23-lector-phase2-slice4-readability.md](2026-11-23-lector-phase2-slice4-readability.md)

- **Goal:** the article's body comes from Readability, aligned to the live page, on every fixture and corpus article.
- **Introduces:** the `@mozilla/readability` dependency, bundled; extraction by Readability on a clone; the live text stream and in-order alignment (spec §4.1, steps 1–2); blocks with their own text around nested blocks; text separated by `<br>`. The first phase's extractor is removed.
- **Tests:** new fixtures (Paul Graham–style `<br>` text, a list item holding a sub-list); alignment on every fixture and corpus capture (each block found, each range's text equal to its block); the DOM-unchanged test, including on replayed captures; the corpus's body text against its `verdict.json`. Decide first whether each capture's `sentences.json` is retaken or the corpus is checked against `verdict.json` alone: it records what the first phase's extractor read on the live page, and this slice replaces that extractor, so the replay test's comparison with it stops meaning what it did.
- **Done when:** the corpus and public set read their bodies as the verdicts say; the smoke script passes; all gates green.
- **Result:** landed in six tasks, plus docs. Readability runs on a clone of the page; each piece of its article is placed in the live page's visible text by a weighted longest-increasing-subsequence best fit (`page/align.ts`), kept as a span of the text stream (`page/stream.ts`), and becomes a block of live text nodes, so a sentence's range is its first character's node and offset to its last's. The first phase's extractor is gone. Four steps finish the body, each with a fixture: a paragraph Readability cut into is read whole from its live element (not when it holds math or crosses hidden text Readability kept), the page's description stands in when Readability chose no prose, later containers of the body's tag and class are read, and headings Readability dropped are read. `tests/page/test_corpus_verdicts.py` checks that each of the owner's 31 articles reads every `body` item of its verdict, in order, matched by words; brickle-7134 is a strict expected failure ("kept as saved"). Gates: 436 passed and 1 expected failure, ruff clean, 67 files formatted, basedpyright 0 errors, tsc clean, Biome 13 files. `init` took 12 ms at the median, 26 ms at the 90th percentile and 93 ms at most on the corpus; the bundle is about 105 KB. The smoke script passed in the owner's real Safari on 2026-11-24 (17 sentences, the highlight on sentence 3, a silent reading of 140 ticks with Safari's answer at 7.2 ms median and 85.7 ms at most, the page left as it was). **Deviations from the plan's decisions:** the replay test no longer checks that a replay made no requests, because a replay's layout fetches the page's fonts and lazy images (public-00, 29, 76 and brickle-6924), and `test_init_fetches_nothing` pins it on a fixture instead; the replay and verdict tests replace the comparison with `sentences.json`. **Re-homed:** a footnote marker joins its sentence (38 of 16,380 sentences, on 4 pages), to the clean-up slice; the capture scripts still write `sentences.json`, which nothing reads, to the next slice that touches them.

### Slice 5 — Header and skip rules

- **Goal:** Lector reads what the owner decided it reads, and nothing else.
- **Introduces:** the header finder (headline, standfirst, author, date, section label); unplaced sentences in the contract (TypeScript and Python types and an example); the skip rules from slice 3; tables; the code-block decision. No "no article" rule: any page is read, and only a page where nothing is found gets the message `lector read` already prints (owner, 2026-11-24).
- **Tests:** fixtures for a header outside `<article>`, captions in `figure`, a table, a code block and a page with nothing to read; the contract example both sides; the corpus against its `verdict.json` in full.
- **From the design session, settled before planning (owner, 2026-11-24):** Lector can be started on any page, and judging whether a page is an article served the session's tuning, not refusing or warning about a page. So no detector is added and no page gets a "not an article" message. Eleven of the owner's pages have "not an article" verdicts the prototype doesn't detect: list pages (brickle-10503 a Goodreads shelf, 1212 a job board, 6266 a catalogue), a forum thread (2339), search results (866), store and landing pages (803, 1832, 3278, 12309, 1835) and a site's home page (5109). They are read as Readability finds them, and the verdict test leaves out verdicts that say "not an article", as it already does. The design session's four "no article" checks (a bot check, a gate, a wall over a teaser, a body under 40 words) are dropped too: of the 128 captures they caught 10, the three bot checks read nothing anyway, and the other seven now read what they show (spec §5.1, *Any page is read*). Two more pages are read on purpose though they aren't articles, because they hold text worth hearing: brickle-9693 (a conference home page, which matches its verdict) and 9594 (an Amazon book page, which reads extra lines and is pinned in the roadmap, so its test expects that). brickle-7134 (an Internet Archive book) differs from its verdict by two items and is kept as saved, since the owner wasn't sure what is right there.
- **Done when:** the corpus tests pass in full; in the owner's Safari a page with nothing to read gets its message and a code-heavy article reads as decided; all gates green.

### Slice 6 — What Kokoro hears 🎧

- **Goal:** Kokoro is given tidied text, and Lector keeps a map back to the page text.
- **Introduces:** a listening session on corpus sentences to fix the rules; a pure clean-up function in `lector.core` with its map from spoken text to page text; the engine synthesizing the spoken text while the contract keeps the page text.
- **Tests:** each rule; the map (every spoken character maps into its sentence); the import-boundary test still passing; a real-Kokoro test on a cleaned sentence, offline.
- **From slice 5:** two listening questions that change what Kokoro hears and not the page's text. Whether a table cell is read after its column heading ("Component: CLAUDE_CONFIG_DIR…", brickle-12142's table is the example), and what to do where a block's text meets the next with nothing between them in the page's text ("list 1 of 4European diplomats" on public-07, "14xClaude" on public-66, "Ryan BrodieFounder" on public-45), which the prototype read the same way and the verdicts judged.
- **Done when:** the owner hears corpus sentences read without citation brackets, footnote numbers or spelled-out URLs, and any number or abbreviation the session flagged reads right; `scripts/check_offline.py` finds no connection; all gates green.

### Slice 7 — Misbehaving pages

- **Goal:** a reading survives a page that re-renders, ends when a single-page app navigates, and keeps going through a dialog.
- **Introduces:** ranges re-found when the current sentence's nodes leave the document; a single-page-app navigation noticed by the URL without its fragment; a timeout on the bridge's call and a "busy" answer the reader treats as a tick without commands.
- **Tests:** fixtures that replace nodes mid-reading and that `pushState` to a new URL; the reader against a fake page that answers busy, then answers again; the bridge's timeout against a fake `NSAppleScript`; the smoke script extended to a dialog and a navigation in the agent's own window.
- **Done when:** each case in spec §5.3 holds in the smoke script and on a real page; all gates green.

### Slice 8 — Tabs

- **Goal:** a reading follows its tab when it is dragged, and private windows and tab groups behave predictably.
- **Introduces:** the bridge's token search across the window's tabs, then every window; a check of what `do JavaScript` can reach in private windows and tab groups, and the one-line message where it can't.
- **Also owns: the agent's Safari runs closed the owner's other windows.** On 2026-11-12, the extraction spike's `safari_spike.py` (all afternoon) and `scripts/smoke_safari.py` (during slice 1's planning) each opened a window with `make new document`, found it by comparing window ids, and closed it with `close window id N`, and each time the owner's other Safari windows (several separate windows, each with several tabs, none full screen) disappeared. Their settings: Safari's "Open pages in tabs instead of windows" is Automatically, and macOS's "Prefer tabs when opening documents" is In full screen. The cause isn't known: `close window id N` should close one window at most. The owner chose not to investigate it then. Until this slice finds and fixes it, the smoke script runs only when the owner says so at that moment, and the slice's fix (for example, refusing to close a window that holds anything but the one tab the script opened) goes through approval like any code.
- **Also owns: the corpus script's window.** `scripts/capture_corpus.py` opens one Safari window with `make new document` and never closes it, because of the fault above. On the owner's three runs (2026-11-14) no capture window was seen to open, though pages were captured in it, so a window a script opens may appear behind the owner's other windows. Once the cause of the closing is found, decide whether the script closes its own window, and whether it should come to the front.
- **Tests:** the bridge against a fake `NSAppleScript` whose tab moves between indexes and windows, and whose tab has truly gone; the smoke script moving its own tab mid-reading.
- **Done when:** a tab dragged to a new position and into another window keeps reading in the smoke script and in the owner's Safari; all gates green.

### Slice 9 — Close-out (phase exit walk)

- **Goal:** the phase's exit criteria hold against the running system.
- **Introduces:** fixes the walk finds, as added TDD tasks; docs; the roadmap's "done" mark and learnings.
- **Done when:** every exit criterion below is walked and holds in the owner's Safari, chaining operations across slices rather than repeating each slice's own check (for example: a Substack article with a code block, dragged to another window mid-reading, then a dialog, then a navigation). Fixes found by the walk land in this slice.

## Exit criteria

1. Every article in the owner's corpus reads as the owner judged right in the design session (its `verdict.json`), or its failure is named and homed in the roadmap; the corpus tests pass.
2. The public set and the fixtures pass, with the DOM-unchanged and range invariants holding on all of them.
3. In the owner's Safari, a page with nothing to read gets a one-line message, and a code-heavy article reads as the design session decided.
4. Clean-up holds on real corpus sentences in the owner's listening: no citation brackets, footnote numbers or spelled-out URLs are heard.
5. Each misbehaving-page case in spec §5.3 is walked on a real page: a re-render, a single-page-app navigation, an overlay and a dialog.
6. A tab dragged to a new position and into another window keeps reading; private windows and tab groups behave as spec §5.4 says.
7. A warm run still makes no network connections (`scripts/check_offline.py`).
8. All six gates are green.
