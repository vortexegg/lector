# Lector Phase 2 — Reading any article

Status: design agreed 2026-11-12 (brainstormed through `start-phase`); slice index at [../plans/2026-11-12-lector-phase2-slices.md](../plans/2026-11-12-lector-phase2-slices.md).

Companion documents: [roadmap](../../roadmap.md); [the product design](2026-11-07-lector-design.md), whose §7 and §8.1 pinned this phase's question (which extractor, judged on the owner's bookmarks); [the first phase's spec](2026-11-07-lector-phase-1-read-the-front-tab-design.md), which built the page script, the page–app contract, the bridge and the tick this phase changes, and whose invariants still hold; [AGENTS.md](../../../AGENTS.md); and the spike behind this spec, [prototypes/extraction-spike](../../../prototypes/extraction-spike/README.md).

## 1. Purpose and scope

The first phase reads one article well. This phase makes `lector read` read the article on any page the owner is likely to open, and say clearly when a page has no article. It is about **what gets read**, not how the reading is controlled: the popover, the word highlight, follow along, ⌥-click, starting at a selection, saved settings and the debug panel moved to the on-page controls phase (see §3 and §7).

In scope:

- **The extractor:** Mozilla's Readability.js finds the article's body, aligned by text to the live page so the highlight still works, with a layer of Lector's own: a header finder (headline, standfirst, author, date, section label), skip rules for what the owner doesn't want read, tables, and blocks that hold text of their own around nested blocks.
- **The page script's toolchain:** modules bundled by esbuild, with `tsc` type-checking only.
- **The corpus:** a capture script the owner runs over a sample of their brickle bookmarks, a second script for public pages, and offline replay of both captures in the page tests.
- **An extraction design session:** a throwaway hybrid prototype, run on the corpus and a public sample, reviewed by the owner as whole articles, which settles the skip rules and the code-block question.
- **What Kokoro hears:** text clean-up before synthesis, on the Python side, with a map from what is spoken back to the page text.
- **Misbehaving pages:** pages that re-render, navigate without reloading, or raise a dialog during a reading.
- **Tabs:** a reading that survives its tab being dragged, and a checked answer for private windows and tab groups.

## 2. Guiding principles

All the project principles in [AGENTS.md](../../../AGENTS.md) apply. This phase leans hardest on three:

- **Look, don't touch.** Readability rewrites the document it is given, so it only ever gets a clone of the page; the live page is read, never changed. The capture is made from a clone too.
- **The voice doesn't know about Safari.** The clean-up of what Kokoro hears lives in `lector.core`, where a later PDF reader can use it.
- **Never lose your place.** A dragged tab, a re-rendering page and a dialog all leave the reading going. Only the page going away ends it, and a navigation inside a single-page app counts as going away.

Phase-specific:

- **Judge on whole articles, not snippets.** Every extraction decision is made by looking at whole articles with what gets read marked on them, or by listening, never by ruling on fragments. The design session exists for this.
- **Evidence over taste for the extractor.** The choice of Readability rests on the spike's 80-article test (§3), and every later change to extraction is checked against the corpus.

## 3. Context: what shaped the design

- **The phase split** (owner, 2026-11-12). The roadmap's entry for this phase held about 13 slices of two different kinds: corpus-driven extraction work, and look-and-feel controls. It was split. This phase keeps extraction, clean-up, misbehaving pages and tabs; a new **on-page controls** phase, before the menu bar phase, takes the rest. The one link between the two is the clean-up's map back to page text, which this phase designs and the word highlight uses.
- **S1, can a captured page be replayed faithfully?** *Yes, in the right format.* A clone of the live DOM with scripts removed, in which each element the live page computed as `display: none` gets `data-lector-hidden="display"`, each `visibility: hidden` one gets `"visibility"`, each visible one gets `data-lector-shown`, each one that shows also records how (`data-lector-display="block"`, `"flex"` and so on), and added style rules re-apply them all. Replayed offline in Playwright's WebKit with every request aborted, it gave exactly the live page's sentences on 6 of 6 pages captured in WebKit and 4 of 4 captured in live Safari. Plain `outerHTML` is not faithful: without the page's CSS up to 37 blocks a page changed visibility, and it matched only because those blocks sat outside the article. Marking "has no layout boxes" instead of the computed style broke on `display: contents` wrappers. A capture takes 37–65 ms in Safari and is 69–193 KB. It doesn't hold shadow DOM or iframe content, and it is the page as it was at that moment. The corpus slice's 80-page run (Playwright's WebKit) and 50-bookmark run (the owner's Safari) added three findings. **Encoding:** Playwright's WebKit ignores the charset of a fulfilled response, so a replayed page decoded as `windows-1252`; the capture now declares `<meta charset="utf-8">` itself. **The HTML round trip:** a script can build a DOM that HTML can't hold (bigfoot.js puts a `<div>` inside each footnoted paragraph, which reading the HTML ends the paragraph at), so a capture reads its own HTML back and records `differs_at`, the first element that moved; of the 80 public pages 6 are marked, and 5 of those still replay with the same sentences. **Display:** the page's own `<style>` can hide an element that an external style sheet or script then shows (a reviews widget did), and a replay without that sheet hides it, so each shown element records its computed `display` too; the 80 captures grew 9% for it.
- **S2, can Readability drive a live highlight?** *Yes, by text, not by node.* Readability works on a clone of the document and hands back cleaned HTML. Mapping its output back by node identity fails: on Paul Graham's essay it kept 13 of 11,619 words, because Readability builds new paragraphs and, when its first pass finds too little text, retries by restoring the page from an HTML string. Mapping by text works: each of Readability's paragraphs, whitespace collapsed, is searched for in order through the live page's text, and the match gives live text nodes and offsets. On all six pages in both browsers every paragraph was found and every range's text matched, in 6–14 ms. It is the same sequential search the design uses to align Kokoro's tokens (design §6).
- **S3, a bundler.** esbuild 0.28.2 bundles TypeScript and an npm import into one IIFE in 6 ms, and `tsc` 7.0.2 type-checks the same code with `moduleResolution: "bundler"` and `noEmit`. A bundle with Readability is 89 KB unminified; injecting it through `do JavaScript` took 8–30 ms in Safari, once per reading. TypeScript 7 has no `outFile` (AGENTS.md's stack notes), so a page script in several files needed a bundler anyway, and the on-page controls phase will need one for the popover.
- **The broad test: which extractor.** 80 pages, two from each of 30 sites' feeds (news, magazines, science writing, Substack, personal blogs) and 20 from Hacker News's front page, were loaded in WebKit and each was outlined line by line, marked with what each candidate reads: the first phase's extractor, Readability, and a hybrid (Readability's body without captions, led by the lines the first phase's extractor reads before it). Eight agents judged them against the owner's rules (§5.1). 18 pages weren't readable articles to a browser without the owner's logins (12 paywalls, 6 product pages, demos or downloads). Of the other 62:

  | | First phase's extractor | Readability | Hybrid |
  | --- | --- | --- | --- |
  | Misses (almost) the whole body | 10 (every Substack post, The Conversation, Paul Graham) | 1 (an interactive New Yorker Q&A) | 1 |
  | Misses the headline | 16 | 50 (it returns the title as metadata, not text) | 16 |
  | Misses the byline / the date | 39 / 43 | 38 / 40 | 39 / 34 |
  | Junk read most often | related and "most viewed" lists, tags | captions, calls to action | a mix of both |
  | Verdicts: good / minor / bad | 4 / 37 / 21 | 2 / 5 / 55 | 10 / 35 / 17 |

  **Adopted:** Readability for the body, with Lector's own header finder and skip rules around it. The first phase's extractor fails by structure (it needs `<article>` and `<p>`), and whole platforms don't use them; Readability's failures are mostly the header, which Lector can add, and junk it keeps, which rules can remove. Two flaws in the test harness are known: emoji shifted line boundaries on about three pages, and the outline missed Readability's text in list items that hold nested lists, which made it look worse, not better. The judges were agents reading outlines, not the owner listening, and none of the pages came from the owner's bookmarks; the design session and the corpus check both.
- **Found by the broad test, needed whatever the extractor:** a block whose own text sits around nested blocks (Dan Luu's predictions, about 4,200 words: a list item's text above its sub-list) is skipped by the first phase's extractor; tables and code blocks aren't read; and the byline and date are usually outside what any extractor treats as the article.
- **Research: Readability's state.** `@mozilla/readability` 0.6.0 (March 2025) is the current release; it is the code behind Firefox's Reader View. Its `serializer` option returns the article element itself, its metadata includes `title`, `byline`, `publishedTime` and `excerpt`, and it judges visibility from inline style and the `hidden` and `aria-hidden` attributes only, so it gives the same answer on a capture as on the live page.
- **Research: Safari's scripting dictionary has no tab id.** Safari 27.2's `Safari.sdef` gives a tab only `source`, `URL`, `index`, `text`, `visible` and `name`. Tab identity has to rest on the reading's token, which the bridge already checks on every call.

## 4. Data model and contracts

No database and no settings file in this phase (saved settings are the on-page controls phase's). The corpus is files under the gitignored `data/`.

### 4.1 What changes, and which slice introduces it

**The page script's layout** (the modules-and-esbuild slice). `page/` becomes modules with one entry, bundled by esbuild into the same `src/lector/safari/page_script.js` the bridge loads today, as one IIFE whose completion value is still `"ok"`. `npm run build` runs esbuild; `npm run check` runs `tsc --noEmit`; `hatch_build.py` and uv's `cache-keys` keep working as they do. Behaviour doesn't change in that slice, and the existing page and contract tests pass unchanged.

**Extraction inside the page script** (the Readability slice, then the header-and-filters slice). The seam stays where the first phase put it: extraction produces blocks of live text nodes, and everything after it (sentences, ranges, the highlight) works on blocks. What changes is how blocks are found:

1. Readability runs on `document.cloneNode(true)`, with `serializer` returning the article element.
2. The live page's text is walked once into a stream with whitespace collapsed, remembering the text node and offset behind each character. Each of Readability's leaf blocks is searched for in order from where the last was found; each match becomes a block of live text nodes. A block holding nested blocks contributes its own text as well.
3. The header finder looks for Readability's `title`, and the standfirst, author, date and section label the design session settles on, in the live page's text near the top of the article. A header item that isn't visible on the page is read without a highlight (see *Unplaced sentences* below).
4. The skip rules from the design session remove what the owner doesn't want read.
5. When there is no article (Readability returns nothing, or the rules the design session sets for "too little text" say so), `init` answers with no sentences, which `lector read` already turns into a one-line message.

**Unplaced sentences** (the header-and-filters slice). A sentence can now be read with nothing on the page to highlight, such as an author name that appears only in the page's metadata. The contract's sentence gains a way to say so. The exact shape is that slice's (for example an optional field on `PageSentence`), with its contract example and both sides' types updated; `tick` with `cur` on an unplaced sentence empties the highlight.

**The corpus** (the corpus-capture slice):

- `scripts/capture_corpus.py`, run by the owner: reads a sample of bookmarks from the brickle database (read-only), opens each in one Safari window, waits for the page to settle, injects the capture code, and saves the `marked` capture. The window is opened once and never closed by the script (scripts that closed a Safari window of their own have closed the owner's other windows; the cause is the tabs slice's to find), so the owner closes it. The sample is 50 bookmarks taken from each year saved in turn, at most two from a site, with a fixed seed; banished bookmarks and PDFs are left out. A bookmark Safari can't load, which it answers with its own error page, is a named failure and isn't saved.
- A second script captures public pages (the spike's 80-article sample, regenerated) in Playwright's WebKit, so a repeatable public set exists that the agent can run on.
- `data/corpus/<id>/` holds `page.html` (the capture), `sentences.json` (what the first phase's page script read on the live page, so a replay can be checked against it) and `meta.json` (`id`, `source`, `requested`, the URL it ended up at, `title`, `captured_at`, `settled`, and `differs_at`: where the HTML read back first differs from the page, or null); the design session adds `verdict.json`, the owner's judgement of what should be read. All of `data/` stays gitignored.
- Page tests replay captures offline in WebKit with every request aborted and skip when `data/corpus/` is absent.

**What Kokoro hears** (the clean-up slice): a pure function in `lector.core` that turns a sentence's page text into the text Kokoro is given, plus a map from each character of the spoken text back to the page text. The sentence text in the contract stays exactly as on the page; the engine synthesizes the spoken text, and its cache stays keyed by `Rendition`. The rules (citation brackets, bare URLs, footnote numbers, and whatever the listening session finds in numbers, abbreviations and acronyms) are that slice's. The on-page controls phase's word highlight maps Kokoro's token offsets through this map, then to UTF-16 page offsets.

**A busy page** (the misbehaving-pages slice). When the page can't answer because a dialog is up, the bridge stops waiting after a short timeout and the tick goes on without the page's commands that time; the player, the engine and the session keep moving, and the highlight catches up when the page answers again. The reader's `Page` protocol gains a way to say "busy" alongside `GONE`; the timeout and the exact shape are that slice's.

**Tab identity** (the tabs slice). When the tab the bridge addresses has gone, or holds another reading's token, the bridge looks for its token in the other tabs of the window, then in every window, and if it finds it, addresses that tab from then on. Only when no tab holds the token has the page gone.

### 4.2 Invariants

The first phase's invariants 1–8 (its spec §4.2) all still hold. This phase could plausibly break these, so it states them:

1. **The live page is never changed.** Readability, the capture and anything else that rewrites a document get a clone. The DOM-unchanged test from the first phase still passes on every fixture, and it also runs against replayed corpus captures.
2. **The sentence list is fixed for a reading.** Ranges may be re-found when the page replaces nodes, but the sentences, their order and their paragraph numbers never change after `init`, so the session's indexes stay valid.
3. **A sentence's text in the contract is the page's text.** Clean-up changes only what Kokoro is given, never `t`.
4. **Every placed sentence's range covers its text.** A range's `toString()`, whitespace collapsed, equals the sentence's text, whatever the extractor did.
5. **Extraction makes no network requests.** Readability is bundled into the page script; nothing is fetched at run time (the offline guarantee, first phase invariant 6).
6. **Only the owner's script reads the brickle database or captures from the owner's Safari**, and real captures never leave `data/`.

### 4.3 Ownership and the safety boundary

- **The brickle database** is read only by `scripts/capture_corpus.py`, run by the owner, opened read-only. The agent reads brickle's source code if it needs the schema, never the database.
- **Captures from the owner's Safari are personal data.** They can hold logged-in pages, account names and paywalled text. They live under `data/corpus/`, are gitignored, and nothing derived from them is committed: tests skip when they're absent, and anything shown from them in chat is short.
- **The owner's Safari:** the capture script opens a window per article and closes it, run by the owner. The agent's own Safari runs (smoke tests, any real-Safari check of extraction) use the public pages or fixtures, in windows the agent opens and closes, as in the first phase.
- **Public captures** of other sites' articles are also not committed (they are other people's text); their generator script and URL list are.

## 5. Behaviour, surfaces and interaction with what exists

### 5.1 What gets read (owner, 2026-11-12)

- **Read:** the headline, the standfirst, the author's name, the date and the section label; the body, with the headings, lists and block quotes inside it; tables.
- **Not read:** image captions and photo credits; "most viewed", related and recommended lists; newsletter sign-ups, subscribe pitches and other calls to action; site boilerplate (navigation, footers, cookie notices, "From Wikipedia, the free encyclopedia"); teasers for other articles.
- **Settled in the design session, by example:** code blocks (the owner hears a code-heavy article read both ways), and every case the owner's rules above don't decide, found as failures on whole articles.
- **No article:** a page with nothing that counts as an article (a product page, a paywall stub with no text) gets a one-line message and no reading. A paywall stub with a few paragraphs is read as far as it goes.

### 5.2 What Kokoro hears

The sentence on the page is what's highlighted; what Kokoro says can differ. Citation brackets such as "[12]" and footnote numbers stuck to words are dropped, and a bare URL is said as its site's name. Numbers, abbreviations and acronyms are left to Kokoro unless the listening session finds one that sounds wrong on a real article.

### 5.3 Pages that misbehave during a reading

- **The page re-renders** (a framework hydrating, images loading): sentences stay as they were at `init`; if the current sentence's nodes have been replaced, the page script finds the same text again and redraws the highlight. Text that appears later, such as an infinite scroll's next article, isn't added.
- **The page navigates without reloading** (a single-page app): the reading ends as "the page went away", as a normal navigation does. A change of only the URL's fragment doesn't count.
- **An overlay covers the text** (a paywall pop-up, a newsletter modal): the reading continues; the highlight may be hidden beneath it.
- **The page raises a dialog** (`alert()`, a "leave this page?" prompt): the reading continues, and keys and the highlight catch up when it's dismissed.

### 5.4 Tabs and windows

- A reading continues when its tab is dragged to another position or another window.
- Whether `do JavaScript` reaches private windows and tabs inside tab groups is checked; where it doesn't, `lector read` says so in one line.

### 5.5 Interactive design sessions

- **The extraction design session** (its own slice): the prototype hybrid, run on the owner's corpus and the public sample; failures shown to the owner as whole articles with what is read marked on them; a code-heavy article played both ways. It ends with the owner's skip rules, the code-block decision, and a `verdict.json` per corpus article. The prototype is kept under `prototypes/`.
- **The listening session** opens the clean-up slice: real corpus sentences played before and after clean-up, and Kokoro's reading of numbers, abbreviations and acronyms judged by ear.

## 6. Testing

Under `uv run pytest`, as in the first phase; nothing touches the owner's Safari or plays sound.

- **Page script, fixtures:** the first phase's fixtures and tests keep passing (the extractor's output on them may change in ways the slice plan names), plus new hand-written fixtures for each structure found: text separated by `<br>` (Paul Graham), a list item holding a sub-list (Dan Luu), a header outside `<article>`, captions in `figure`, a table, a code block, a page with no article.
- **Page script, corpus:** each capture under `data/corpus/` replays offline and is checked against its `verdict.json`, plus invariants 1 and 4 above; skipped when `data/corpus/` is absent. The public set runs the same way.
- **Alignment:** every Readability block found in the live text, in order, and every range's text equal to its block's text, on fixtures and the corpus.
- **Clean-up:** pure unit tests of each rule and of the map back to page text, including that every spoken character maps to a page character inside the sentence.
- **Busy page and tab identity:** the reader against a fake page that answers busy, then answers again; the bridge against a fake `NSAppleScript` whose tabs move between indexes and windows.
- **Real Safari, on request, not a gate:** the smoke script extended to a fixture that exercises the new extractor, a tab moved mid-reading, a single-page-app navigation and a dialog, all in the agent's own window.

## 7. Explicitly deferred, by name — and decided against

- **To the on-page controls phase** (new): the popover with Stop reading, progress, transport, the speed slider and the voice menu (which owns the voice list `--voice` lacks); the word highlight, using this phase's clean-up map and the output-latency correction of `position_s`; follow along; ⌥-click to jump; starting at the selection; saved settings and where "when changes apply" lives; the debug panel, or a `--debug` flag in its place; amending the first phase's invariant 7 so the popover's one host element is allowed; whether read-ahead around a jump target is worth building.
- **To the menu bar phase:** unchanged from the roadmap.
- **To the security review thread:** the page's JavaScript can see `window.__lector` and dispatch synthetic key events (an `isTrusted` check is cheap); the corpus captures are personal data held on disk.
- **To a new roadmap thread, "extraction gaps seen in use":** article text inside iframes and inside shadow DOM (neither is captured or read this phase), interactive features like the New Yorker Q&A, and math-heavy pages where Readability drops paragraphs. Each is picked up if daily use shows it matters.
- **Decided against:** the first phase's extractor as the body extractor (it misses whole platforms); mapping Readability's output by node identity (it breaks on Readability's retry and its new paragraphs); plain `outerHTML` captures (not faithful without the page's CSS); fetching pages with a script for the owner's corpus (it misses logged-in and paywalled pages and doesn't match what Safari shows, design §7); asking the owner to rule on extraction from snippets rather than whole articles.

## 8. Exit criteria

1. Every article in the owner's corpus reads as the owner judged right in the design session (its `verdict.json`), or its failure is named and homed in the roadmap; the corpus tests pass.
2. The public set and the fixtures pass, with the DOM-unchanged and range invariants holding on all of them.
3. In the owner's Safari, a page with no article gets a one-line message, and a code-heavy article reads as the design session decided.
4. Clean-up holds on real corpus sentences in the owner's listening: no citation brackets, footnote numbers or spelled-out URLs are heard.
5. Each misbehaving-page case in §5.3 is walked on a real page: a re-render, a single-page-app navigation, an overlay and a dialog.
6. A tab dragged to a new position and into another window keeps reading; private windows and tab groups behave as §5.4 says.
7. A warm run still makes no network connections (`scripts/check_offline.py`).
8. All six gates are green.

## 9. Open questions deferred to their slices

- **The modules-and-esbuild slice (settled):** `page/` is `extract.ts`, `sentences.ts`, `highlight.ts`, `keys.ts` and the entry `main.ts`, and only `main.ts` touches the page when it loads. `contract.d.ts` stays a global declaration. The bundle is unminified, so the injected source stays readable and keeps esbuild's module comments. The target is `es2024`, matching `tsconfig.json`; a Safari-version target waits until the syntax needs one. A footer supplies the `"ok"` completion value.
- **The corpus-capture slice:** brickle's schema and how the sample is drawn (size, spread across sites, recent versus old); how long to wait for a page to settle; whether the capture windows can open behind the owner's work; the public script's sample and how it avoids paywalls; the replay helper shared by tests and the prototype. *Settled in that slice (2026-11-14):* the sample is as §4.1 says (brickle's library has `item` and `item_saved_date`, and no bookmark has a type to filter on); a page has settled when it is a new document, `complete`, and its text length has been unchanged for 2 s, with 20 s as the limit; the public set is the spike's 80 pages as a committed list, `scripts/public_corpus.json`; the replay helper is `replay` in `scripts/corpus.py`. Whether a capture window opens behind the owner's work is still unknown: the owner didn't see it open on their run, and no test can say.
- **The extraction design session:** the skip rules and how each is expressed (Readability's own options, class and text patterns, position); code blocks; what counts as "no article"; the header finder's rules for standfirst, author, date and section label; the review view itself.
- **The Readability slice:** text normalization for alignment (non-breaking spaces, curly quotes, soft hyphens, zero-width characters); counting text in UTF-16 units throughout (the spike's harness mixed code points and UTF-16 and garbled lines after emoji); Readability's options (`charThreshold`, `maxElemsToParse`); time on very large pages.
- **The header-and-filters slice:** the contract's shape for unplaced sentences; reading tables (row by row, cells joined how).
- **The clean-up slice:** the rule set and the map's representation; where UTF-16 conversion happens.
- **The misbehaving-pages slice:** how a re-render is noticed (a range whose nodes left the document, checked per tick); how a single-page-app navigation is noticed (the URL without its fragment, compared per tick); the dialog timeout and how the bridge applies it.
- **The tabs slice:** the search order and its cost; what private windows and tab groups actually allow.
