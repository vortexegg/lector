# Lector Phase 2 · Slice 3 — Extraction design session: Session Plan

An interactive design session (AGENTS.md). The agent builds a throwaway hybrid extractor and a review view under `prototypes/extraction/`. The owner looks through their own 49 captured articles in their own Safari, with what Lector would read marked on each, and corrects them, failures first. Together they settle the skip rules, the header finder, the "no article" rule and, by ear, the code-block question. Nothing enters the app: Readability arrives in slice 4, and the header finder and skip rules in slice 5, each through the approval gate with this prototype as the plan's reference.

Source of truth for the design is [the spec](../specs/2026-11-12-lector-phase-2-reading-any-article-design.md) §4.1 (extraction steps 1–5), §5.1 (what gets read) and §5.5; the slice's scope is the Slice 3 entry in [the index](2026-11-12-lector-phase2-slices.md).

Branch: `phase2-slice3-extraction`, off `main` at `4fdd911`. (The repo has no remote, so there was nothing to pull.)

## Global constraints

- **Ungated, outside the app.** Everything is under `prototypes/extraction/`, with its own `package.json` and build. It is never built, linted or tested by the real gates, and it touches no gated path (the root `.gitignore` already ignores `node_modules/` and `data/`). The gates still pass at the end of the session, since nothing they cover changes.
- **Article text never leaves `data/`.** Extraction results go to `data/extraction/`, and verdicts to `data/corpus/<id>/verdict.json`. Only code, the README and the rules are committed. Anything quoted in chat from the owner's captures is short.
- **Look, don't touch, the owner's Safari.** The agent never drives it. The owner opens the review view's URL themselves. The server listens on `127.0.0.1` only.
- **Commits.** The agent commits planning docs (this plan, the index, the spec) directly. The prototype is committed at the session's end, and only on the owner's say-so, as for functional code.

## Decisions made before planning

1. **A1, the review view is a local page the owner opens in their own Safari** (owner, 2026-11-17). Each article is shown as the page it was. What Lector reads is tinted: header items in one colour, body in another. Text a skip rule removed is struck through, and hovering over it names the rule. A sidebar lists the articles, failures first. Set aside: a Playwright WebKit window the agent drives (not Safari, and not the owner's to steer), and text outlines like the spike's (fragments are hard to judge; see the *decide on concrete examples* rule).
2. **B2, the review page loads each page's own stylesheets and images** (owner, 2026-11-17), through a `<base>` set to the page's URL, so the article looks as remembered. Extraction runs beforehand, offline in WebKit with every request aborted, exactly as the page tests replay. The capture's hidden and shown marks are `!important`, so a site's stylesheet can't change what is shown. Cost: the review page fetches from those sites, without cookies. That is the prototype only, never the app.
3. **C1, a verdict is the owner's correction of what the prototype reads** (owner, 2026-11-17). The owner clicks a tinted piece to drop it, clicks untinted text to add its line, and can mark the page "not an article". The verdict records, in order, the text that should be read, each piece with its role. Slices 4 and 5 test their output against it. Set aside: a grade with notes only (cheap, but untestable).
4. **Verdict scope** (owner, 2026-11-17). All 49 of the owner's captures get a `verdict.json`. The 80 public captures get the same view, but only their failures are looked at, and they get no verdicts.
5. **Code blocks are decided by ear, three ways** (owner, 2026-11-17). On brickle-12142 (the owner's bookmark with 11 code blocks): code read as written, code skipped silently, and code replaced by a spoken "Code block."
6. **The element-tree capture question is closed: no** (agent, from counts; owner agreed 2026-11-17). Slice 2 left open whether many pages that fail the HTML read-back check would justify capturing an element tree instead. 4 of the owner's 49 captures and 6 of the 80 public ones are marked `differs_at`, and slice 2 found 5 of those 6 public ones still replay the same. Recorded in the spec at close-out.

## The prototype

```text
prototypes/extraction/
  README.md          which slice it served, what it answered, how to run it, prototype vs real
  package.json       @mozilla/readability 0.6.0, esbuild 0.28.2, typescript 7.0.2
  tsconfig.json
  .gitignore         build/
  extract.ts         the hybrid, run on a replayed capture (bundled to build/extract.js)
  review.ts          the article page's marks and clicks (bundled to build/review.js)
  run.py             replays every capture in WebKit, runs the hybrid, writes data/extraction/
  serve.py           the review server on 127.0.0.1
  listen.py          owner-run: an article's sentences read aloud three ways for code
```

**`extract.ts`, the hybrid.** It follows the spec's §4.1 steps:

1. Readability on `document.cloneNode(true)`, with `serializer` returning the element.
2. The page's text as one stream (whitespace collapsed, every text node outside `script`, `style`, `noscript` and `template`), counted in UTF-16 units throughout, which fixes the spike's emoji flaw. Readability's blocks are found in it in order. A block holding nested blocks contributes its own text too (the Dan Luu case).
3. A header finder, first pass. Readability's `title` is located in the stream before the first body block. The standfirst is the text between headline and body. The byline is Readability's `byline` or the page's author link or meta. The date is a `<time>` element or `publishedTime`, located if visible. The section label is a short line just above the headline. Header items not visible on the page are reported as unplaced.
4. Skip rules, each with a name: the first phase's class and id patterns (related, newsletter, subscribe, share, promo…), captions and credits (`figure`, `figcaption`), and calls to action matched by text. The session adds, changes and removes them.
5. "No article": Readability returns nothing, or the body is under a word threshold the session sets.

Its output for each article is: pieces as stream spans `{start, end, role, rule?}` (role is `headline`, `standfirst`, `byline`, `date`, `section` or `body`; `rule` names what skipped it); every visible line of the page as a span (the unit a click adds); the sentences of what is read (`Intl.Segmenter`, as the page script splits them); and the failure signals below. Spans index the text stream, which depends only on the DOM, so the review page finds the same text whatever styles it loads.

**Failure signals**, which rank the sidebar (most flags first):

- no article, or a body under 150 words
- a Readability block not found in the live text (alignment miss)
- headline not found
- read text inside `figure`, `aside`, `nav` or `footer`, or matching a skip rule's pattern but kept
- a large share of visible text read (over 80%: probably reading the whole page) or a small one (under 15%)
- big disagreement with the first phase's `sentences.json`
- `differs_at` set, or one of the four captures with no sentences (brickle-9076, 1832, 1605, 803)
- once verdicts exist: **disagreement with the article's own verdict**, so a later rule change can't silently undo an article already judged.

**`serve.py`, the review view.** It serves three things:

- the index: the sidebar list with flags, each article's counts and verdict state, and the rule hit counts across the corpus
- each article in a frame: the capture's HTML with a `<base>` to its URL, any `<meta>` content-security-policy dropped (it would block the review script), and `review.js` with that article's results inlined
- `POST` of a verdict, written to `data/corpus/<id>/verdict.json`

`review.js` paints the pieces with the CSS Custom Highlight API: a tint per role, and a strike-through for skipped text. It turns a click into a stream offset (`caretRangeFromPoint`), then into the piece or line to toggle. It shows the verdict being built in a panel in a shadow root, with Accept, Not an article and a notes field.

**`verdict.json`:**

```json
{
  "id": "brickle-12142",
  "article": true,
  "read": [
    {"role": "headline", "text": "…"},
    {"role": "byline", "text": "…"},
    {"role": "body", "text": "…"}
  ],
  "notes": "",
  "reviewed_at": "2026-11-17T…Z",
  "prototype": "<commit of prototypes/extraction the verdict was made with>"
}
```

Each `text` is whitespace collapsed, as the stream holds it. `read` is in page order. A page that isn't an article has `"article": false` and an empty `read`.

**`listen.py`** (owner-run, plays sound). It reads an article's sentences through `lector.core`'s engine and player, as `scripts/listen.py` does, in one of three code modes: `--code read`, `--code skip` and `--code announce`.

## What was verified before this plan was written

Every figure below was observed, not derived.

- **The corpus as it stands:** 49 owner captures (4 with `differs_at`, none unsettled) and 80 public (6 with `differs_at`, none unsettled). Counted from every `meta.json`.
- **The code-heavy examples:** brickle-12142 has 11 `<pre>` blocks. Among the public captures, public-67 has 56 and public-73 has 16. Counted in `page.html`.
- **Versions:** `@mozilla/readability` 0.6.0 (still the latest, March 2025), esbuild 0.28.2 and TypeScript 7.0.2 are current on npm and match the app's.
- **The root `.gitignore`** already ignores `node_modules/` and `data/`, so the prototype needs only its own `.gitignore` for `build/`.
- **The gates on `main` at `4fdd911`:** 393 passed, 1 skipped; ruff clean; 64 files formatted; basedpyright 0 errors; tsc clean; Biome 11 files.

**Not yet verified; the first pass checks these before the owner sees anything:** that a page in the review frame loads its stylesheets through `<base>` and still shows only what was marked; that the stream the review page rebuilds has the same length and text as the offline run's, on every capture; that every placed piece's range text equals its piece text (spec invariant 4); and that `caretRangeFromPoint` gives the right offset inside the frame. The agent checks the first three in Playwright's WebKit across all 129 captures. The last is checked by eye in the owner's first look.

---

## Step 1: First pass (agent)

- [x] Build the prototype as above. Run `run.py` over all 129 captures. Record the run time, how many pages had no article, any alignment misses, and the count for each flag.
- [x] Verify the harness before showing it: the four checks above, in WebKit, on every capture. Fix the harness until they hold.
- [x] Report in chat: the counts, the ten most-flagged owner articles by id with their flags (no article text), and the URL to open.

**What the first pass found (2026-11-17):**

- **The run:** all 129 captures in 35 s, 6–102 ms each in WebKit. 14 have no article under the first-pass rule (fewer than 40 body words): 10 of the owner's 49 and 4 public. 45 of the owner's 49 raise at least one flag. The commonest is "the first phase read differently" (29), as expected when the extractor changes.
- **The harness holds:** the review page rebuilds the offline run's text stream exactly on all 129. No range covers anything but its piece's text. With each site's styles loaded, 16 lines on 7 of the owner's pages are hidden that the offline run saw as visible. All 16 are unread navigation and footer items that responsive styles hide at the review window's width (the captures were taken at the owner's window width).
- **For slice 4, alignment:** taking each piece's first occurrence after the last one derails. A short or repeated piece that also occurs further down drags every later piece past its place (549 misses on brickle-10503, 803 on public-69). An order-preserving best fit fixes it: of every piece's occurrences, the in-order, non-overlapping set covering the most text, as a weighted longest increasing subsequence over a Fenwick tree. That leaves misses on 6 pages, 4 of them small. public-69 (348 misses, much of its text repeated in hidden copies) and public-76 (40, its HTML reads back differently) are page oddities.
- **For slice 4, invariant 4:** a `<style>` element inside the article (Wikipedia's citations, on brickle-7309 and brickle-11218) puts its rules in the range's `toString()`, though none of it shows. The sentence text, which skips `style`, then can't equal the range's text. The invariant's check has to leave out `script` and `style` contents too.
- **For slice 4, hidden text:** Readability judges visibility only by inline style and the `hidden` and `aria-hidden` attributes. It returns text the page hides on 33 captures (from 1 word to 2,754 on brickle-7134). The prototype reads only visible text, and counts the rest.
- **The captures predate slice 2's display marks.** 128 of the 129 captures were taken before commit `8fab2dd` added `data-lector-display`: the owner's 48 at 16:00 UTC on 2026-11-17 and the public 80 on 2026-11-14. Only brickle-8188 has them. A replay of the others can hide an element that the page's own `<style>` hides and a later sheet showed. Every replay test passed with these captures, so the first phase's extractor reads the same either way. Whether to retake them is a question for the owner.
- **Retaken before any verdicts (2026-11-18).** Verdicts bind to a capture's text, so both sets were retaken first; the old captures are kept in `data/corpus-before-display/`. The public 80 were recaptured in WebKit (80 taken, 0 failed), and the owner recaptured the same 49 bookmarks in Safari. All 129 now carry the display marks. On the new captures: no article on 9 owner pages (was 10) and 4 public; misses on 2 owner and 3 public pages; the review page rebuilds every stream; and no visible line is hidden by a site's styles (was 16 lines on 7 owner pages). 47 of the 49 owner articles raise a flag.
- **The panel sits over the list.** At the owner's first look it covered the article; it now goes into a slot in the list page (same origin), so the whole article stays in view. The tooltip stays in the article.

## Step 2: First look (owner, with the agent)

- [x] The owner starts the server (`cd prototypes/extraction && ../../.venv/bin/python -I serve.py`) and opens `http://127.0.0.1:8765` in Safari.
- [x] The agent lists in chat every step of the first look and what the owner should see: the sidebar, a tinted article, hovering over a struck piece, a click that drops a piece, a click that adds a line.
- [x] Fix whatever the harness gets wrong before judging anything (prototypes/README.md: harness bugs masquerade as findings).

## Step 3: Rules, failures first (owner and agent, iterating)

- [ ] The owner works down the flagged articles and says what's wrong in their own words. The agent turns each into a named rule (or a header-finder change), reruns, and reports which articles changed, so a rule's reach is seen before it's kept.
- [ ] Settle the "no article" rule on the pages flagged as having none or too little.
- [ ] Settle the header finder's rules for standfirst, byline, date and section label.
- [ ] The owner batches notes as they like. The agent holds its reply until they say they're done.

### What step 3 has settled so far (2026-11-18)

Each came from the owner's report on a page, checked against the capture, then rerun on all 129 to see its reach.

- **The review view.** The panel sits over the list. The list keeps page-number order (a rerun no longer reshuffles it), with a filter box and `#<id>` links. The panel links to the live original.
- **Subscriber gate (brickle-11236, owner chose G1).** A page is no article, with the reason "behind a subscriber gate", when a shown element whose class names a gate (`subscriber-gated`, `paywall`, `regwall`, `metered`, `locked`, `premium`) renders under a quarter of the text it holds and holds back at least 100 words. Fires on 11236 only. No capture declares schema.org's `isAccessibleForFree`, and gate words anywhere in a page hit 42 pages, so neither is the signal.
- **Call to action, narrowed.** Its class pattern no longer matches `subscriber` or a bare `paywall`, which some sites put on the article's own paragraphs (brickle-4006 went from no article to 19,135 words; brickle-6157 from 112 to 743; public-15 from 50 to 1,090). It still matches `subscribe` and `paywall-overlay` and its kin.
- **Standfirst by class.** `dek` matches when no letter follows, so `ContentHeaderDek` counts (brickle-4006, public-10).
- **Byline and date above the headline.** When they aren't found between the headline and the body, the four lines above the headline are searched (brickle-6157, 3469, public-75). They are read after the header, not before the headline.
- **Continued body.** Later visible containers with the tag and class of the one holding most of the read pieces are read too, when their paragraphs of 12 or more words hold 40 or more words between them, text isn't repeated, and they aren't in comments, related links, navigation or anything named footer. A first version without the prose guard added junk on 9 of 14 pages (product cards, tags, footers). Now: brickle-6157 743→2,025 and brickle-4437 2,385→3,858 words, public-02 and public-03 more of a news story; public-47 (kottke.org) still gains junk, recorded as a public failure.
- **Section label.** Not a line in a site menu or table of contents (navigation with more than 15 links, or named as contents); breadcrumbs and small section navs stay. Dropped: 4437 "What is Online Abuse", 11218 and 7309 "References", 12309 "More", 7507 "Support".
- **Contents (owner chose T1).** A piece inside a table of contents (four or more links, at least 80% jumping within the page, and nearly all its text link text) is skipped as "contents": public-64's side menu, public-70's "In this article". Readability already drops the in-article one on brickle-4437 and the others seen.
- **Print-edition footer (owner chose P1).** "Published in the print edition of…" after a New Yorker article stays unread; Readability leaves the `<footer>` out.
- **Block pages.** A page of 150 visible words or fewer, titled "Just a moment…", "Attention required", "Access denied" or just a host name, or saying "enable JavaScript", "disable any ad blocker", "verify you are human" or "checking your browser", is no article: "a bot check or block page, not the article". It caught all four bot-check captures of the owner's set (kept in `data/corpus-bot-check/`), brickle-991, and the Times captcha pages public-34, 35 and 79.
- **Bot-check retakes (owner chose B1).** The owner passed ScienceDirect's and MIT Press's checks in their own Safari and allowed Reuters and the Times in their ad blocker; brickle-12291, 13394, 804 and 9076 were recaptured as the real pages. Reuters and the Times then showed the owner a paywall.
- **A wall over the article (G1 extended).** Besides a gate that withholds text, a page is no article when a shown element named as a wall (`paywall`, `gateway`, `regwall`, `subscriber-wall`, `metered-wall`), not a paragraph or list item, holds 200 words or fewer that say the reader can't go on ("continue reading", "already a subscriber", "log in or create", "subscribe to read", "without logging in"). The covered text is still in the page, so the withheld test can't see it. Fires on Reuters (804, which read 1,887 hidden-behind-the-wall words), the Times (9076), and the Washington Post (8358, public-36). A first version matching any mention of subscribing also fired on a 6157 paragraph (that site names its paragraphs `paywall`) and WIRED's sale banner (public-14).
- **Capture gap, for the next slice that touches `scripts/capture_corpus.py`:** two retakes of brickle-991 (14:37 and 19:52 UTC on 2026-11-18) each saved `about:blank` (365 bytes, no title) as a capture instead of failing. `capture_one` already refuses Safari's error page; it should refuse a capture still at `about:blank` too. Cause not found: brickle-991 and brickle-12291 are two bookmarks of the same ScienceDirect URL, and 12291 captured fine at 14:29; the owner had the URL open in another tab after passing the bot check. Next time, log the capture window's URL after each `set URL` and after the settle wait.
- **brickle-991 is a duplicate (owner chose D1).** It bookmarks the same article as brickle-12291, so it gets no verdict and the owner's set to judge is 48. Its blank capture is removed. Lesson: check a failing capture's URL against the rest of the sample before asking for a retake.
- **References (owner chose R1).** A reference list isn't read: everything from a heading "References", "Bibliography", "Works cited", "Literature cited" or "Reference list" (a real heading, or a paragraph that is all bold text, counted as the lowest level) up to the next heading of the same or a higher level, and anything inside an element named as one (`references`, `bibliography`, `reflist`, `ref-list`, `citation-list`). Readability had kept each reference's number, authors and title but dropped its journal and year, so the owner saw each reference half read (brickle-12291). Skips lists on 10 pages (brickle-4332 about 1,000 words, 7507 about 900, 6318 about 480 of its 736); "Acknowledgements" and "Biographies" after a list are still read. "Notes" and "Footnotes" are left alone until one is judged.
- **Publication-details blocks stay unread (owner chose M1).** A journal's volume, issue and date block (brickle-12291) or a book's publisher, DOI, ISBN and date block (brickle-13394) is catalogue data; the prototype already leaves it unread, date included. A book's landing page (13394) reads its blurb; its chapter links go to other pages and stay unread.
- **List pages aren't detected (owner chose K1).** A Goodreads shelf (brickle-10503), a job board (1212), a forum thread (2339, where Readability keeps only the last post) and search results (866) are not articles, and their verdicts will say so, but the prototype still reads what Readability finds: no metadata marks them reliably, and the owner doesn't want such pages blocked outright. Slice 5 decides the message (and whether it offers to read anyway). The owner then ruled ten more pages not articles by title (seven store, product and landing pages, a site's home page, a conference home page and a 404 page). The agent wrote the 18 "not an article" verdicts the owner had ruled in chat through `serve.save_verdict`, each noting that; the prototype disagrees with 13 of them, all undetected non-articles, recorded in slice 5 as expected.
- **Steps 3 and 5 merge for the remaining articles.** The owner corrects each in the panel and saves its verdict in one pass, and raises in chat only what looks like a pattern; a later rule change shows as a disagreement badge. Forum threads went to the roadmap's extraction gaps.
- **Section labels aren't read (owner chose S1).** The finder still finds them, so a label isn't taken for the headline, but each is skipped by the rule "section label". The owner dropped "A Reporter at Large" in the first panel verdict (brickle-4006), then looked at six pages with real labels (column names such as "The Joy of Why" and plain sections such as "Politics") before deciding. Five labels the finder got wrong ("Re-use permissions", "Toggle Menu", "Advertisement", a photo credit, a user name) go unread with the rest, so the finder needs no tightening for reading's sake.
- **Harness finding, not a rule:** Safari paints no custom highlight on text a flex or grid box holds directly (WebKit bug 307455); recorded in AGENTS.md and the roadmap, homed in the on-page controls phase.
- **Comments are skipped everywhere (owner, 2026-11-19).** Not just comment threads Readability already drops: a comment section after any article stays unread.
- **Review-page fixes after the first full pass (2026-11-19).** The review page unlocks a page's scroll lock (`overflow` on `html` and `body`) and lets clicks through any fixed layer covering half the window or more, leaving its dimming visible: brickle-8631 kept the Washington Post's registration-wall backdrop and couldn't be scrolled or clicked. It also re-enables `disabled` buttons, which a site enables from the script the capture removed, so brickle-14274's "Share" can be dropped.
- **Text under a wall is read (owner chose W1, 2026-11-19).** When the whole article is in the page and only a box covers it, Lector reads it, so the wall rule above now fires only over a teaser: fewer than 300 body words (brickle-8358 66, 9076 3, public-36 121). Reuters (brickle-804, 1,887 words) is read and its verdict is redone in the panel; the Washington Post's brickle-8631, whose sign-in box appears after a delay, is read whether or not the box is up yet. The withheld test (brickle-11236) is unchanged, since there the text isn't sent.
- **Headings Readability drops are read (R-a).** Readability throws away an article's own headings in three ways seen: any element whose class says "header" (Substack's `header-anchor-post`, 92 on brickle-14127), a heading boxed with a link (Wikipedia's "[edit]", brickle-11218), and a first heading it takes for a repeat of the title (the gist brickle-12142, whose `<h1>` differs from its description). A visible heading inside the element holding every read piece is read as body when no more than 3 unread words lie between it and the next read piece (other such headings aside), unless it is mostly link text, is the page's first visible `<h1>`, or repeats the title. The word gap keeps out embedded post cards ("Aaron · Apr 28 · Read full story") and related-article lists; the first-`<h1>` guard keeps public-65's title from being read twice. Reach: 14 pages, among them public-51, public-76 (chapter titles), public-48 (numbered steps), and public-77, where a restored "References" heading lets the references rule skip 17 entries. "See also" (11218, 7309) and "Author" (601) are now read and fall to the back-matter rule. The owner had marked brickle-14127's first 29 headings and stopped; the agent added the other 63 to that verdict, and "Ingredients" and "Instructions" to brickle-9440's, as the owner asked.
- **Review page: a pop-up over the article is hidden (with W1).** A fixed layer covering half the window or more is now hidden when it holds none of the read text (Reuters' paywall on brickle-804, WaPo's backdrop on 8631, and elsewhere only pop-ups, backdrops, menus and banners), and only made click-through when it holds the article. The check runs again on `load`, since the review script runs before the site's style sheets apply and a layer isn't fixed until they do. brickle-804's old "not an article" verdict, superseded by W1, is set aside, so the panel opens on the prototype's reading.
- **Sections after the article aren't read (R-b); author bios are (owner chose A2).** The references rule became a section rule: from a heading up to the next heading of the same or a higher level, or the end of the element around the heading (its nearest ancestor holding 20 characters more than the heading, so Wikipedia's "[edit]" doesn't end it), whichever comes first. A heading is an h1 to h6, a paragraph of bold text, or a piece that is one of the names below and opens its block (brickle-601's plain "Endnotes" paragraph, 13759's italic "Article Citation:" in a box at the top of the article; not 14127's "See also:" label inside a list item). The kinds: references, now with "Endnotes" (601's 29 notes); back matter (acknowledgements, funding, ethics declarations, competing interests, additional information, rights and permissions, about this article, publisher's note, citation, cite this article); related links ("Related content", "See also", "Further reading"), which end where prose starts again so 1130's unlabelled bio after them is read; comments ("Comments", "N comments", "Responses"), skipped everywhere as the owner ruled. An author section ("Author", "About the author", "Biographies", "Author information") is read when at least 60% of its words are prose, at least 12 words with a sentence ending, and skipped when it isn't (Nature's names and addresses on 4332 and public-75). The owner ruled bios read, noting that another listener might not want them, so whether to read them is recorded in the roadmap as a possible setting; the agent added the bios to the verdicts of 601, 1130, 6318 and 13759. Two first versions were too broad: "Discussion" took public-75's own Discussion section for comments, and "Biography" took Wikipedia's section of that name (11218). "Data availability" stays read, as the owner kept it on 4332.
- **Not reproduced, left (brickle-5418):** the article's last paragraph ("To change this, you can enter a battle and then…") is read as body but Safari tints none of it, while every paragraph above it tints. In Playwright's WebKit it's an ordinary block `<p>` (opacity 1, no mask, the topmost element at its own position) inside a grid box inside a flex `<article>`, the same nesting as the paragraphs that tint. Nothing is lost: the verdict counts it as read. If another page shows it, compare that paragraph's computed style with a tinted sibling's in Safari's Web Inspector (`content-visibility`, `contain`, `text-wrap`, `display` on every ancestor), and check whether a scroll or click makes it paint.
- **Acknowledgements are read (owner chose AK1, 2026-11-19).** The owner's verdicts had split: kept on brickle-3987 and 14127, dropped on 4332. The back-matter rule no longer names them. Reach: exactly those three pages and public-75. The agent added them back to 4332's verdict.
- **Each rule is judged by how surely its text is the article (owner, 2026-11-19).** Is the text solidly article content, possibly article content, or solidly page structure or metadata about the article? Acknowledgements and author bios are both of the middle kind, and both are read. Every rule, the ones already settled and any to come, is checked against this test.
- **A page that isn't an article but holds text worth hearing is read (owner, 2026-11-19).** The owner marked what to read on brickle-9594 (a book's store page) and 9693 (a conference home page): "even though they aren't articles, they contain meaningful bodies of text that a user might want to listen to with lector. That's the real goal here." So the "no article" question is whether a page holds a body of text worth hearing, not whether it is an article. The agent updated both verdicts' notes. What still differs on them is ordinary rule work: ratings, product details and the publisher's blurb on 9594; the headline "AoIR 2025 |", the date and the document links on 9693.
- **brickle-7309's restored headings** "Previous ages" and "Technology" were added to its verdict on the owner's say-so, as on 11218.
- **Captions stay skipped (owner chose CAP2, 2026-11-19).** A listener can't see the picture a caption describes, and Lector isn't an accessibility tool yet (the roadmap records that reading captions with alt text would belong to one). Photo credits are skipped as information about the picture.
- **Journal statements stay skipped (owner chose JS2, 2026-11-19).** Funding, author contributions, competing interests and the corresponding author are declarations a journal requires about how the paper was made, nearer information about the article than acknowledgements are. Checked against the article-content test, the other skip rules are all page structure or information about the article (related links, sign-up prompts, share buttons, tables of contents, menus and footers, section labels, reference lists, publication details, journal fine print, author lists of names and addresses) and stay as they are. Comments aren't the article or page structure but other people's writing, and stay skipped as ruled. The article's opening (headline, standfirst, byline, date) is read though the byline and date are information about it, since it tells the listener what they're about to hear.
- **Bylines (R-c).** Four ways the byline was missed, each fixed:
  - **A byline box with buttons in it.** BBC's box holds the date, "Share", "Save" and the name, and the first line in it won (brickle-14274). A line now counts as surely a byline when it starts "By", when it or its parent is named as an author, or when it is mostly Readability's byline. A line inside a box named that way only counts when no line is surely one. A control's label ("Share", "Save", "Follow…") never counts. Buttons aren't excluded outright, since ScienceDirect makes the author's name a button (12291).
  - **"By" and the name in elements of their own** ("by" and "Brandy Tabor, CVT, VTS (ECC)" on 3987, "By" and "Editor" on 601). The byline is now the outermost author-named element around the line, up to four levels, that holds no date, control or more than 160 characters. WordPress's `posted-by` now counts as author-named. The byline starts before the line only to take in a "By", so arXiv's hidden "Authors:" stays out (3469). Its text is the shown lines joined with spaces, since such elements often have no space between them ("ByEditor"). The same box brings in the writer's job ("Tom Gerken Technology reporter").
  - **Readability keeps only the end of the line** ("on July 28, 2026 •" from "By SERRC on July 28, 2026 •", 13759). The body's first line is examined whole when its first piece starts partway through it. A piece the header items already cover isn't read again, and a joining "on" is trimmed off the byline.
  - **A byline after the article.** Readability took 3886's closing "By Chloé Lula" as its byline, and the prototype then took the standfirst that names her for the byline. Readability's byline now has to be at least half a line's text to make that line a byline. When no byline is found near the headline, a line reading Readability's byline (with or without "By") is read where it stands, so 3886's is read at the end, as the owner marked it.
  - **Reach:** those five owner pages and eight public ones, all of them a full byline where there was a bare "By", a name without its "By", or the standfirst (public-51). public-22 now also reads "Co-published with The Washington Post", which sits in the same author box. The owner's marks on the five pages were the same words in the same places, split or under another role, so the agent joined them in the verdicts and noted it in each.
- **Headlines (R-d).** Two ways the headline was read from the metadata instead of the page, and one way the standfirst was missed:
  - **A title quoting a name the page doesn't** ("…play 'Persona 3 Portable'" against the page's "…play Persona 3 Portable", brickle-5418). Matching a title now ignores quote marks.
  - **Readability starts its body with the page's own header.** On 4253 it kept "Fake Friends" above the headline and dropped the `<h1>` as a repeat of the title, so the headline sat after the body's first piece, where nothing looked. The title is now looked for among Readability's first four pieces and among the lines between the body's start and its first piece of prose (20 words or more). The header's byline and date are looked for up to that prose too, skipping lines a kept piece holds whole, which finds 4253's "Annie Rauwerda" between its standfirst and date. Pieces kept before the headline are examined like those after it, so public-14's date above its headline isn't read twice.
  - **A short subtitle.** A sentence of 3 to 40 words on the line right after the headline is a standfirst ("Dive into the supernatural thriller.", five words, on 5418; public-18, 20 and 37 too).
  - **Reach:** 4253 and 5418, and public-06, 07, 14, 16, 18, 20, 37, 46, 62 and 69. These public pages read their headline in place, gain a standfirst or a fuller byline, or both. public-46 (kottke) now takes the post's whole first line as its headline, no worse than the cut-off title it read before. Two non-article pages pick up noise: 10503 reads a bare "by" and 12309 takes a coupon line as its standfirst. The owner's marks on 4253 and 5418 were the same words in the same places (the headline read twice on both), so the agent joined them in the verdicts.
- **Short lines above the headline stay read unless the section-label finder catches them (owner, 2026-11-21).** On the 97 pages with a placed headline, three article pages read a short line directly above it that the finder misses, since it has no link and no label-like class: "Fake Friends" (brickle-4253, Input, hashed class names), "Too slow" (public-16, Ars Technica's `upper-deck`) and "How to Do It" (public-20, Slate's column name). The owner first ruled "Fake Friends" a section label, then, shown the finder's rule and the other two lines, chose to leave all three read. A wider finder (any short line directly above the headline that isn't a sentence, date or byline) was tried and not kept.
- **Breadcrumbs aren't read (owner chose BC1, 2026-11-21).** A piece inside an element whose class, id or `aria-label` names a breadcrumb, or marked as schema.org's `BreadcrumbList`, is skipped as "breadcrumbs". Reach: one line, Goodreads' "Shelves > Social Epistemology >" (brickle-10503, not an article); the corpus's other breadcrumbs were already unread (Readability drops them, or they sit in a `<nav>`).
- **The byline and headline rules, put to the owner (2026-11-22).** Kept as recorded above, with two rulings. **BW2:** a byline found away from the header is read where it stands only when its line says "By" (3886's "By Chloé Lula"), and only inside the article (among the read text or up to three lines after it), so a related article's card isn't taken for it. Otherwise Readability's byline is read with the header, as The Conversation's bare author names (public-28, public-29) and Google's (public-70) now are. **CP1:** ProPublica's "Co-published with The Washington Post" stays in its byline. A wider header window (15 lines after the headline when no paragraph follows it) was tried and not kept: it read a related post's date on kottke (public-46).
- **Process (owner, 2026-11-21).** A ruling on one element isn't a ruling on a rule. When acting on it would change a rule, the agent brings the rule, its reach and the options first (now in AGENTS.md). The byline and headline rules above were kept before the owner saw their reach, so they go back to the owner as decisions.

## Step 4: Code blocks, by ear (owner)

- [ ] The owner runs `listen.py brickle-12142` three times (`--code read`, `--code skip`, `--code announce`). The agent puts each command in chat with what they'll hear.
- [ ] The owner decides. The prototype adopts the decision, so verdicts reflect it.

## Step 5: Verdicts (owner)

- [ ] The owner accepts or corrects each of their 49 articles. The sidebar counts verdicts done, and the disagreement flag shows any article a later rule change moves.
- [ ] The owner looks at the public set's flagged failures. Anything that changes a rule is rerun against the verdicts already given.

## Step 6: Close out (agent, then owner)

- [ ] Write the prototype's README: the slice it served, the questions it answered, how to run it, and what to consult at plan time (the alignment, the rules as code, the verdict format), versus what is throwaway (the server and the review page).
- [ ] Write the rules into the spec (§5.1, §9 "the extraction design session", §4.1 steps 3–5) and the index's Result note: the skip rules and how each is expressed, the code-block decision, the "no article" rule, the header finder's rules, the verdict format, and the closed element-tree question. Record anything decided not to handle, each with its home (slice 4, slice 5, or the roadmap's "extraction gaps seen in use").
- [ ] Check every owner capture has a `verdict.json` and that the prototype agrees with all of them.
- [ ] Run the gates (nothing they cover should have changed).
- [ ] Commit (owner): the prototype, `Add the extraction design session's prototype: the hybrid extractor, a review view and a listening script`.
- [ ] Merge (owner): `git checkout main && git merge phase2-slice3-extraction`.

## Done when

The owner has reviewed the flagged failures and heard brickle-12142 read three ways; the skip rules, the code-block decision, the "no article" rule and the header finder's rules are in the index's Result note and the spec; all 49 owner captures have a `verdict.json` the prototype agrees with; the prototype and its README are committed; the gates pass unchanged.

## Self-review

- **Index coverage:** the index asks for the hybrid (Readability aligned to live text, a header finder, skip rules) in Steps 1 and 3; a review view, failures first, in Steps 1 and 2; a code-heavy article heard both ways in Step 4 (three ways, by decision 5); `verdict.json` per corpus article in Step 5; the prototype kept in Step 6. The question slice 2 handed over (the element tree) is decision 6.
- **The spec's open questions for the session (§9):** the skip rules and how each is expressed; code blocks; "no article"; the header finder; the review view. Each has a step.
- **Left for later slices, by name:** text normalization for alignment (non-breaking spaces, curly quotes, soft hyphens) is slice 4's. The prototype normalizes only whitespace, and any miss it causes shows as an alignment-miss flag, noted for slice 4. Whether `sentences.json` is retaken is slice 4's. Tables (row by row, cells joined how) and the contract's shape for unplaced sentences are slice 5's. The prototype reads a table's cells in order, and shows unplaced header items in the panel, so the owner can judge them.
- **Risk:** reviewing 49 whole articles is the slice's main cost. Ranking failures first and one-click Accept keep it down. The session can span several sittings, since verdicts persist on disk.
