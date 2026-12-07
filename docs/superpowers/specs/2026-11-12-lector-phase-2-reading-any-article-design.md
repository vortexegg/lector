# Lector Phase 2 — Reading any article

Status: design agreed 2026-11-12 (brainstormed through `start-phase`); what gets read settled in the extraction design session, 2026-11-22; the "no article" checks dropped so that any page is read, 2026-11-24; what Kokoro hears settled in the listening session, 2026-11-29, and built, 2026-12-01; slice index at [../plans/2026-11-12-lector-phase2-slices.md](../plans/2026-11-12-lector-phase2-slices.md).

Companion documents: [roadmap](../../roadmap.md); [the product design](2026-11-07-lector-design.md), whose §7 and §8.1 pinned this phase's question (which extractor, judged on the owner's bookmarks); [the first phase's spec](2026-11-07-lector-phase-1-read-the-front-tab-design.md), which built the page script, the page–app contract, the bridge and the tick this phase changes, and whose invariants still hold; [AGENTS.md](../../../AGENTS.md); and the spike behind this spec, [prototypes/extraction-spike](../../../prototypes/extraction-spike/README.md).

## 1. Purpose and scope

The first phase reads one article well. This phase makes `lector read` read the article on any page the owner is likely to open. It reads any other page as well, as far as what it finds allows, and says so in one line only when it finds nothing to read. It is about **what gets read**, not how the reading is controlled: the popover, the word highlight, follow along, ⌥-click, starting at a selection, saved settings and the debug panel moved to the on-page controls phase (see §3 and §7).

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
- **The extraction design session (slice 3, 2026-11-17 to 22).** The owner judged their 48 captured bookmarks as whole pages in their own Safari, with what the prototype reads tinted on each. The prototype is Readability aligned to the live text, plus a header finder and named skip rules. Each rule was measured on all 128 captures (the owner's 48 and the public 80) before it was kept. The outcome is §5.1. All 48 have a `verdict.json`. The prototype agrees with 35. The other 13 are named: 11 pages that aren't articles and aren't detected, an Internet Archive book (brickle-7134) the owner kept as saved, and an Amazon page pinned in the roadmap. Slice 2's open question is closed: capturing an element tree isn't worth it, since 4 of the owner's captures and 6 public ones fail the HTML read-back check, and 5 of those 6 still replay the same.
- **Research: Safari's scripting dictionary has no tab id.** Safari 27.2's `Safari.sdef` gives a tab only `source`, `URL`, `index`, `text`, `visible` and `name`. Tab identity has to rest on the reading's token, which the bridge already checks on every call.

## 4. Data model and contracts

No database and no settings file in this phase (saved settings are the on-page controls phase's). The corpus is files under the gitignored `data/`.

### 4.1 What changes, and which slice introduces it

**The page script's layout** (the modules-and-esbuild slice). `page/` becomes modules with one entry, bundled by esbuild into the same `src/lector/safari/page_script.js` the bridge loads today, as one IIFE whose completion value is still `"ok"`. `npm run build` runs esbuild; `npm run check` runs `tsc --noEmit`; `hatch_build.py` and uv's `cache-keys` keep working as they do. Behaviour doesn't change in that slice, and the existing page and contract tests pass unchanged.

**Extraction inside the page script** (the Readability slice, then the header-and-filters slice). The seam stays where the first phase put it: extraction produces blocks of live text nodes, and everything after it (sentences, ranges, the highlight) works on blocks. What changes is how blocks are found:

1. Readability runs on `document.cloneNode(true)`, with `serializer` returning the article element. Before it runs, each element of the clone is numbered (`data-lector-origin`, its index among the page's elements), so a block can be traced back to its live element. Only the clone carries the number.
2. The live page's text is walked once into a stream with whitespace collapsed, remembering the text node and offset behind each character. Each of Readability's leaf blocks is placed in the *visible* text by an order-preserving best fit, not by first occurrence. Of every block's occurrences, the fit takes the in-order, non-overlapping set that covers the most text, as a weighted longest increasing subsequence. Taking each block's first occurrence after the last one let a short or repeated block drag every later one past its place (549 misses on one Goodreads page). Each match is kept as a span of the stream, so the later steps can compare and merge them, and becomes a block of live text nodes once the body is settled. A block holding nested blocks contributes its own text as well. A block still unplaced is looked for in the hidden text between its placed neighbours; found there, it is placed but not read, and it bounds its neighbours, so a cut block either side of it isn't recovered across it. Readability returns hidden text on 33 captures, since it judges visibility only by inline style and attributes. A block still unplaced because Readability cut something out of it is read as the whole of its live element. Readability deletes any element whose class says "comment", which took Wikipedia's pronunciation out of an opening paragraph. That holds only when the element holds no other block, is visible, lies between its neighbours, shows the block's words in order and holds no math. Two more steps finish the body:
   - When Readability's choice holds no prose and the page's description shows on the page, the description is read where it shows instead. Readability doesn't score a `<blockquote>`, so it took arXiv's metadata table over the abstract.
   - Headings Readability drops are read, and so are later containers that continue the body (see §5.1).
3. The skip rules remove what the owner doesn't want read (§5.1). Each is named, so a test or a flag can say which rule skipped a block. A rule judges the live elements from a piece up to the element holding the whole body, so a class on the article itself never skips all of it.
4. The header finder then looks, among what the rules left, for Readability's `title`, and the standfirst, author, date and section label, in the live page's lines near the top of the article (rules in §5.1). It runs after the rules because it works on the pieces that are read. A header item the page doesn't show isn't read. The items are put in reading order: a byline or date above the headline after it.
5. When nothing is left to read, `init` answers with no sentences, which `lector read` already turns into a one-line message. That is when Readability returns nothing, or the skip rules leave nothing (§5.1). No page is refused for what kind of page it is.

**Unplaced sentences** (shape settled in the header-and-skip-rules slice; no producer since the header-and-page-structure slice). `PageSentence` has an optional `unplaced: true`, in `page/contract.d.ts` and checked by `parse_init`, for a sentence read with nothing on the page to highlight. The page script answers none, because it reads nothing only the page's metadata holds (§5.1, *Nothing is read from metadata*); the field stays as a seam for a later source of text with no place on the page. The Python side checks the flag and doesn't carry it into the session's `Sentence`: only the page acts on it, and `tick` with `cur` on an unplaced sentence empties the highlight. A sentence's `p` is its block's paragraph, which isn't its block: the lines of one header item, and the cells of one table row, share one.

**The corpus** (the corpus-capture slice):

- `scripts/capture_corpus.py`, run by the owner: reads a sample of bookmarks from the brickle database (read-only), opens each in one Safari window, waits for the page to settle, injects the capture code, and saves the `marked` capture. The window is opened once and never closed by the script (scripts that closed a Safari window of their own have closed the owner's other windows; the cause is the tabs slice's to find), so the owner closes it. The sample is 50 bookmarks taken from each year saved in turn, at most two from a site, with a fixed seed; banished bookmarks and PDFs are left out. A bookmark Safari can't load, which it answers with its own error page, is a named failure and isn't saved.
- A second script captures public pages (the spike's 80-article sample, regenerated) in Playwright's WebKit, so a repeatable public set exists that the agent can run on.
- `data/corpus/<id>/` holds `page.html` (the capture), `sentences.json` (what the first phase's page script read on the live page; since the Readability slice no test compares a replay with it, because the extractor it records is replaced) and `meta.json` (`id`, `source`, `requested`, the URL it ended up at, `title`, `captured_at`, `settled`, and `differs_at`: where the HTML read back first differs from the page, or null); the design session adds `verdict.json`, the owner's judgement of what should be read. All of `data/` stays gitignored.
- Page tests replay captures offline in WebKit with every request aborted and skip when `data/corpus/` is absent. One checks that the page is unchanged after `init` and that each sentence's range shows exactly its text; another checks that each capture the owner judged an article reads every `body` item of its verdict, in order, matched by words (`tests/page/test_corpus_verdicts.py`; brickle-7134, whose verdict the owner kept as saved, is a strict expected failure). A replay's layout fetches the page's web fonts and lazy images, so no test checks that a replay made no requests.

**What the page says about a sentence's text** (the clean-up slice). A placed `PageSentence` may carry two more optional fields, each present only when there are some, as offsets in `t` in UTF-16 units: `marks`, the `[start, end)` of each footnote marker (a superscript, a link to a note, or a box named for one, holding short text such as "5", "[12]" or "1,2"), and `breaks`, where two of the page's boxes meet with nothing between them in its text ("40" and "trees" in boxes of their own). Only the page can tell these; a text-only pattern found 135 of 171 real footnotes and matched 165 sentences that hold none ("int4", "arm64", "Exp.1"). `parse_init` checks them (in order, inside the sentence, on character boundaries) and converts them to character offsets, which is where UTF-16 conversion happens; the session's `Sentence` carries them (`marks`, `breaks`, default none), so the clean-up sees offsets and never HTML, and a later PDF reader could supply superscripts the same way. The page script also keeps a citation WebKit's segmenter cuts inside its brackets ("chemistry.[" and "2] She") with the sentence it follows.

**What Kokoro hears** (the clean-up slice, built): `lector.core.spoken.spoken(sentence)` turns a sentence into `Spoken(text, source)`, the text Kokoro is given and, for each of its characters, the `[start, end)` of the page text it stands for: its own character, the whole of what a rule replaced (less what the two share at either end), or an empty span where a pause was put in. The contract's `t` stays exactly as on the page (invariant 3); `host.read` gives the engine `spoken(s).text`, and the engine's cache stays keyed by `Rendition`. Each rule is a pattern and a replacement on a draft that keeps every character's span, run in a fixed order (§5.2). The on-page controls phase's word highlight maps Kokoro's token offsets through `source`, then converts the character offsets back to UTF-16 for the page. A domain's run-together words are split with Kokoro's own pronunciation dictionaries (misaki's gold and silver lists), so there is no new dependency.

**A busy page** (the misbehaving-pages slice). When the page can't answer because a dialog is up, the bridge stops waiting after a short timeout and the tick goes on without the page's commands that time; the player, the engine and the session keep moving, and the highlight catches up when the page answers again. The reader's `Page` protocol gains a way to say "busy" alongside `GONE`; the timeout and the exact shape are that slice's.

**Tab identity** (the tabs slice). When the tab the bridge addresses has gone, or holds another reading's token, the bridge looks for its token in the other tabs of the window, then in every window, and if it finds it, addresses that tab from then on. Only when no tab holds the token has the page gone.

### 4.2 Invariants

The first phase's invariants 1–8 (its spec §4.2) all still hold. This phase could plausibly break these, so it states them:

1. **The live page is never changed.** Readability, the capture and anything else that rewrites a document get a clone. The DOM-unchanged test from the first phase still passes on every fixture, and it also runs against replayed corpus captures.
2. **The sentence list is fixed for a reading.** Ranges may be re-found when the page replaces nodes, but the sentences, their order and their paragraph numbers never change after `init`, so the session's indexes stay valid.
3. **A sentence's text in the contract is the page's text, with whitespace collapsed.** Clean-up changes only what Kokoro is given, never `t`.
4. **Every placed sentence's range covers its text.** A range's `toString()`, whitespace collapsed and leaving out the contents of `script`, `style`, `noscript` and `template` (a `<style>` inside Wikipedia's article shows in a range's text), equals the sentence's text, whatever the extractor did.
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
- **Settled in the design session, by example:** code blocks (the owner hears a code-heavy article read both ways), and every case the owner's rules above don't decide, found as failures on whole articles. The outcome is below; the prototype ([prototypes/extraction](../../../prototypes/extraction/README.md)) holds the rules as code, and the session plan records each one's reach and the page that made it necessary.
- **Nothing to read:** a page where nothing is found gets a one-line message and no reading. Any other page is read as far as it goes, a paywall stub or a product page included (owner, 2026-11-24; see *Any page is read* below).

**The test behind every rule** (owner, 2026-11-19). Is the text solidly the article, possibly the article, or solidly page structure or information about the article? The middle kind is read: author bios and acknowledgements. The article's opening (headline, standfirst, byline, date) is read too, though the byline and date are information about it, because it tells the listener what they're about to hear. Comments aren't the article or page structure but other people's writing, and are skipped. And the real goal is a body of text worth hearing, not an article as such. A store or conference page that holds one is read (brickle-9594, 9693).

**What is read, as settled (2026-11-17 to 22):**

- **Code is read as written.** The owner heard brickle-12142 with code read, skipped and announced as "Code block.", and chose read.
- **Headings Readability drops are read as body.** Readability drops them in three ways: an element whose class says "header", a heading boxed with a link (Wikipedia's "[edit]"), and a first heading it takes for a repeat of the title. Such a heading is read when it lies inside the element holding every read block and no more than 3 unread words come between it and the next read block. It isn't read when it is mostly link text, is the page's first visible `<h1>`, or repeats the title.
- **A body split over several containers is read whole.** Later visible containers with the tag and class of the one holding most read blocks are read too. That requires paragraphs of 12 or more words holding 40 or more words between them, no repeated text, and no comments, related links, navigation or footer.
- **The headline** is a line matching Readability's `title` just above the body, or among Readability's first four blocks, or among the lines up to the body's first prose. A match ignores quote marks. Failing those it is the nearest `<h1>` above the body, or the body's first block when that is an `<h1>`: a page whose title names only the site ("AoIR 2025 |"). Failing all of these, the page is read without a headline. Paul Graham's essays show their title only as an image.
- **The standfirst** is a block named like one (`dek`, `standfirst`, `subtitle`, `summary` and so on), or a sentence of 3 to 40 words on the line right after the headline.
- **The byline** is the line most surely an author's, ranked in this order:
  - a line that starts "By", is named as an author, or is mostly Readability's byline;
  - then a line inside a box named for the author;
  - never a control's label ("Share", "Follow").

  It is the whole author box, up to four levels and 160 characters with no date or control, joined with spaces. It takes in a "By" that sits in an element of its own. When no byline is found near the headline, a "By" line inside the article is read where it stands. Otherwise no byline is read.
- **The date** is a `<time>` element on a header line, or else a date-shaped run of text on one (a day may be a range, "15–18 October 2025"). A line that is one unbroken word ending in a file extension holds no date: a gist's file name, "2026-03-11_notes.md", starts with one by chance (owner, 2026-11-28). When none is found, no date is read. When the byline and date aren't found between the headline and the body, they are looked for in the four lines above the headline, and read after it.
- **A header item over several lines with nothing between them in the page's text** (a byline's "By" and the name in boxes of their own, or a name and the writer's job: brickle-601, brickle-14274, public-03) is read a line to a sentence, in one paragraph, so the words either side of the break aren't read as one ("ByEditor"). A sentence's text is the page's text, so a space can't be added. The body isn't split this way: it would split drop caps ("T he walls").
- **Tables are read a row to a paragraph and a cell to a sentence** (owner, 2026-11-24): the cells of one row share a paragraph, so ⌥↓ moves a row. Blocks share a paragraph only when they are in different cells of one row, since an essay laid out in one table cell (Paul Graham's) keeps its paragraphs apart.
- **A section label** is found (a short line above the headline, in a link or named like a kicker) so it isn't taken for the headline, but it **isn't read**. Slice 6b widened this: see below.
- **Text under a wall is read** when the whole article is in the page and only a box covers it.

**Header and page structure, as settled in slice 6b (owner, 2026-12-04; where this conflicts with a bullet above, this wins).** Judged on whole pages, the owner's 48 and the public set, in `prototypes/header`:

- **Nothing is read from metadata.** A headline, byline, author or date that only the metadata holds is never read, not even without a highlight. A metadata value is a clue for finding the line the page shows, and that line is read where it stands. A page that shows no headline is read without one; the unplaced items of §4.1 stand for nothing the listener hears.
- **The author on the page.** A line near the headline that holds a name from the metadata's byline, isn't sentence-like (at most a quarter of its words in lower case, no closing full stop), and isn't in a footer, aside, navigation, form, comment or the site's logo or title, is a byline, as strongly as a line that starts "By". Two or three capitals (an avatar's initials) and a bare "Authors" label are never a byline. A later line that is a person's name in an author-named element is a second author, read too. The header zone runs to the last of the body's first four pieces when none of them is prose. Not done: an author box or bio after the article.
- **The section label** is any line right above the headline of at most five words and 40 characters with no closing stop, no date and not in a menu, whether or not it is in a link or named like a kicker. It isn't read. It costs the owner's brickle-4253 "Fake Friends", which was read before.
- **A pop-up is skipped** (rule **pop-up**): text in a box fixed to the window or stuck to an edge, below the element that holds the body, so a body that is itself in such a box is still read. It costs 7 words the owner kept in a sticky downloads list (public-68).
- **Known gaps**, each with its home, are in the roadmap's *Known gaps in page extraction* entry.

**What is skipped**, each by a named rule:

- **caption:** text in `figure` or `figcaption`, or named as a caption or credit. A listener can't see the picture, and Lector isn't an accessibility tool yet (CAP2).
- **related:** blocks named as related, recommended, most read or read next.
- **infobox:** a table named as an infobox, Wikipedia's facts box. Tables only, because ModDB names its description box that way.
- **call to action:** blocks named for newsletters, subscribing, sign-ups, promos, donations or membership. Not `subscriber` or a bare `paywall`, which sites put on the article's own paragraphs. Also short text that opens like a call to action ("Subscribe", "Sign up", "Support us"…), and a paragraph under 200 characters whose link opens that way ("Want the best of VICE News…? Sign up here.").
- **share:** share and social blocks.
- **contents:** a table of contents (four or more links, at least 80% of them jumping within the page, nearly all its text link text).
- **breadcrumbs:** named or marked as schema.org's `BreadcrumbList`.
- **boilerplate:** `nav`, `footer`, `aside` and their roles, and "From Wikipedia, the free encyclopedia".
- **section label**, as above.
- **Sections after the article**, from a heading to the next heading of the same or a higher level, or the end of the element around the heading. A heading here is an h1 to h6, a paragraph of bold text, or one of these names opening its block. The kinds:
  - **references:** "References", "Bibliography", "Works cited", "Endnotes" and their kin. Also anything inside an element named as a reference list, judged by a heading's class but not its id, since its id is made from its own words ("Partial_bibliography").
  - **back matter:** a journal's funding, ethics, competing interests, author contributions, rights, "about this article", citation and "cite this article" (JS2). Acknowledgements and "Data availability" are read (AK1).
  - **related links:** "See also", "Further reading", "Related content". These end where prose starts again.
  - **comments:** "Comments", "N comments", "Responses". Skipped everywhere.
  - **author sections:** "About the author" and the like. Skipped only when under 60% of their words are prose, so names and addresses are skipped and bios are read (A2).
- **Publication details** (a journal's volume and issue block, a book's ISBN block) stay unread; Readability leaves them out.

**Any page is read** (owner, 2026-11-24). Lector can be started on any page. Judging whether a page is an article served the design session's tuning, so that articles read well; it isn't a reason to refuse or warn about a page. A page that isn't an article is read as Readability finds it, and may read less well until a later phase tunes it. `init` answers with no sentences only when nothing is found: Readability returns nothing (the three bot-check pages in the public set), or the skip rules leave nothing.

The design session's four "no article" checks are dropped: a bot check or block page, a subscriber gate that withholds text, a wall over a teaser of under 300 body words, and a body under 40 words. Of the 128 captures they caught 10. The three bot checks read nothing anyway, since Readability finds no article there. The other seven now read what they show: a gated page's teaser or standfirst (brickle-11236, 8358, 9076 and public-36), a 404 page's "The page you are looking for does not exist." (brickle-1605), a product blurb (brickle-8188) and the New Yorker's standfirst (public-11). List pages, search results, forums, and store and landing pages aren't detected either (K1), and are read as found. Their verdicts, "not an article" with nothing read, aren't checked by the verdict test.

### 5.2 What Kokoro hears

The sentence on the page is what's highlighted; what Kokoro says can differ. The rules were settled by ear in the listening session (owner, 2026-11-29; [prototypes/clean-up](../../../prototypes/clean-up/README.md)), on real corpus sentences in three rounds, the later ones heard with the text around each sentence. Kokoro's own reading (misaki, its text front end) already says years, decades, thousands, money, percentages, "U.S.", "Dr.", "et al.", "&" and "±" well, and splits "4European" and "BrodieFounder" into words by itself. The rules fix what it doesn't:

- **Dropped:**
  - a footnote marker: a superscript, a link to a note, or a box named for one, holding short text such as "5", "[12]" or "1,2". Kokoro says "serious.1,2" as "serious twelve" now.
  - a citation bracket in the text ("[12]", "[3–5]", "[citation needed]", "[a]"); a bracketed year isn't one.
  - a "~" before a number, without a word in its place ("roughly" is a word the author didn't write), and a space where it sits between a word and a number ("Cargo~3 min"). Kokoro says "tilde" now.
  - a comparison sign that the words just before it already say ("more than >5 minutes").
  - a link's "(opens a new tab)" note ("(opens in a new window)" and the like): pages keep it in text no one sees, and the owner ruled it isn't read (2026-12-01), though the macOS screen reader reads it. A link's own title without brackets is read as written. The general fix, leaving visually hidden text unread, is pinned in the roadmap's extraction gaps.
- **Said as people say them:**
  - **A web address** in full, without "https" or "www", with "dot" and "slash": "forge dot ed3d dot net slash ed3dnet slash snippets…". Kokoro spells it out letter by letter now. Read-aloud apps that handle addresses at all offer skipping them as a setting (Speechify, NaturalReader, Audeus), screen readers such as VoiceOver read them in full, and GOV.UK and spoken convention drop the scheme and say "dot" and "slash"; the owner chose the whole address.
  - **A site name or an email address** with "dot" and "at", the run-together words in each part split where a dictionary finds them ("skills you need dot com"), and the subdomain kept ("forum dot defcon dot org").
  - **A pause where two boxes meet** with no space between them in the page's text ("list 1 of 4European", "Ryan BrodieFounder", "85%Employees"), except after punctuation and in a drop cap ("S|everal").
  - **Times:** "5:00" as "five o'clock", "9:05" as "nine oh five", "9:00 AM" as "nine AM". Kokoro says "five zero zero" now.
  - **Ranges:** "1-3" and "15–18" as "1 to 3", not inside a date such as "2026-11-12".
  - **Multipliers:** an x or × between numbers or after one as "times" ("12x faster", "1.12×"), "1 time" for 1. Kokoro says "1.12×" as "one twelve times" now.
  - **"e.g." and "i.e."** as "for example" and "that is".
  - **Names joined with underscores** as words, an all-caps part in lower case ("CLAUDE_CONFIG_DIR" as "claude config dir").
  - **"#1"** as "number 1".
  - **Comparison signs** in words: ">" "greater than", "<" "less than", ">=" and "≥" "greater than or equal to", "<=" and "≤" "less than or equal to". Kokoro says nothing for ">" and "<" now, and a sign stuck to a number breaks the number (">11,900" as "eleven, nine hundred").
  - **K, M, B and tn** after a number as thousand, million, billion and trillion, money and ranges included ("$100K", "$16-40M", "870m shares", "27B", "$4tn"), with "/yr" as "a year". A resolution such as "4K" keeps its letter. Kokoro says "$5.2M" as "five dollars and two cents M" now.
  - **Roman numerals** as numbers: II and III anywhere, and IV to XXXIX after a capitalised word ("Final Fantasy XIV", "Bureau IV"). A name's numeral is an ordinal ("Richard the Third"). "VI" is read as six even where a page uses it as an acronym (brickle-4332's Violation Index), as VoiceOver does there.
- **Left as Kokoro says them:** acronyms, other abbreviations, other numbers and symbols, and **table cells, read without their column headings**: heard as whole tables after the text before them, the headings only added words.

**Code gets the same rules** (owner, 2026-11-29, a fourth round on ten code sentences): "read as written" decided that code is read rather than skipped, and the rules make it read as people say it ("pg typeof", "claude config dir", "i greater than 0"). They change 85 of the corpus's 205 code sentences, on 9 pages. Two prose rules misfire there and were heard and kept: a letter citation drops an array index ("localsplus[i]"), and a numbered listing gets a pause after each line number. So the page needn't tell the Python side which sentences are code.

**Refinements found while building it** (each is what the heard rule was for): no pause beside punctuation on either side, so a link followed by the page's own comma isn't paused twice; tidying only where something was dropped, so a page's own ". . ." stays; an underscored name before a full stop is said as words ("…was pg_clickhouse."), and a blank of underscores stays; "2.1x" is "2.1 times"; a name's numeral is an ordinal by a list of 24 names (Richard, Henry, Leo, Pius…), and a number after any other capitalised word.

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

- **Page script, fixtures:** the first phase's fixtures and tests keep passing (the extractor's output on them may change in ways the slice plan names), plus new hand-written fixtures for each structure found: text separated by `<br>` (Paul Graham), a list item holding a sub-list (Dan Luu), a header outside `<article>`, captions in `figure`, a table, a code block, a page with nothing to read.
- **Page script, corpus:** each capture under `data/corpus/` replays offline and is checked against its `verdict.json`, plus invariants 1 and 4 above; skipped when `data/corpus/` is absent. The public set runs the same way.
- **Alignment:** every Readability block found in the live text, in order, and every range's text equal to its block's text, on fixtures and the corpus.
- **Clean-up:** pure unit tests of each rule and of the map back to page text, including that every spoken character maps to a page character inside the sentence.
- **Busy page and tab identity:** the reader against a fake page that answers busy, then answers again; the bridge against a fake `NSAppleScript` whose tabs move between indexes and windows.
- **Real Safari, on request, not a gate:** the smoke script extended to a fixture that exercises the new extractor, a tab moved mid-reading, a single-page-app navigation and a dialog, all in the agent's own window.

## 7. Explicitly deferred, by name — and decided against

- **To the on-page controls phase** (new): the popover with Stop reading, progress, transport, the speed slider and the voice menu (which owns the voice list `--voice` lacks); the word highlight, using this phase's clean-up map and the output-latency correction of `position_s`; follow along; ⌥-click to jump; starting at the selection; saved settings and where "when changes apply" lives; the debug panel, or a `--debug` flag in its place; amending the first phase's invariant 7 so the popover's one host element is allowed; whether read-ahead around a jump target is worth building.
- **To the menu bar phase:** unchanged from the roadmap.
- **To the security review thread:** the page's JavaScript can see `window.__lector` and dispatch synthetic key events (an `isTrusted` check is cheap); the corpus captures are personal data held on disk.
- **To a new roadmap thread, "extraction gaps seen in use":** article text inside iframes and inside shadow DOM (neither is captured or read this phase), interactive features like the New Yorker Q&A, and math-heavy pages where Readability drops paragraphs. Each is picked up if daily use shows it matters. The design session added:
  - forum threads (Readability keeps only the last post);
  - store pages (ratings, product details and text behind a collapsed "Read more" box);
  - kottke.org's site blurbs read as body;
  - WIRED's sign-up wall, which isn't detected;
  - photo stories, which read little with captions skipped;
  - math. A paragraph Readability cut that holds math isn't recovered, since MathJax's hidden screen-reader copy would read every formula twice.
- **To the roadmap, as a possible setting:** whether author bios are read. The owner reads them and noted another listener might not.
- **From the design session to the Readability slice (done):** the range check (invariant 4) leaves out `script`, `style`, `noscript` and `template` contents. `sentences.json` isn't retaken and nothing compares with it; the capture scripts still write it, and stopping that is homed below.
- **To the clean-up slice:** a footnote marker (`<sup>`) joins the sentence it follows ("…a single crate.1 The second filled nine."), because Readability keeps `<sup>` and the sentence text is the page's. It happens on 38 of the corpus's 16,380 sentences, on 4 pages. *Settled in the clean-up slice (2026-12-01):* the marker is not spoken (§4.1); a sentence the segmenter doesn't split there stays one sentence, and a citation it cuts inside its brackets stays with its sentence.
- **Done in the header-and-page-structure slice:** stop recording `sentences.json`, which nothing reads now, and drop it from `Capture`, `save` and `load` and the tests that list it.
- **From the design session to slice 5 (done):** tables are read a row to a paragraph (§5.1). The message for a page that isn't an article is settled: there is none, and the page is read (§5.1, *Any page is read*).
- **To the clean-up slice, from slice 5:** whether a table cell is read after its column heading ("Component: CLAUDE_CONFIG_DIR…"), which changes what Kokoro hears and not the page's text (T3); and the body's own run-together words, where a block's text meets the next with nothing between them in the page's text ("list 1 of 4European diplomats" on public-07, "14xClaude" on public-66, "Ryan BrodieFounder" on public-45), as the prototype read them and the verdicts judged. *Settled in the listening session (2026-11-29):* a table cell is read without its heading, and a pause goes where two boxes meet (§5.2).
- **To the roadmap's clean-up gaps, from the listening session:** "14C" (carbon-14), whose number Kokoro drops (2 sentences, on public-75); a dollar sign Kokoro carries to a later number in a made-up sentence ("$1.5 billion, 5%" as "five dollars percent"), which no corpus sentence does.
- **Done in the header-and-page-structure slice:** refuse a capture still at `about:blank`, as one retake saved twice.
- **Decided against:** the first phase's extractor as the body extractor (it misses whole platforms); mapping Readability's output by node identity (it breaks on Readability's retry and its new paragraphs); plain `outerHTML` captures (not faithful without the page's CSS); fetching pages with a script for the owner's corpus (it misses logged-in and paywalled pages and doesn't match what Safari shows, design §7); asking the owner to rule on extraction from snippets rather than whole articles.

## 8. Exit criteria

1. Every article in the owner's corpus reads as the owner judged right in the design session (its `verdict.json`), or its failure is named and homed in the roadmap; the corpus tests pass.
2. The public set and the fixtures pass, with the DOM-unchanged and range invariants holding on all of them, and each public page the owner judged in the header and page-structure slice (6b) reads as judged.
3. In the owner's Safari, a page with nothing to read gets a one-line message, and a code-heavy article reads as the design session decided.
4. Clean-up holds on real corpus sentences in the owner's listening: no citation brackets, footnote numbers or spelled-out URLs are heard.
5. Each misbehaving-page case in §5.3 is walked on a real page: a re-render, a single-page-app navigation, an overlay and a dialog.
6. A tab dragged to a new position and into another window keeps reading; private windows and tab groups behave as §5.4 says.
7. A warm run still makes no network connections (`scripts/check_offline.py`).
8. All six gates are green.

## 9. Open questions deferred to their slices

- **The modules-and-esbuild slice (settled):** `page/` is `extract.ts`, `sentences.ts`, `highlight.ts`, `keys.ts` and the entry `main.ts`, and only `main.ts` touches the page when it loads. `contract.d.ts` stays a global declaration. The bundle is unminified, so the injected source stays readable and keeps esbuild's module comments. The target is `es2024`, matching `tsconfig.json`; a Safari-version target waits until the syntax needs one. A footer supplies the `"ok"` completion value.
- **The corpus-capture slice:** brickle's schema and how the sample is drawn (size, spread across sites, recent versus old); how long to wait for a page to settle; whether the capture windows can open behind the owner's work; the public script's sample and how it avoids paywalls; the replay helper shared by tests and the prototype. *Settled in that slice (2026-11-14):* the sample is as §4.1 says (brickle's library has `item` and `item_saved_date`, and no bookmark has a type to filter on); a page has settled when it is a new document, `complete`, and its text length has been unchanged for 2 s, with 20 s as the limit; the public set is the spike's 80 pages as a committed list, `scripts/public_corpus.json`; the replay helper is `replay` in `scripts/corpus.py`. Whether a capture window opens behind the owner's work is still unknown: the owner didn't see it open on their run, and no test can say.
- **The extraction design session (settled 2026-11-22):** the skip rules and how each is expressed (Readability's own options, class and text patterns, position); code blocks; what counts as "no article"; the header finder's rules for standfirst, author, date and section label; the review view itself. *Settled:* every rule is a class or text pattern or a position, never a Readability option, and each is named. They are listed in §5.1, with the test behind them. Code is read as written. "No article" was a bot check, a gate, a wall over a teaser, or a body under 40 words; slice 5 dropped those checks (owner, 2026-11-24), so any page is read and only a page where nothing is found gets the message. Pages that aren't articles aren't detected. The header finder's rules are in §5.1 too. The review view was a local page in the owner's Safari, over the capture with its site's style sheets, and it stays in the prototype. A verdict is `{id, article, read: [{role, text, at?}], notes, reviewed_at, prototype}`, with `read` in reading order and each text whitespace collapsed (the prototype's README). Capturing an element tree was considered and not adopted (§3).
- **The Readability slice (settled 2026-11-24):** text normalization for alignment (non-breaking spaces, curly quotes, soft hyphens, zero-width characters); counting text in UTF-16 units throughout (the spike's harness mixed code points and UTF-16 and garbled lines after emoji); Readability's options (`charThreshold`, `maxElemsToParse`); time on very large pages. *Settled:* the only normalization is collapsing whitespace, which both sides of the alignment get. Every index counts UTF-16 units, as JavaScript strings do, and a test with an emoji sentence pins it. Readability runs with its default options. On the corpus, `init` took 12 ms at the median, 26 ms at the 90th percentile and 93 ms at most; the bundle is about 105 KB. A Readability exception isn't caught in the page script.
- **The header-and-skip-rules slice (settled 2026-11-25):** the contract's shape for unplaced sentences is an optional `unplaced: true`, checked on the Python side and not carried into the session (§4.1). Tables are read a row to a paragraph and a cell to a sentence; the cells aren't joined, since a sentence's text is the page's. `init` took 19 ms at the median, 41 ms at the 90th percentile and 120 ms at most on the corpus (up from 12, 26 and 93 with the body alone), and the bundle is about 133 KB.
- **The clean-up slice (settled 2026-12-01):** the rule set is §5.2, by ear. The map is `Spoken.source`, a span of page text for each spoken character (§4.1). UTF-16 conversion happens at the contract, on the way in; the word highlight converts back. The page tells the app its footnote markers and box boundaries as optional offsets on each sentence. Code gets the same rules, so the page needn't say which sentences are code. A domain's words are split with misaki's dictionaries (a frequency-based `symspellpy` split is the fallback, in the roadmap's clean-up gaps). A name's Roman numeral is an ordinal by a list of names. Measured: the whole corpus (15,058 sentences) takes 1.3 s to clean, dictionaries included; `init` takes 19 ms at the median, 45 ms at the 90th percentile and 112 ms at most with the marks, and the bundle is about 136 KB.
- **The misbehaving-pages slice:** how a re-render is noticed (a range whose nodes left the document, checked per tick); how a single-page-app navigation is noticed (the URL without its fragment, compared per tick); the dialog timeout and how the bridge applies it.
- **The tabs slice:** the search order and its cost; what private windows and tab groups actually allow.
