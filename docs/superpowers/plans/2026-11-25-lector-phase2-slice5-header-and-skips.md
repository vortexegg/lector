# Lector Phase 2 · Slice 5 — Header and skip rules: Implementation Plan

Lector stops reading what the owner decided it shouldn't, and starts reading what sits around the body: named rules skip captions, related links, calls to action and the rest, and sections after the article such as references and comments; the header finder adds the headline, standfirst, byline and date, reading from the page's metadata, with nothing highlighted, what the page doesn't show. A table is read a row to a paragraph. Any page is read: there is no "no article" rule, and only a page where nothing is found gets the message. What Kokoro hears (citation brackets, footnote numbers) is slice 6's.

Source of truth for the design is [the spec](../specs/2026-11-12-lector-phase-2-reading-any-article-design.md) §4.1 steps 3–5, §5.1 and §9; the slice's scope is the Slice 5 entry in [the index](2026-11-12-lector-phase2-slices.md). The mechanism is the design session's prototype, [prototypes/extraction](../../../prototypes/extraction/README.md) (`RULES`, `skipSections`, `findLines`, `findHeader` and `readOrder`), ported for behaviour rather than structure.

Branch: `phase2-slice5-header-and-skips`, off `main` at `8dbe692`; the spec, index and roadmap amendments for decision 1 are its first commit, `3620aa5`.

## Global constraints

- **Files touched, and only these:** `page/pieces.ts`, `page/skip.ts` and `page/header.ts` (new); `page/extract.ts`, `page/main.ts`, `page/sentences.ts`, `page/contract.d.ts`; `src/lector/safari/contract.py`, `src/lector/cli.py`; `tests/page/test_page_script.py`, `tests/page/test_corpus_replay.py`, `tests/page/test_corpus_verdicts.py`, `tests/page/test_capture.py`, `tests/safari/test_contract.py`, `tests/test_corpus.py`, `tests/test_cli.py`, `tests/contract/init-answer.json`, `tests/page/fixtures/article.html`; six new fixtures (`skipped.html`, `sections.html`, `header.html`, `header-above.html`, `table.html`, `file-view.html`). Then the agent's docs: this plan, the spec, the slice index, the roadmap, `AGENTS.md`.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in the order each task lists them (tests first). A file changed in several places is one whole-file Write, checked with `cmp` against the scratch-verified copy first; the plan shows its hunks as a diff, which `git apply` takes, so the scratch copy can be rebuilt from this plan alone.
- **The smoke script runs only when the owner says so at that moment** (the window-closing fault, slice 8).

## Decisions made before planning

1. **Any page is read** (owner, 2026-11-24, B1 and R1). Lector can be started on any page; whether a page is an article served the design session's tuning, not refusing or warning. No detector is added for list pages, search results, forums or store pages, and the design session's four "no article" checks (a bot check, a subscriber gate, a wall over a teaser, a body under 40 words) are dropped. Of the 128 captures they caught 10: the three bot checks read nothing anyway, since Readability finds no article there, and the other seven now read what they show. `init` answers no sentences only when nothing is found, and `lector read` then says "Nothing to read on this page." (Task 7). The spec, the index and the roadmap were amended in `3620aa5`. Verdicts that say "not an article" stay unchecked by the verdict test, as before.
2. **One slice** (owner, 2026-11-24, A), not split into skip rules and header.
3. **A table is read a row to a paragraph and a cell to a sentence** (owner, 2026-11-24, T1). It sounds as the prototype did (a sentence's pause after each cell, as heard on [brickle-12142](http://127.0.0.1:8765/#brickle-12142)), and ⌥↓ moves a row. **Found in scratch:** joining every block of a row's cells broke Paul Graham's essays, which sit in one layout cell with their paragraphs split by `<br>`; so blocks share a paragraph only when they are in *different* cells of one row. Reading a cell after its column heading ("Component: CLAUDE_CONFIG_DIR") changes what Kokoro hears, not the page's text, so it goes to slice 6's listening session (T3).
4. **An unplaced sentence says so in the contract** (agent; spec §9's question). `PageSentence` gains an optional `unplaced: true`. The Python side checks it and doesn't carry it into the session's `Sentence`: only the page acts on it, by highlighting nothing. The flag earns its place in the contract because a reader of `init`'s answer needs it: the replay test can't otherwise tell a sentence with nothing to highlight from a broken range (it failed on 31 captures without it, each on a headline, byline or date read from the metadata).
5. **A header item over several lines with nothing between them is read a line to a sentence, in one paragraph** (agent, found in scratch). Three bylines run lines together in the page's text: [brickle-601](http://127.0.0.1:8765/#brickle-601)'s "By" and "Editor", [brickle-14274](http://127.0.0.1:8765/#brickle-14274)'s "Tom Gerken" and "Technology reporter", [public-03](http://127.0.0.1:8765/#public-03)'s "By", "Sami Mokbel" and "Senior football correspondent". Read as the page's text they would sound as "ByEditor"; the prototype joined lines with a space, which a sentence's text can't hold (invariant 3). Applied to the body as well, the same rule split drop caps ("T he walls", "H alifax", "W hatever" on [public-01](http://127.0.0.1:8765/#public-01), [24](http://127.0.0.1:8765/#public-24) and [25](http://127.0.0.1:8765/#public-25)), so it stays with the header. The body's own run-together words ("list 1 of 4European diplomats" on [public-07](http://127.0.0.1:8765/#public-07), "14xClaude" on [public-66](http://127.0.0.1:8765/#public-66), "Ryan BrodieFounder" on [public-45](http://127.0.0.1:8765/#public-45)) are as the prototype read them and the verdicts judged; they go to slice 6's listening session, since what Kokoro hears is its question.
6. **The prototype's rules are ported as they ended**, constants and all, with one change of structure: the rules (`skip.ts`) and the header finder (`header.ts`) are modules of their own, and the text tests they share with `extract.ts` move to `pieces.ts`.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `3620aa5` and run there, task by task in plan order, each task's tests run red before its code. Each **Expected:** line was observed in that copy. The copy lacks this plan file, which `ruff format --check` counts, so the real tree's "files already formatted" is the scratch figure plus one: the figures below already include it.

Specifically checked, rather than assumed:

- **The port reads what the prototype read.** On all 128 captures, the port's reading was compared word for word with the prototype's (`data/extraction/`): identical on all but [public-47](https://kottke.org/26/11/0049965-could-a-modern-chess-engi) (slice 4's decision 6, " · gift link" hidden) once decision 5 was in; before it, the three bylines differed.
- **Every verdict:** the owner's 32 article verdicts are read exactly, word for word, by 30; [brickle-7134](http://127.0.0.1:8765/#brickle-7134) (kept as saved) and [brickle-9594](http://127.0.0.1:8765/#brickle-9594) (a store page, pinned in the roadmap) are the strict expected failures. Run against Task 2's code, before the header, the same test fails on 29 of the 30.
- **Each skip rule guards its case.** With one rule switched off at a time, the skip-rules fixture reads exactly that rule's text and nothing else new; with the sections step off, the sections fixture reads every section. Each fixture case sits inside what Readability returns: several first tries didn't (Readability drops the names "related", "social" and "breadcrumbs", `<aside>`, and a contents box with few words), so the fixture uses names it keeps.
- **The replay invariants hold on all 128 captures**: the page left as it was, each placed sentence's range showing exactly its text, each unplaced one highlighting nothing.
- **What the dropped "no article" checks would have caught** (decision 1): [brickle-11236](http://127.0.0.1:8765/#brickle-11236), [8358](http://127.0.0.1:8765/#brickle-8358), [9076](http://127.0.0.1:8765/#brickle-9076) and [public-36](http://127.0.0.1:8765/#public-36) read their teasers, [brickle-1605](http://127.0.0.1:8765/#brickle-1605) its "404 The page you are looking for does not exist.", [brickle-8188](http://127.0.0.1:8765/#brickle-8188) a product blurb and [public-11](http://127.0.0.1:8765/#public-11) its standfirst; the three bot checks read nothing.
- **Timing and size:** `init` takes 19 ms per page at the median, 41 ms at the 90th percentile, 120 ms at most ([brickle-9594](http://127.0.0.1:8765/#brickle-9594)) in WebKit, up from 12, 26 and 93; the bundle is 133 KB, up from 105.
- **The audio-device test** (`test_plays_silence_through_the_default_output_device`) failed on every run from Task 3 on, and failed the same way in the untouched real tree on `phase2-slice5-header-and-skips` at the same time: the machine's output device, as slice 4's plan saw once. The counts below are with it passing; if it fails at approval time, the count is one fewer passed and one failed, and the Mac's output device at that moment is worth noting.

## Review focus

The inputs this slice's tests don't exercise that are most likely to bite in use:

1. **A page with no description whose first paragraph is under 400 characters.** Readability's excerpt is then that paragraph, and the standfirst rule takes a block matching the excerpt, so the first paragraph is read as the standfirst and a byline or date from the metadata comes after it, not straight after the headline. This is the prototype's rule as the owner judged it on whole pages; the fixtures carry a description so they test the rest.
2. **A date or byline laid out directly in a flex box** reads but isn't highlighted in Safari (WebKit bug 307455; AGENTS.md's stack note). Header items are where it shows; the on-page controls phase owns the fallback.
3. **A byline Readability takes from the page's metadata can be junk:** [brickle-1286](http://127.0.0.1:8765/#brickle-1286) reads "(c) Copyright skillsyouneed.com 2011-2026" as its byline. The prototype read it too and the verdict has it.
4. **A layout table with cells side by side:** the last block of one cell and the first of the next share a paragraph, which only changes what ⌥↓ skips.
5. **A real Safari page, not a replay**, for the header finder's lines, which come from the computed `display` of each element: the owner's walk in Task 8 is the check.

---

## Task 0: Pre-flight: is the Mac's audio output the cause of the failing test?

`test_plays_silence_through_the_default_output_device` failed on every scratch run from Task 3 on, and on the untouched real tree on this branch (nothing of this slice applied), after passing at the start of the session. It plays two silent words through the default output device and fails when the device never asks for the audio within 5 seconds, so the suspect is the device, not the code. Several pytest runs in scratch also sat for minutes before pytest started, which fits a stalled audio subsystem. This task confirms that before any code is applied, so the one failing gate is known and named, not a surprise. It changes no files.

- [x] **Step 1: Confirm the failure on the branch as it stands**

Run: `uv run pytest tests/core/test_player.py -q`
Expected: if the device is the cause, `1 failed, 13 passed` with `the device never asked for the audio`; if it now passes, `14 passed`, and the later counts below hold as written.

- [x] **Step 2: Look at the device the test uses** (each command asks first; all are read-only)

Run: `uv run python -c "import sounddevice as sd; print(sd.query_devices(kind='output')); print(sd.default.device)"`
Expected: the default output device by name. Note which it is (built-in speakers, a display, AirPods, a USB or Bluetooth device) and whether it is the one the owner expects.

Run: `pmset -g assertions | grep -i -E "PreventUserIdleSystemSleep|coreaudiod|audio"`
Expected: no `coreaudiod` assertion held by a stream left open by an earlier run (AGENTS.md's stack note: an open stream holds one until it closes). If one is held, name the process that holds it.

- [x] **Step 3: Try the owner's fix, if one shows** (owner)

The owner picks the default output device in System Settings → Sound (or unplugs or reconnects a Bluetooth or USB device), then Step 1 runs again.
Expected: `14 passed`. If the test still fails with a device that plays sound, the cause isn't the device, and the failure is a finding to bring to the owner before Task 1.

- [x] **Step 4: Record the outcome** (agent)

**Outcome (2026-11-25):** Step 1 gave `14 passed in 0.50s`, so the failure had cleared and Steps 2 and 3 weren't needed (so the device was the cause, as suspected, though which device or state was never looked at). The plan's expected counts assume the test passes (449 passed in the last task). If it still fails, note here which device was the default and what Step 2 showed, and read every task's pytest line as one fewer passed and `1 failed`, the failing test being this one and no other. Nothing is committed.

## Task 1: The named skip rules

What Readability keeps that the owner decided isn't read is skipped by named rules: captions and credits, related links, infobox tables, calls to action (by name, by text, and by a sign-up link in a short paragraph), share boxes, tables of contents, breadcrumbs, and boilerplate (navigation, footers, asides, Wikipedia's tagline). A rule judges the elements from a piece up to the one holding the whole body, so a class on the article itself never skips all of it. A page whose text the rules all remove answers no sentences.

- [x] **Step 1: Write the failing tests.** `tests/page/fixtures/skipped.html`: one article holding a case for each rule, each named the way the real pages that needed the rule named it, since Readability drops some names itself ("related", "social", "breadcrumbs", an `<aside>`) (new):

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
  </head>
  <body>
    <main>
      <article>
        <ol itemscope itemtype="https://schema.org/BreadcrumbList">
          <li><a href="/">Home</a></li>
          <li><a href="/science">Science</a></li>
        </ol>
        <p>From Wikipedia, the free encyclopedia</p>
        <p>The orchard on the hill was planted in 1961 by a farmer who wanted apples that would
          keep through the winter, and most of his trees are still standing today.</p>
        <figure><img alt="" src="data:,"><figcaption>An apple tree in bloom.</figcaption></figure>
        <p class="photo-credit">Photograph by Ada Park for the orchard trust.</p>
        <p>Nobody pruned the trees for thirty years, so the branches grew long and tangled, and
          the crop got smaller every autumn until the trust took the orchard over.</p>
        <div class="recommended-reading"><p>How the pears came back to the valley wall.</p></div>
        <table class="infobox"><tr><th>Planted</th><td>In the spring of 1961</td></tr></table>
        <p>The first winter's work was cutting out the dead wood, which filled three trailers and
          took a team of volunteers most of February to finish.</p>
        <div class="newsletter-promo"><p>The orchard letter comes out every Friday morning.</p></div>
        <p>Subscribe for full access to every essay we publish.</p>
        <p>Want more stories like this one? <a href="/join">Sign up here.</a></p>
        <div class="share-tools"><p>Post this essay to your friends.</p></div>
        <ul>
          <li><a href="#soil">Why the soil was tired</a></li>
          <li><a href="#trees">Which trees were saved</a></li>
          <li><a href="#fruit">What the fruit is like</a></li>
          <li><a href="#people">Who does the work</a></li>
        </ul>
        <p>By the third autumn the orchard gave more fruit than the trust could sell, and the
          rest went to the school, the shop and anyone who knocked on the gate.</p>
        <div role="contentinfo"><p>The trust runs walks on the first Sunday of each month.</p></div>
      </article>
    </main>
  </body>
</html>
```

`tests/page/test_page_script.py`: the two new tests, and the article fixture's count down from 17 to 14 (its share box and its caption go)

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
index cb02b75..c94b2d0 100644
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -131,7 +131,7 @@ def test_init_on_the_article_gives_its_contract_example(page: Page) -> None:
     assert page.evaluate("window.__lector.token") == TOKEN
 
 
-@pytest.mark.parametrize(("fixture", "count"), [("article.html", 17), ("no-article.html", 6)])
+@pytest.mark.parametrize(("fixture", "count"), [("article.html", 14), ("no-article.html", 6)])
 def test_init_answers_meet_the_python_contract(page: Page, fixture: str, count: int) -> None:
     open_fixture(page, fixture)
     inject(page)
@@ -300,6 +300,30 @@ def test_headings_readability_dropped_are_read(page: Page) -> None:
     ]
 
 
+def test_the_skip_rules_leave_only_the_article(page: Page) -> None:
+    """Readability keeps a breadcrumb trail, Wikipedia's tagline, a caption and a photo credit,
+    a recommendation, an infobox, a newsletter box, two calls to action, share buttons, a
+    table of contents and a block of site information, and none of them is read."""
+    open_fixture(page, "skipped.html")
+    inject(page)
+    assert [text[:30] for text in paragraphs(init(page))] == [
+        "The orchard on the hill was pl",
+        "Nobody pruned the trees for th",
+        "The first winter's work was cu",
+        "By the third autumn the orchar",
+    ]
+
+
+def test_a_page_the_skip_rules_empty_answers_no_sentences(page: Page) -> None:
+    """A subscriber wall's prompts are calls to action, and nothing else is on the page."""
+    page.set_content(
+        "<main><p>Subscribe to keep reading this essay and every other essay in the archive.</p>"
+        "<p>Sign in if you already have an account with the orchard trust.</p></main>"
+    )
+    inject(page)
+    assert init(page)["sentences"] == []
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
```

`tests/contract/init-answer.json`: the article fixture without "Share this essay. Copy the link." and "An apple tree in bloom."

```diff
diff --git a/tests/contract/init-answer.json b/tests/contract/init-answer.json
index 7283c72..ca4e7b4 100644
--- a/tests/contract/init-answer.json
+++ b/tests/contract/init-answer.json
@@ -3,19 +3,16 @@
     { "t": "How an old orchard came back", "p": 0 },
     { "t": "Dr. Ada Park walked the rows at dawn.", "p": 1 },
     { "t": "She counted forty trees that still bore fruit.", "p": 1 },
-    { "t": "Share this essay.", "p": 2 },
-    { "t": "Copy the link.", "p": 2 },
-    { "t": "Mr. Lee had planted them in 1961, when the valley was still farmland.", "p": 3 },
-    { "t": "Most of his neighbours sold up long ago.", "p": 3 },
-    { "t": "The soil was tired, not dead.", "p": 4 },
-    { "t": "Park said so in her first report.", "p": 4 },
-    { "t": "An apple tree in bloom.", "p": 5 },
-    { "t": "What grows there now", "p": 6 },
-    { "t": "Russets, which keep until spring.", "p": 7 },
-    { "t": "Bramleys for cooking.", "p": 8 },
-    { "t": "They need a long season!", "p": 8 },
-    { "t": "Nobody plants an orchard for themselves.", "p": 9 },
-    { "t": "Is that why it lasts?", "p": 10 },
-    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 11 }
+    { "t": "Mr. Lee had planted them in 1961, when the valley was still farmland.", "p": 2 },
+    { "t": "Most of his neighbours sold up long ago.", "p": 2 },
+    { "t": "The soil was tired, not dead.", "p": 3 },
+    { "t": "Park said so in her first report.", "p": 3 },
+    { "t": "What grows there now", "p": 4 },
+    { "t": "Russets, which keep until spring.", "p": 5 },
+    { "t": "Bramleys for cooking.", "p": 6 },
+    { "t": "They need a long season!", "p": 6 },
+    { "t": "Nobody plants an orchard for themselves.", "p": 7 },
+    { "t": "Is that why it lasts?", "p": 8 },
+    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 9 }
   ]
 }
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/page/test_page_script.py tests/safari -q`
Expected: 6 failed, 102 passed. The two new tests fail because the junk is read; the contract example, its count and the tick test that reads from it, and the bridge test that compares with it, fail on the share box and the caption.

- [x] **Step 3: Implement.** `page/pieces.ts`: the piece type and the text tests that `extract.ts` and `skip.ts` share, moved out of `extract.ts` unchanged (new):

```ts
// A piece of the page's text the extractor may read, and the tests on text and elements that
// its steps share.

/** A piece of text: its span [start, end) in the page's text stream, and its text. A hidden
 * piece is found only in text the page doesn't show: it holds its place among the others but
 * isn't read. A piece a rule skips names the rule. */
export interface Piece {
  start: number;
  end: number;
  text: string;
  /** The element its text came from: in Readability's copy of the page, or on the page. */
  source: Element;
  hidden?: boolean;
  rule?: string;
}

// Prose is a run of at least this many words that ends a sentence.
export const PROSE_WORDS = 12;
// Names of related links, recommendations and lists of what's popular.
export const RELATED =
  /related|recommend|more-?from|most-?(read|viewed|popular)|read-?next|trending|you-?may-?like/i;

export const words = (text: string): number =>
  text.split(" ").filter((word) => /[\p{L}\p{N}]/u.test(word)).length;

export function names(element: Element): string {
  return `${element.getAttribute("class") ?? ""} ${element.id}`;
}

/** At least PROSE_WORDS words with a sentence ending in them, which a name, an address or a
 * link's title lacks. A citation mark at the end doesn't count. */
export function isProse(text: string): boolean {
  const bare = text.replace(/(\[\d+\])+$/, "");
  return (
    words(bare) >= PROSE_WORDS &&
    (/[.!?]["”’)]?$/.test(bare) || /[a-z][.!?]["”’)]? [A-Z]/.test(bare))
  );
}
```

`page/skip.ts`: the named rules (new):

```ts
// The skip rules: what Readability keeps, or the body's other steps find, that isn't read.
// Each rule has a name, which a skipped piece carries. A rule looks at the live elements from
// the one a piece's text starts in up to the element holding the whole body, so a class on
// the article itself doesn't skip all of it.

import { names, type Piece, RELATED, words } from "./pieces";
import { collapse } from "./stream";

const CAPTION = /caption|credit/i;
// Not "subscriber" or a bare "paywall": sites put those on the article's own paragraphs.
const CALL_TO_ACTION =
  /newsletter|subscribe(?!r)|sign-?up|promo|(^|[-_ ])cta([-_ ]|$)|paywall-?(overlay|prompt|modal|banner|message)|donat|membership/i;
const SHARE = /(^|[-_ ])(share|sharing|social)/i;
// Text that opens like a call to action.
const CALL_TO_ACTION_TEXT =
  /^(subscribe|sign up|sign in|log in|join|support (us|our)|donate|get (our|the) newsletter|already a subscriber|become a (member|subscriber)|follow us)/i;
const BOILERPLATE =
  "nav, footer, aside, [role=navigation], [role=contentinfo], [role=complementary]";

/** What a rule looks at: the live element a piece's text starts in, its ancestors up to the
 * element holding the whole body, the element the text came from, and the text. */
interface Context {
  live: Element;
  chain: Element[];
  source: Element;
  text: string;
}

interface Rule {
  name: string;
  skips: (context: Context) => boolean;
}

/** A table of contents: at least four links, nearly all of them jumping within the page, with
 * little text besides. */
function isContents(element: Element): boolean {
  const links = [...element.querySelectorAll("a[href]")];
  const inPage = links.filter((a) => /^#./.test(a.getAttribute("href") ?? ""));
  const all = words(collapse(element.textContent ?? ""));
  const linked = inPage.reduce((sum, a) => sum + words(collapse(a.textContent ?? "")), 0);
  return inPage.length >= 4 && inPage.length >= 0.8 * links.length && linked >= 0.8 * all;
}

const named = (context: Context, pattern: RegExp) =>
  context.chain.some((element) => pattern.test(names(element)));

function rules(): Rule[] {
  const contents = new Map<Element, boolean>();
  const inContents = (element: Element) => {
    let known = contents.get(element);
    if (known === undefined) {
      known = isContents(element);
      contents.set(element, known);
    }
    return known;
  };
  return [
    {
      name: "caption",
      skips: (c) =>
        c.source.closest("figure, figcaption") !== null ||
        c.live.closest("figure, figcaption") !== null ||
        named(c, CAPTION),
    },
    { name: "related", skips: (c) => named(c, RELATED) },
    // A table of facts beside an encyclopedia article. Only a table: ModDB names its
    // description box "infobox".
    {
      name: "infobox",
      skips: (c) =>
        c.chain.some((e) => e.localName === "table" && /(^|[-_ ])infobox([-_ ]|$)/i.test(names(e))),
    },
    {
      name: "call to action",
      skips: (c) =>
        named(c, CALL_TO_ACTION) ||
        (c.text.length < 300 && CALL_TO_ACTION_TEXT.test(c.text)) ||
        // A short paragraph whose link is a sign-up: "Want the best of VICE News…? Sign up here."
        (c.text.length < 200 &&
          [...(c.live.closest("p, li") ?? c.live).querySelectorAll("a")].some((a) =>
            CALL_TO_ACTION_TEXT.test(collapse(a.textContent ?? "")),
          )),
    },
    { name: "share", skips: (c) => named(c, SHARE) },
    { name: "contents", skips: (c) => c.chain.some(inContents) },
    {
      name: "breadcrumbs",
      skips: (c) =>
        c.chain.some(
          (e) =>
            /breadcrumb/i.test(`${names(e)} ${e.getAttribute("aria-label") ?? ""}`) ||
            e.matches('[itemtype*="BreadcrumbList"]'),
        ),
    },
    {
      name: "boilerplate",
      skips: (c) =>
        c.chain.some((e) => e.matches(BOILERPLATE)) ||
        /^From Wikipedia, the free encyclopedia$/.test(c.text),
    },
  ];
}

/** Marks each piece a rule skips with the rule's name. `lives` holds the live element each
 * piece's text starts in, and `container` the element holding them all. */
export function skip(pieces: Piece[], lives: Element[], container: Element | null): void {
  const all = rules();
  pieces.forEach((piece, i) => {
    const live = lives[i];
    const stop =
      container !== null && container !== live && container.contains(live)
        ? container
        : document.body;
    const chain: Element[] = [];
    for (let at: Element | null = live; at !== null && at !== stop; at = at.parentElement) {
      chain.push(at);
    }
    const context = { live, chain, source: piece.source, text: piece.text };
    const rule = all.find((r) => r.skips(context));
    if (rule !== undefined) piece.rule = rule.name;
  });
}
```

`page/extract.ts`: pieces carry the element their text came from, the shared helpers come from `pieces.ts`, and the rules run before the blocks are made. `withRestoredHeadings` now finds its container with the new `commonAncestor`, which the rules use too

```diff
diff --git a/page/extract.ts b/page/extract.ts
index 5df192c..76928e4 100644
--- a/page/extract.ts
+++ b/page/extract.ts
@@ -1,10 +1,12 @@
 // Finds the article's body. Readability reads a copy of the page and keeps the article's text,
 // and each piece of that text is found again in what the live page shows, so it is read and
-// highlighted where it is. The live page is only read: Readability changes the document it is
-// given, so it gets a copy.
+// highlighted where it is. Named rules skip what isn't read. The live page is only read:
+// Readability changes the document it is given, so it gets a copy.
 
 import { Readability } from "@mozilla/readability";
 import { align } from "./align";
+import { isProse, names, type Piece, PROSE_WORDS, RELATED, words } from "./pieces";
+import { skip } from "./skip";
 import {
   buildStream,
   collapse,
@@ -23,16 +25,6 @@ export interface Block {
   offsets: number[];
 }
 
-/** A piece of the body: its span [start, end) in the page's text stream, and its text. A
- * hidden piece is found only in text the page doesn't show: it holds its place among the
- * others but isn't read. */
-interface Piece {
-  start: number;
-  end: number;
-  text: string;
-  hidden?: boolean;
-}
-
 /** A run of text in one block of an article, and the element holding it. */
 interface Run {
   text: string;
@@ -54,8 +46,6 @@ const SILENT = new Set(["script", "style", "noscript", "template"]);
 const MATH = "math, .MathJax, .MathJax_CHTML, mjx-container, .katex";
 // Numbers each element of the copy Readability reads with its place among the page's elements.
 const ORIGIN = "data-lector-origin";
-// Prose is a run of at least this many words that ends a sentence.
-const PROSE_WORDS = 12;
 // A later container like the body's is read when its paragraphs of prose hold this many words.
 const CONTINUED_WORDS = 40;
 // A dropped heading is read when no more than this many unread words lie between it and the
@@ -63,30 +53,11 @@ const CONTINUED_WORDS = 40;
 const HEADING_GAP_WORDS = 3;
 // Names of what sits beside an article rather than in it.
 const COMMENT = /comment|repl(y|ies)|discussion|disqus/i;
-const RELATED =
-  /related|recommend|more-?from|most-?(read|viewed|popular)|read-?next|trending|you-?may-?like/i;
 const FOOTER = /footer|colophon|site-?info/i;
 const BESIDE = "nav, aside, footer, [role=navigation], [role=complementary]";
 
-const words = (text: string): number =>
-  text.split(" ").filter((word) => /[\p{L}\p{N}]/u.test(word)).length;
-
 const tokens = (text: string): string[] => text.match(/[\p{L}\p{N}]+/gu) ?? [];
 
-function names(element: Element): string {
-  return `${element.getAttribute("class") ?? ""} ${element.id}`;
-}
-
-/** At least PROSE_WORDS words with a sentence ending in them, which a name, an address or a
- * link's title lacks. A citation mark at the end doesn't count. */
-function isProse(text: string): boolean {
-  const bare = text.replace(/(\[\d+\])+$/, "");
-  return (
-    words(bare) >= PROSE_WORDS &&
-    (/[.!?]["”’)]?$/.test(bare) || /[a-z][.!?]["”’)]? [A-Z]/.test(bare))
-  );
-}
-
 /** Whether two lines of text say the same, or one starts the other, ignoring case, quote marks
  * and closing punctuation. */
 function similar(a: string, b: string): boolean {
@@ -187,18 +158,21 @@ export function extract(): Block[] {
     shown.text,
   ).map((at, i) => {
     if (at < 0) return null;
-    const { text } = found[i];
-    return { start: shown.map[at], end: shown.map[at + text.length - 1] + 1, text };
+    const { text, element } = found[i];
+    const end = shown.map[at + text.length - 1] + 1;
+    return { start: shown.map[at], end, text, source: element };
   });
   placeHidden(found, pieces, stream);
   recoverCut(found, pieces, shown, stream, visible);
   let body = pieces.filter((piece) => piece !== null);
-  body = describedInstead(body, shown, article.excerpt) ?? body;
+  body = describedInstead(body, shown, stream, article.excerpt) ?? body;
   body = withContinuedBody(body, stream, visible);
   body = withRestoredHeadings(body, shown, stream, visible, article.title);
+  const lives = body.map((piece) => stream.nodes[piece.start].parentElement ?? document.body);
+  skip(body, lives, commonAncestor(lives));
   const blocks: Block[] = [];
   for (const piece of body) {
-    if (piece.hidden) continue;
+    if (piece.hidden || piece.rule !== undefined) continue;
     const [from, to] = shownSpan(shown, piece.start, piece.end);
     if (from === to) continue;
     const at = shown.map.slice(from, to);
@@ -211,6 +185,15 @@ export function extract(): Block[] {
   return blocks;
 }
 
+/** The element holding all of these, or null when there are none. */
+function commonAncestor(elements: Element[]): Element | null {
+  let container: Element | null = elements[0] ?? null;
+  for (const element of elements) {
+    while (container !== null && !container.contains(element)) container = container.parentElement;
+  }
+  return container;
+}
+
 /** Where the nearest placed pieces before and after piece i end and start. */
 function between(pieces: (Piece | null)[], i: number, length: number): [number, number] {
   const after = pieces.slice(0, i).findLast((piece) => piece !== null)?.end ?? 0;
@@ -225,11 +208,12 @@ function between(pieces: (Piece | null)[], i: number, length: number): [number,
 function placeHidden(found: Run[], pieces: (Piece | null)[], stream: Stream): void {
   pieces.forEach((piece, i) => {
     if (piece !== null) return;
-    const { text } = found[i];
+    const { text, element } = found[i];
     const [after, before] = between(pieces, i, stream.text.length);
     const at = stream.text.indexOf(text, after);
     if (at >= 0 && at + text.length <= before) {
-      pieces[i] = { start: at, end: at + text.length, text, hidden: true };
+      const end = at + text.length;
+      pieces[i] = { start: at, end, text, source: element, hidden: true };
     }
   });
 }
@@ -265,7 +249,7 @@ function recoverCut(
     let k = 0;
     for (const word of tokens(text)) if (k < wanted.length && word === wanted[k]) k++;
     if (wanted.length > 0 && k === wanted.length) {
-      pieces[i] = { start: span[0], end: span[1], text };
+      pieces[i] = { start: span[0], end: span[1], text, source: element };
     }
   });
 }
@@ -276,6 +260,7 @@ function recoverCut(
 function describedInstead(
   body: Piece[],
   shown: Shown,
+  stream: Stream,
   excerpt: string | null | undefined,
 ): Piece[] | null {
   const description = collapse(excerpt ?? "");
@@ -284,8 +269,10 @@ function describedInstead(
   }
   const at = shown.text.indexOf(description);
   if (at < 0) return null;
+  const start = shown.map[at];
   const end = shown.map[at + description.length - 1] + 1;
-  return [{ start: shown.map[at], end, text: description }];
+  const source = stream.nodes[start].parentElement ?? document.body;
+  return [{ start, end, text: description, source }];
 }
 
 /** Puts added pieces among the body's, in page order. */
@@ -343,7 +330,7 @@ function withContinuedBody(body: Piece[], stream: Stream, visible: Visible): Pie
       const at = stream.text.indexOf(run.text, cursor);
       if (at < 0 || at + run.text.length > span[1]) continue;
       cursor = at + run.text.length;
-      added.push({ start: at, end: cursor, text: run.text });
+      added.push({ start: at, end: cursor, text: run.text, source: run.element });
     }
   }
   return merged(body, added);
@@ -365,13 +352,9 @@ function withRestoredHeadings(
 ): Piece[] {
   const read = body.filter((piece) => !piece.hidden);
   if (read.length < 2) return body;
-  let container: Element | null = stream.nodes[read[0].start].parentElement;
-  for (const piece of read) {
-    const live = stream.nodes[piece.start].parentElement;
-    while (container !== null && live !== null && !container.contains(live)) {
-      container = container.parentElement;
-    }
-  }
+  const container = commonAncestor(
+    read.map((piece) => stream.nodes[piece.start].parentElement ?? document.body),
+  );
   if (container === null || container === document.body || container === document.documentElement) {
     return body;
   }
@@ -389,7 +372,7 @@ function withRestoredHeadings(
       0,
     );
     if (linked >= 0.8 * words(text) || (title != null && similar(text, title))) continue;
-    candidates.push({ start: span[0], end: span[1], text });
+    candidates.push({ start: span[0], end: span[1], text, source: heading });
   }
   // Shown words in the stream span [from, to) that no candidate holds.
   const gapWords = (from: number, to: number) => {
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`
Expected: `438 passed, 1 xfailed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `68 files already formatted` (scratch 67, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 15 files … No fixes applied.`

- [x] **Step 5: Commit (owner)** — `Skip captions, related links, infoboxes, calls to action, share boxes, contents, breadcrumbs and boilerplate by named rules`

## Task 2: Sections after the article

Everything from a heading such as "References", "Competing interests", "See also" or "2 comments" to the next heading of the same or a higher level is skipped, and so is anything in an element named as a reference list. Acknowledgements are read; a section of links ends where prose starts again; an author section is skipped only when it isn't prose, so a bio is read.

- [x] **Step 1: Write the failing test.** `tests/page/fixtures/sections.html`: an article followed by one section of each kind, with the two that are read (acknowledgements, and an author section that is a bio) among them (new):

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
  </head>
  <body>
    <main>
      <article>
        <p>Orchards left unpruned for a generation recover within three winters of careful work,
          according to a survey of forty abandoned sites across the valley and the hills.</p>
        <p>The survey's volunteers measured each tree's crop before and after the work, and the
          gain was largest on the oldest trees, which nobody had expected to respond at all.</p>
        <h2>Acknowledgements</h2>
        <p>We thank the landowners who let us onto their land, and the volunteers who counted
          apples in the rain for three autumns running.</p>
        <h2>References</h2>
        <ol>
          <li>Park, A. Tired soil and how it recovers. Orchard Review, 2019.</li>
          <li>Lee, M. Planting for the long winter. Valley Press, 1961.</li>
        </ol>
        <h2>Competing interests</h2>
        <p>The authors declare that they have no competing interests in this work.</p>
        <h2>See also</h2>
        <ul>
          <li>Pear trees on old walls</li>
          <li>Cider orchards of the west</li>
        </ul>
        <p>The survey will be repeated in ten years, when the trees planted this spring bear
          their first full crop and can be compared with the old ones.</p>
        <h2>About the authors</h2>
        <p>Ada Park, Orchard Trust, Hill Road</p>
        <p>Mina Lee, Valley College, Mill Lane</p>
        <h2>Contributors</h2>
        <p>Ada Park has spent thirty years bringing old orchards back into fruit, and now runs the
          trust's winter pruning courses for anyone who wants to learn.</p>
        <h2>2 comments</h2>
        <p>Lovely to see the old trees fruiting again after all these years, thank you all.</p>
        <p>Does the trust sell grafts from the oldest trees, or only the fruit itself?</p>
        <div class="notes">
          <ol class="reference-list">
            <li>Counted by hand, so the figures for the largest trees are estimates.</li>
          </ol>
        </div>
      </article>
    </main>
  </body>
</html>
```

`tests/page/test_page_script.py`: the new test

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
index c94b2d0..67859a2 100644
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -324,6 +324,23 @@ def test_a_page_the_skip_rules_empty_answers_no_sentences(page: Page) -> None:
     assert init(page)["sentences"] == []
 
 
+def test_sections_after_the_article_are_skipped(page: Page) -> None:
+    """References, a journal's back matter, links to see, names and addresses of the authors,
+    comments and a reference list aren't read. Acknowledgements, prose after the links, and an
+    author section that is a bio are."""
+    open_fixture(page, "sections.html")
+    inject(page)
+    assert [text[:30] for text in paragraphs(init(page))] == [
+        "Orchards left unpruned for a g",
+        "The survey's volunteers measur",
+        "Acknowledgements",
+        "We thank the landowners who le",
+        "The survey will be repeated in",
+        "Contributors",
+        "Ada Park has spent thirty year",
+    ]
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/page/test_page_script.py -q`
Expected: 1 failed, 45 passed: the sections test, which reads every section.

- [x] **Step 3: Implement.** `page/skip.ts`: the sections after the article

```diff
diff --git a/page/skip.ts b/page/skip.ts
index ee4f354..00637b0 100644
--- a/page/skip.ts
+++ b/page/skip.ts
@@ -3,7 +3,7 @@
 // the one a piece's text starts in up to the element holding the whole body, so a class on
 // the article itself doesn't skip all of it.
 
-import { names, type Piece, RELATED, words } from "./pieces";
+import { isProse, names, type Piece, RELATED, words } from "./pieces";
 import { collapse } from "./stream";
 
 const CAPTION = /caption|credit/i;
@@ -11,12 +11,29 @@ const CAPTION = /caption|credit/i;
 const CALL_TO_ACTION =
   /newsletter|subscribe(?!r)|sign-?up|promo|(^|[-_ ])cta([-_ ]|$)|paywall-?(overlay|prompt|modal|banner|message)|donat|membership/i;
 const SHARE = /(^|[-_ ])(share|sharing|social)/i;
+const REFERENCE_LIST =
+  /(^|[-_ ])(references?|bibliography|ref-?list|reflist|citation-?list)([-_ ]|$)/i;
 // Text that opens like a call to action.
 const CALL_TO_ACTION_TEXT =
   /^(subscribe|sign up|sign in|log in|join|support (us|our)|donate|get (our|the) newsletter|already a subscriber|become a (member|subscriber)|follow us)/i;
 const BOILERPLATE =
   "nav, footer, aside, [role=navigation], [role=contentinfo], [role=complementary]";
 
+// Headings that open a section after the article.
+const REFERENCES_HEADING =
+  /^(references|bibliography|works cited|literature cited|cited works|reference list|endnotes)$/i;
+// A journal's back matter and how to cite it. Acknowledgements and data availability are read.
+const BACK_MATTER_HEADING =
+  /^(funding( information)?|ethics declarations|competing interests|conflicts? of interest|additional information|rights and permissions|reprints and permissions|about this article|publisher'?s note|supplementary (information|materials?)|author contributions|(article )?citation|cite this article|how to cite( this article)?)$/i;
+const RELATED_HEADING =
+  /^(related (content|articles?|posts?|reading|stories)|see also|further reading)$/i;
+const AUTHOR_HEADING =
+  /^(about the authors?|authors?|author information|author bio(graphy)?|biographies|contributors?)$/i;
+const COMMENTS_HEADING = /^(\d+ )?(comments?|responses?|leave a (reply|comment))$/i;
+// An author section is read when this share of its words are prose: a bio, not names and
+// addresses.
+const PROSE_SHARE = 0.6;
+
 /** What a rule looks at: the live element a piece's text starts in, its ancestors up to the
  * element holding the whole body, the element the text came from, and the text. */
 interface Context {
@@ -101,6 +118,94 @@ function rules(): Rule[] {
   ];
 }
 
+/** The level of the heading a piece's text is in, or 0: h1 to h6, or 7 for a paragraph that is
+ * all bold text, which stands in for a heading on some sites. */
+function headingLevel(live: Element): number {
+  const heading = live.closest("h1, h2, h3, h4, h5, h6");
+  if (heading !== null) return Number(heading.localName[1]);
+  const block = live.closest("p");
+  if (block === null || block.querySelector("strong, b") === null) return 0;
+  const bold = [...block.querySelectorAll("strong, b")].map((b) => b.textContent ?? "").join(" ");
+  return collapse(block.textContent ?? "") === collapse(bold) ? 7 : 0;
+}
+
+/** Sections after the article: from a heading such as "References" or "Comments" up to the
+ * next heading of the same or a higher level, or the end of the element around the heading.
+ * A heading is an h1 to h6, a paragraph of bold text, or a piece that is one of these names and
+ * opens its block. An author section is skipped only when it isn't prose, and a section of
+ * related links ends where prose starts again. Anything inside an element named as a reference
+ * list is skipped too. */
+function skipSections(pieces: Piece[], lives: Element[], container: Element | null): void {
+  const kinds = [
+    { heading: REFERENCES_HEADING, rule: "references" },
+    { heading: BACK_MATTER_HEADING, rule: "back matter" },
+    { heading: RELATED_HEADING, rule: "back matter", endsAtProse: true },
+    { heading: AUTHOR_HEADING, rule: "back matter", unlessProse: true },
+    { heading: COMMENTS_HEADING, rule: "comments" },
+  ];
+  interface Open {
+    level: number;
+    scope: Element;
+    rule: string;
+    unlessProse?: boolean;
+    endsAtProse?: boolean;
+    members: Piece[];
+  }
+  let open: Open | null = null;
+  const close = (section: Open) => {
+    const [, ...rest] = section.members;
+    const total = rest.reduce((n, p) => n + words(p.text), 0);
+    const prose = rest.filter((p) => isProse(p.text)).reduce((n, p) => n + words(p.text), 0);
+    if (!(section.unlessProse && total > 0 && prose >= PROSE_SHARE * total)) {
+      for (const piece of section.members) piece.rule ??= section.rule;
+    }
+  };
+  const bare = (text: string) => collapse(text.replaceAll("\u00ad", ""));
+  for (const [i, piece] of pieces.entries()) {
+    const live = lives[i];
+    const kind = kinds.find((k) => k.heading.test(bare(piece.text).replace(/[:.]$/, "")));
+    // A block that opens with one of these names stands in for a heading; a label inside a
+    // sentence or list item doesn't.
+    const block = live.closest("p, div, li, td, section, article");
+    const opens = block !== null && bare(block.textContent ?? "").startsWith(bare(piece.text));
+    const level = headingLevel(live) || (kind !== undefined && opens ? 7 : 0);
+    if (
+      open !== null &&
+      ((level > 0 && level <= open.level) ||
+        !open.scope.contains(live) ||
+        (open.endsAtProse && isProse(piece.text)))
+    ) {
+      close(open);
+      open = null;
+    }
+    if (kind !== undefined && level > 0 && open === null) {
+      // The element around the heading: its nearest ancestor holding more than the heading
+      // and a link beside it (Wikipedia's "[edit]").
+      let scope: Element = live;
+      while (
+        scope.parentElement !== null &&
+        scope !== container &&
+        collapse(scope.textContent ?? "").length <= piece.text.length + 20
+      ) {
+        scope = scope.parentElement;
+      }
+      open = { level, scope, members: [], ...kind };
+    }
+    open?.members.push(piece);
+    for (let at: Element | null = live; at !== null && at !== container; at = at.parentElement) {
+      if (at === document.body) break;
+      // A heading's id is made from its own words ("Partial_bibliography"), so only its class
+      // counts.
+      const name = /^h[1-6]$/.test(at.localName) ? (at.getAttribute("class") ?? "") : names(at);
+      if (REFERENCE_LIST.test(name)) {
+        piece.rule ??= "references";
+        break;
+      }
+    }
+  }
+  if (open !== null) close(open);
+}
+
 /** Marks each piece a rule skips with the rule's name. `lives` holds the live element each
  * piece's text starts in, and `container` the element holding them all. */
 export function skip(pieces: Piece[], lives: Element[], container: Element | null): void {
@@ -119,4 +224,5 @@ export function skip(pieces: Piece[], lives: Element[], container: Element | nul
     const rule = all.find((r) => r.skips(context));
     if (rule !== undefined) piece.rule = rule.name;
   });
+  skipSections(pieces, lives, container);
 }
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`
Expected: `439 passed, 1 xfailed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `68 files already formatted` (scratch 67, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 15 files … No fixes applied.`

- [x] **Step 5: Commit (owner)** — `Skip the sections after an article: references, back matter, related links, comments, and author lists that aren't prose`

## Task 3: The headline, and a title the page doesn't show

The header finder reads the page's visible lines and finds the headline: a line matching Readability's title just above the body or among its first pieces, else the nearest `<h1>` above the body, else the body's first block when it is an `<h1>`. The section label just above it is found, so it isn't taken for the headline, and isn't read. When no headline is on the page, the title is read first with nothing highlighted (Paul Graham's essays show theirs only as an image), which brings unplaced sentences into the contract on both sides (decision 4). Every fixture now starts with its headline.

- [x] **Step 1: Write the failing tests.** `tests/page/test_page_script.py`: every fixture now reads its headline first; the unplaced-title test; and the highlight test expects nothing highlighted for an unplaced sentence

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
index 67859a2..040d5cd 100644
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -131,7 +131,7 @@ def test_init_on_the_article_gives_its_contract_example(page: Page) -> None:
     assert page.evaluate("window.__lector.token") == TOKEN
 
 
-@pytest.mark.parametrize(("fixture", "count"), [("article.html", 14), ("no-article.html", 6)])
+@pytest.mark.parametrize(("fixture", "count"), [("article.html", 15), ("no-article.html", 7)])
 def test_init_answers_meet_the_python_contract(page: Page, fixture: str, count: int) -> None:
     open_fixture(page, fixture)
     inject(page)
@@ -142,6 +142,7 @@ def test_a_page_with_no_article_element_is_read(page: Page) -> None:
     open_fixture(page, "no-article.html")
     inject(page)
     assert texts(init(page)) == [
+        "Notes on Rain",
         "Rain in the valley comes from the west.",
         "It arrives in the afternoon, mostly.",
         "Farmers here read the clouds over the ridge.",
@@ -156,6 +157,7 @@ def test_text_split_by_line_breaks_is_read_as_paragraphs(page: Page) -> None:
     open_fixture(page, "essay.html")
     inject(page)
     assert paragraphs(init(page)) == [
+        "How to Plant a Tree",
         "November 2026",
         "The best time to plant a tree was twenty years ago. The second best time is now, and"
         " most people who say so have never planted one themselves.",
@@ -169,7 +171,7 @@ def test_text_split_by_line_breaks_is_read_as_paragraphs(page: Page) -> None:
 def test_a_list_items_own_text_is_read_above_its_sub_list(page: Page) -> None:
     open_fixture(page, "nested-list.html")
     inject(page)
-    assert paragraphs(init(page))[1:6] == [
+    assert paragraphs(init(page))[2:7] == [
         "Batteries would get cheap enough to change how houses are heated.",
         "Right about the price, wrong about the houses.",
         "Heat pumps did more than batteries did.",
@@ -185,6 +187,7 @@ def test_each_piece_is_placed_in_order_not_at_its_first_match(page: Page) -> Non
     open_fixture(page, "repeated.html")
     inject(page)
     assert paragraphs(init(page)) == [
+        "The Ferry",
         "The ferry to the island runs twice a day in summer and once a day in winter, when the"
         " crossing can take twice as long as the timetable says.",
         "Most of the passengers are islanders coming back from the market on the mainland,"
@@ -235,7 +238,7 @@ def test_a_paragraph_readability_cut_into_is_read_whole_from_the_page(page: Page
     pronunciation out of an opening paragraph."""
     open_fixture(page, "cut.html")
     inject(page)
-    assert paragraphs(init(page))[0] == (
+    assert paragraphs(init(page))[1] == (
         "Ada Park (say AY-da) is a botanist who has spent thirty years bringing old orchards"
         " back into fruit."
     )
@@ -262,8 +265,9 @@ def test_the_description_is_read_when_readability_chose_no_prose(page: Page) ->
     open_fixture(page, "described.html")
     inject(page)
     assert paragraphs(init(page)) == [
+        "Orchard recovery on tired soil",
         "We show that orchards planted on soil farmers call tired recover within a decade when"
-        " the trees are watered weekly in their first year."
+        " the trees are watered weekly in their first year.",
     ]
 
 
@@ -275,6 +279,7 @@ def test_a_body_split_over_containers_is_read_whole(page: Page) -> None:
     inject(page)
     read = paragraphs(init(page))
     assert [text[:30] for text in read] == [
+        "The Long Crossing",
         "The ferry to the island runs t",
         "Most of the passengers are isl",
         "The captain has run the crossi",
@@ -292,6 +297,7 @@ def test_headings_readability_dropped_are_read(page: Page) -> None:
     open_fixture(page, "headings.html")
     inject(page)
     assert [text[:30] for text in paragraphs(init(page))] == [
+        "The Quiet Orchard",
         "Dr. Ada Park walked the rows a",
         "Where the trees came from",
         "Mr. Lee had planted them in 19",
@@ -341,6 +347,19 @@ def test_sections_after_the_article_are_skipped(page: Page) -> None:
     ]
 
 
+def test_a_title_the_page_does_not_show_is_read_first_with_nothing_highlighted(
+    page: Page,
+) -> None:
+    """Paul Graham's essays show their title only as an image."""
+    open_fixture(page, "essay.html")
+    inject(page)
+    first = init(page)["sentences"][0]
+    assert first == {"t": "How to Plant a Tree", "p": 0, "unplaced": True}
+    tick(page, {"cur": 1})
+    tick(page, {"cur": 0})
+    assert highlighted(page) == []
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
@@ -388,10 +407,10 @@ def test_tick_highlights_the_sentence_in_the_contract_example(page: Page) -> Non
 def test_each_sentence_highlights_exactly_its_text(page: Page) -> None:
     open_fixture(page, "article.html")
     inject(page)
-    sentences = texts(init(page))
-    for index, text in enumerate(sentences):
+    for index, sentence in enumerate(init(page)["sentences"]):
         tick(page, {"cur": index})
-        assert [" ".join(shown.split()) for shown in highlighted(page) or []] == [text]
+        expected = [] if sentence.get("unplaced") else [sentence["t"]]
+        assert [" ".join(shown.split()) for shown in highlighted(page) or []] == expected
 
 
 def test_a_current_sentence_outside_the_article_clears_the_highlight(page: Page) -> None:
```

`tests/contract/init-answer.json`: "The Quiet Orchard" first

```diff
diff --git a/tests/contract/init-answer.json b/tests/contract/init-answer.json
index ca4e7b4..fb18af1 100644
--- a/tests/contract/init-answer.json
+++ b/tests/contract/init-answer.json
@@ -1,18 +1,19 @@
 {
   "sentences": [
-    { "t": "How an old orchard came back", "p": 0 },
-    { "t": "Dr. Ada Park walked the rows at dawn.", "p": 1 },
-    { "t": "She counted forty trees that still bore fruit.", "p": 1 },
-    { "t": "Mr. Lee had planted them in 1961, when the valley was still farmland.", "p": 2 },
-    { "t": "Most of his neighbours sold up long ago.", "p": 2 },
-    { "t": "The soil was tired, not dead.", "p": 3 },
-    { "t": "Park said so in her first report.", "p": 3 },
-    { "t": "What grows there now", "p": 4 },
-    { "t": "Russets, which keep until spring.", "p": 5 },
-    { "t": "Bramleys for cooking.", "p": 6 },
-    { "t": "They need a long season!", "p": 6 },
-    { "t": "Nobody plants an orchard for themselves.", "p": 7 },
-    { "t": "Is that why it lasts?", "p": 8 },
-    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 9 }
+    { "t": "The Quiet Orchard", "p": 0 },
+    { "t": "How an old orchard came back", "p": 1 },
+    { "t": "Dr. Ada Park walked the rows at dawn.", "p": 2 },
+    { "t": "She counted forty trees that still bore fruit.", "p": 2 },
+    { "t": "Mr. Lee had planted them in 1961, when the valley was still farmland.", "p": 3 },
+    { "t": "Most of his neighbours sold up long ago.", "p": 3 },
+    { "t": "The soil was tired, not dead.", "p": 4 },
+    { "t": "Park said so in her first report.", "p": 4 },
+    { "t": "What grows there now", "p": 5 },
+    { "t": "Russets, which keep until spring.", "p": 6 },
+    { "t": "Bramleys for cooking.", "p": 7 },
+    { "t": "They need a long season!", "p": 7 },
+    { "t": "Nobody plants an orchard for themselves.", "p": 8 },
+    { "t": "Is that why it lasts?", "p": 9 },
+    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 10 }
   ]
 }
```

`tests/safari/test_contract.py`: an unplaced sentence parses, and a malformed `unplaced` is refused

```diff
diff --git a/tests/safari/test_contract.py b/tests/safari/test_contract.py
index e90b9a8..1ac4db1 100644
--- a/tests/safari/test_contract.py
+++ b/tests/safari/test_contract.py
@@ -47,6 +47,12 @@ def test_init_answer_becomes_sentences() -> None:
     )
 
 
+def test_an_unplaced_sentence_becomes_a_sentence_like_any_other() -> None:
+    """The page highlights nothing while it is read, and the session needn't know."""
+    text = '{"sentences": [{"t": "Mina Okafor", "p": 0, "unplaced": true}, {"t": "One.", "p": 1}]}'
+    assert parse_init(text) == (Sentence("Mina Okafor", 0), Sentence("One.", 1))
+
+
 def test_an_article_with_no_sentences_is_not_malformed() -> None:
     assert parse_init('{"sentences": []}') == ()
 
@@ -66,6 +72,9 @@ def test_an_article_with_no_sentences_is_not_malformed() -> None:
         '{"sentences": [{"t": "One.", "p": 1.5}]}',
         '{"sentences": [{"t": "One.", "p": true}]}',
         '{"sentences": [{"t": "One.", "p": 0, "tag": "P"}]}',
+        '{"sentences": [{"t": "One.", "p": 0, "unplaced": false}]}',
+        '{"sentences": [{"t": "One.", "p": 0, "unplaced": 1}]}',
+        '{"sentences": [{"t": "One.", "p": 0, "unplaced": true, "tag": "P"}]}',
     ],
 )
 def test_malformed_init_answers_are_refused(text: str) -> None:
```

`tests/page/test_corpus_replay.py`: an unplaced sentence highlights nothing; a placed one still shows exactly its text

```diff
diff --git a/tests/page/test_corpus_replay.py b/tests/page/test_corpus_replay.py
index 2c0849b..acd7dd0 100644
--- a/tests/page/test_corpus_replay.py
+++ b/tests/page/test_corpus_replay.py
@@ -1,5 +1,6 @@
 """Every capture under data/corpus/ replays offline, and reading it leaves the page as it was,
-with each sentence's range showing exactly its text. Skipped when there are no captures:
+with each sentence's range showing exactly its text, and nothing shown for a sentence that
+isn't on the page. Skipped when there are no captures:
 data/ is gitignored, so a fresh checkout has none."""
 
 from pathlib import Path
@@ -40,7 +41,8 @@ def test_reading_a_capture_leaves_it_as_it_was_and_highlights_each_sentence(
     replay(page, capture.url, capture.html)
     before = page.evaluate("document.documentElement.outerHTML")
     inject(page)
-    sentences = [sentence["t"] for sentence in init(page)["sentences"]]
+    sentences = init(page)["sentences"]
+    expected = ["" if sentence.get("unplaced") else sentence["t"] for sentence in sentences]
     shown = page.evaluate(SHOWN, len(sentences))
     assert page.evaluate("document.documentElement.outerHTML") == before
-    assert [(t, s) for t, s in zip(sentences, shown, strict=True) if t != s] == []
+    assert [(t, s) for t, s in zip(expected, shown, strict=True) if t != s] == []
```

`tests/page/test_capture.py`: the encoding test looks for its body sentence among those read, since the page's title, not shown on the page, is now read first

```diff
diff --git a/tests/page/test_capture.py b/tests/page/test_capture.py
index 82b9105..922c387 100644
--- a/tests/page/test_capture.py
+++ b/tests/page/test_capture.py
@@ -159,8 +159,9 @@ def test_run_as_a_classic_script_the_capture_adds_no_global(page: Page) -> None:
     assert set(page.evaluate("Object.getOwnPropertyNames(window)")) == before
 
 
-# A page whose encoding only its HTTP header gives, and one that names its own, each with the
-# first sentence read from it.
+# A page whose encoding only its HTTP header gives, and one that names its own, each with a
+# sentence of its body. Its title is read before it, as the headline, since the page doesn't
+# show it.
 ENCODED = [
     (
         "text/html; charset=utf-8",
@@ -178,15 +179,15 @@ ENCODED = [
 
 
 @pytest.mark.parametrize(
-    ("content_type", "body", "first"), ENCODED, ids=["utf-8-header", "latin-1-meta"]
+    ("content_type", "body", "sentence"), ENCODED, ids=["utf-8-header", "latin-1-meta"]
 )
 def test_a_capture_replays_its_text_whatever_the_page_was_encoded_in(
-    page: Page, server: Server, content_type: str, body: bytes, first: str
+    page: Page, server: Server, content_type: str, body: bytes, sentence: str
 ) -> None:
     server.pages["/page.html"] = (content_type, body)
     page.goto(f"{server.url}/page.html")
     inject(page)
     opened = init(page)["sentences"]
-    assert opened[0]["t"] == first
+    assert sentence in [read["t"] for read in opened]
     html = capture(page)["html"]
     assert read_replayed(page.context.new_page(), "page.html", html) == opened
```

`tests/test_corpus.py`: the capture loop's first sentence of the article fixture is now its headline

```diff
diff --git a/tests/test_corpus.py b/tests/test_corpus.py
index 8b7a86e..2ddef39 100644
--- a/tests/test_corpus.py
+++ b/tests/test_corpus.py
@@ -170,7 +170,7 @@ def test_capturing_saves_each_page_with_what_it_read_live(
     assert article.url == article.requested == targets[0].url
     assert article.settled
     assert article.differs_at is None
-    assert article.sentences[0] == {"t": "How an old orchard came back", "p": 0}
+    assert article.sentences[0] == {"t": "The Quiet Orchard", "p": 0}
     assert "data-lector-shown" in article.html
     # The page script was taken off the page before the capture.
     assert tab.page is not None
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/page/test_page_script.py tests/safari tests/test_corpus.py tests/page/test_capture.py -q`
Expected: 16 failed, 125 passed: no fixture reads its headline, the Python side refuses `unplaced`, and the contract example and the capture loop's first sentence differ. The replay and encoding tests pass before and after: they now allow what this task adds.

- [x] **Step 3: Implement.** `page/contract.d.ts`: the optional `unplaced`

```diff
diff --git a/page/contract.d.ts b/page/contract.d.ts
index c411f9e..c896bf7 100644
--- a/page/contract.d.ts
+++ b/page/contract.d.ts
@@ -26,10 +26,13 @@ interface InitAnswer {
   sentences: PageSentence[];
 }
 
-/** A sentence's text exactly as on the page, and the index of the block it's in. */
+/** A sentence's text exactly as on the page, with whitespace collapsed, and the index of the
+ * paragraph it's in. An unplaced sentence isn't on the page, such as a byline that is only in the
+ * page's metadata: it is read with nothing highlighted. */
 interface PageSentence {
   t: string;
   p: number;
+  unplaced?: true;
 }
 
 /** The app's state on each tick: the sentence to highlight. */
```

`src/lector/safari/contract.py`: `unplaced` is checked and not carried into the session's `Sentence`

```diff
diff --git a/src/lector/safari/contract.py b/src/lector/safari/contract.py
index e90bbdc..b803f5e 100644
--- a/src/lector/safari/contract.py
+++ b/src/lector/safari/contract.py
@@ -79,7 +79,14 @@ def parse_commands(text: str) -> tuple[Command, ...]:
 
 
 def _sentence(item: object) -> Sentence:
-    fields = _fields(item, "t", "p")
+    # An unplaced sentence isn't on the page, so the page highlights nothing while it is read.
+    # Only the page acts on that, so the session isn't told.
+    if isinstance(item, dict) and "unplaced" in item:
+        fields = _fields(item, "t", "p", "unplaced")
+        if fields["unplaced"] is not True:
+            raise ContractError(f"unplaced isn't true: {fields['unplaced']!r}")
+    else:
+        fields = _fields(item, "t", "p")
     return Sentence(_text(fields["t"]), _index(fields["p"]))
 
 
```

`page/pieces.ts`: roles, the item that is read, and `similar`, moved from `extract.ts` because the header finder shares it

```diff
diff --git a/page/pieces.ts b/page/pieces.ts
index 21030e3..0d8755c 100644
--- a/page/pieces.ts
+++ b/page/pieces.ts
@@ -1,6 +1,12 @@
 // A piece of the page's text the extractor may read, and the tests on text and elements that
 // its steps share.
 
+import { collapse } from "./stream";
+
+/** What a piece is to the listener. A section label is found so it isn't taken for the
+ * headline, but it isn't read. */
+export type Role = "section" | "headline" | "standfirst" | "byline" | "date" | "body";
+
 /** A piece of text: its span [start, end) in the page's text stream, and its text. A hidden
  * piece is found only in text the page doesn't show: it holds its place among the others but
  * isn't read. A piece a rule skips names the rule. */
@@ -8,12 +14,22 @@ export interface Piece {
   start: number;
   end: number;
   text: string;
+  role: Role;
   /** The element its text came from: in Readability's copy of the page, or on the page. */
   source: Element;
   hidden?: boolean;
   rule?: string;
 }
 
+/** What is read, in order. A placed item has its span in the text stream; one without is read
+ * with nothing on the page to highlight, such as a byline that is only in the page's
+ * metadata. */
+export interface Item {
+  role: Role;
+  text: string;
+  at?: [number, number];
+}
+
 // Prose is a run of at least this many words that ends a sentence.
 export const PROSE_WORDS = 12;
 // Names of related links, recommendations and lists of what's popular.
@@ -36,3 +52,17 @@ export function isProse(text: string): boolean {
     (/[.!?]["”’)]?$/.test(bare) || /[a-z][.!?]["”’)]? [A-Z]/.test(bare))
   );
 }
+
+/** Whether two lines of text say the same, or one starts the other, ignoring case, quote marks
+ * and closing punctuation. */
+export function similar(a: string, b: string): boolean {
+  const norm = (text: string) =>
+    collapse(text)
+      .toLowerCase()
+      .replace(/['"‘’“”]/g, "")
+      .replace(/[\s.:;,!?]+$/, "");
+  const x = norm(a);
+  const y = norm(b);
+  if (x === "" || y === "") return false;
+  return x === y || (x.length > 15 && y.startsWith(x)) || (y.length > 15 && x.startsWith(y));
+}
```

`page/header.ts`: the page's lines, the headline and the section label (new):

```ts
// The header finder: the headline near the top of the article, found in the page's visible
// lines, and the section label just above it, found so it isn't taken for the headline. A title
// the page doesn't show is read without a highlight.

import { type Item, names, type Piece, type Role, similar, words } from "./pieces";
import { collapse, type Stream } from "./stream";

/** A run of visible text in one block, as the page shows it: a line of the page. */
export interface Line {
  start: number;
  end: number;
  element: Element;
}

/** What Readability read from the page's metadata. */
export interface Meta {
  title?: string | null;
}

type Visible = (element: Element | null) => boolean;

const KICKER = /kicker|eyebrow|section|categor|rubric|label|topic|overline|flag|(^|[-_ ])tag/i;
const INLINE = new Set([
  "inline",
  "inline-block",
  "inline-flex",
  "inline-grid",
  "contents",
  "ruby",
]);
// A site's menu holds more links than a section's navigation does.
const SECTION_NAV_LINKS = 15;
const MONTH =
  "(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\\.?";
const DATE = new RegExp(
  "(?:(?:Updated|Published|Posted)(?: on)?:?\\s+)?(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\\s+)?" +
    // A day may be a range: "15-18 October 2025", "October 15–18, 2025".
    `(?:${MONTH}\\s+\\d{1,2}(?:st|nd|rd|th)?(?:\\s*[-–]\\s*\\d{1,2})?,?\\s+\\d{4}|\\d{1,2}(?:st|nd|rd|th)?(?:\\s*[-–]\\s*\\d{1,2})?\\s+${MONTH},?\\s+\\d{4}|\\d{4}-\\d{2}-\\d{2}|${MONTH}\\s+\\d{4})`,
  "i",
);

/** The page's lines: each run of visible text in one block, a `<br>` starting a new one. */
export function findLines(stream: Stream, visible: Visible): Line[] {
  const blockOf = new Map<Element, Element>();
  const block = (element: Element): Element => {
    let found = blockOf.get(element);
    if (found !== undefined) return found;
    let at: Element = element;
    while (
      at !== document.body &&
      at.parentElement !== null &&
      INLINE.has(getComputedStyle(at).display)
    ) {
      at = at.parentElement;
    }
    found = at;
    blockOf.set(element, found);
    return found;
  };
  const walker = document.createTreeWalker(
    document.body,
    NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT,
    {
      acceptNode: (node) =>
        node.nodeType === Node.ELEMENT_NODE &&
        (node as Element).matches("script, style, noscript, template")
          ? NodeFilter.FILTER_REJECT
          : NodeFilter.FILTER_ACCEPT,
    },
  );
  const lines: Line[] = [];
  let last: Element | null = null;
  let breakPending = true;
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if ((node as Element).localName === "br") breakPending = true;
      continue;
    }
    const parent = node.parentElement;
    const own = stream.indexes.get(node as Text);
    if (parent === null || own === undefined || !visible(parent)) continue;
    let first = -1;
    let end = -1;
    for (const index of own) {
      if (index < 0 || stream.text[index] === " ") continue;
      if (first < 0) first = index;
      end = index + 1;
    }
    if (first < 0) continue;
    const at = block(parent);
    if (breakPending || at !== last) {
      lines.push({ start: first, end, element: at });
      breakPending = false;
      last = at;
    } else {
      lines[lines.length - 1].end = end;
    }
  }
  return lines;
}

/** A site's menu or a table of contents: navigation that isn't a breadcrumb and holds more
 * links than a section's navigation does. */
function inMenu(element: Element): boolean {
  const nav = element.closest("nav, [role=navigation]");
  if (nav === null) return false;
  const label = `${names(nav)} ${nav.getAttribute("aria-label") ?? ""}`;
  if (/breadcrumb/i.test(label)) return false;
  return (
    /(^|[-_ ])toc([-_ ]|$)|contents/i.test(label) ||
    nav.querySelectorAll("a").length > SECTION_NAV_LINKS
  );
}

/** The element and up to three of its ancestors. */
function near(element: Element): Element[] {
  const out: Element[] = [];
  for (
    let at: Element | null = element;
    at !== null && out.length < 4 && at !== document.body;
    at = at.parentElement
  ) {
    out.push(at);
  }
  return out;
}

/** The headline and section label around the body's pieces, as header pieces found on the
 * page, or the title as an item to read without a highlight when the page doesn't show it. A
 * body piece found to be the headline takes its role. */
export function findHeader(
  stream: Stream,
  lines: Line[],
  body: Piece[],
  meta: Meta,
): { header: Piece[]; unplaced: Item[] } {
  const header: Piece[] = [];
  const unplaced: Item[] = [];
  const kept = body.filter((p) => p.rule === undefined && !p.hidden);
  if (kept.length === 0) return { header, unplaced };
  const textOf = (line: Line) => stream.text.slice(line.start, line.end);
  const lineAsPiece = (line: Line, role: Role): Piece => ({
    start: line.start,
    end: line.end,
    role,
    text: textOf(line),
    source: line.element,
  });
  const lineAt = (offset: number) => {
    const index = lines.findIndex((line) => line.end > offset);
    return index < 0 ? lines.length : index;
  };
  // The headline: a line matching the title just above the body, or one of the body's own first
  // pieces (Readability sometimes starts its body with the page's header).
  const bodyLine = lineAt(kept[0].start);
  let headline = -1;
  const title = meta.title ?? "";
  for (let i = bodyLine - 1; i >= Math.max(0, bodyLine - 60) && title !== ""; i--) {
    if (similar(textOf(lines[i]), title)) {
      headline = i;
      break;
    }
  }
  let headlineIsPiece = false;
  const titled =
    title === "" ? -1 : kept.slice(0, 4).findIndex((piece) => similar(piece.text, title));
  if (headline < 0 && titled >= 0) {
    kept[titled].role = "headline";
    headlineIsPiece = true;
    headline = lineAt(kept[titled].start);
  }
  // Or a line among those first pieces that Readability dropped as a repeat of the title.
  if (headline < 0 && title !== "") {
    const prose = kept.slice(0, 8).find((piece) => words(piece.text) >= 20);
    const until = prose === undefined ? bodyLine + 15 : lineAt(prose.start);
    for (let i = bodyLine + 1; i < Math.min(until, bodyLine + 15, lines.length); i++) {
      if (similar(textOf(lines[i]), title)) {
        headline = i;
        break;
      }
    }
  }
  // Or the nearest h1 above the body.
  if (headline < 0) {
    for (let i = bodyLine - 1; i >= Math.max(0, bodyLine - 60); i--) {
      if (lines[i].element.closest("h1") !== null) {
        headline = i;
        break;
      }
    }
  }
  // Or the body's first piece, when it is an h1: a page whose title names only the site.
  if (headline < 0 && stream.nodes[kept[0].start].parentElement?.closest("h1") != null) {
    kept[0].role = "headline";
    headlineIsPiece = true;
    headline = bodyLine;
  }
  if (headline >= 0 && !headlineIsPiece) header.push(lineAsPiece(lines[headline], "headline"));
  if (headline < 0 && title !== "") unplaced.push({ role: "headline", text: collapse(title) });
  // The section label: a short line just above the headline, in a link or a kicker's class.
  if (headline > 0) {
    const line = lines[headline - 1];
    const text = textOf(line);
    if (
      words(text) <= 5 &&
      text.length <= 40 &&
      !/[.!?]$/.test(text) &&
      !DATE.test(text) &&
      !inMenu(line.element) &&
      (line.element.closest("a") !== null || near(line.element).some((e) => KICKER.test(names(e))))
    ) {
      header.push(lineAsPiece(line, "section"));
    }
  }
  return { header, unplaced };
}
```

`page/sentences.ts`: an unplaced sentence has no range

```diff
diff --git a/page/sentences.ts b/page/sentences.ts
index 4a3daff..c567fc2 100644
--- a/page/sentences.ts
+++ b/page/sentences.ts
@@ -47,9 +47,11 @@ export function locateSentences(blocks: Block[]): Located[] {
   return sentences;
 }
 
-/** The sentence's range on the page: from its first character to the end of its last. */
-export function rangeOf(blocks: Block[], sentence: Located): Range {
+/** The sentence's range on the page, from its first character to the end of its last, or
+ * undefined when its block isn't on the page. */
+export function rangeOf(blocks: Block[], sentence: Located): Range | undefined {
   const { nodes, offsets } = blocks[sentence.block];
+  if (nodes.length === 0) return undefined;
   const range = document.createRange();
   range.setStart(nodes[sentence.start], offsets[sentence.start]);
   range.setEnd(nodes[sentence.end - 1], offsets[sentence.end - 1] + 1);
```

`page/main.ts`: a sentence whose block has no nodes is sent as unplaced

```diff
diff --git a/page/main.ts b/page/main.ts
index 949c9a1..46caa05 100644
--- a/page/main.ts
+++ b/page/main.ts
@@ -40,7 +40,13 @@ const lector: LectorPage = {
     blocks = extract();
     sentences = locateSentences(blocks);
     highlighted = -1;
-    return { sentences: sentences.map((sentence) => ({ t: sentence.text, p: sentence.block })) };
+    return {
+      sentences: sentences.map((sentence) =>
+        blocks[sentence.block].nodes.length === 0
+          ? { t: sentence.text, p: sentence.block, unplaced: true }
+          : { t: sentence.text, p: sentence.block },
+      ),
+    };
   },
   tick(state) {
     show(state.cur);
```

`page/extract.ts`: pieces have roles; the header finder runs after the rules; a section label is skipped; an unplaced title is read first

```diff
diff --git a/page/extract.ts b/page/extract.ts
index 76928e4..d919051 100644
--- a/page/extract.ts
+++ b/page/extract.ts
@@ -1,11 +1,22 @@
-// Finds the article's body. Readability reads a copy of the page and keeps the article's text,
-// and each piece of that text is found again in what the live page shows, so it is read and
-// highlighted where it is. Named rules skip what isn't read. The live page is only read:
-// Readability changes the document it is given, so it gets a copy.
+// Finds what is read on the page. Readability reads a copy of the page and keeps the article's
+// text, and each piece of that text is found again in what the live page shows, so it is read
+// and highlighted where it is. Named rules skip what isn't read, and the header finder adds the
+// headline. The live page is only read: Readability changes the document it is given, so it
+// gets a copy.
 
 import { Readability } from "@mozilla/readability";
 import { align } from "./align";
-import { isProse, names, type Piece, PROSE_WORDS, RELATED, words } from "./pieces";
+import { findHeader, findLines } from "./header";
+import {
+  type Item,
+  isProse,
+  names,
+  type Piece,
+  PROSE_WORDS,
+  RELATED,
+  similar,
+  words,
+} from "./pieces";
 import { skip } from "./skip";
 import {
   buildStream,
@@ -18,7 +29,8 @@ import {
 } from "./stream";
 
 /** A block's text as the page shows it, whitespace collapsed, and the text node and offset
- * behind each of its characters. */
+ * behind each of its characters. A block with no nodes isn't on the page, and is read without
+ * a highlight. */
 export interface Block {
   text: string;
   nodes: Text[];
@@ -58,20 +70,6 @@ const BESIDE = "nav, aside, footer, [role=navigation], [role=complementary]";
 
 const tokens = (text: string): string[] => text.match(/[\p{L}\p{N}]+/gu) ?? [];
 
-/** Whether two lines of text say the same, or one starts the other, ignoring case, quote marks
- * and closing punctuation. */
-function similar(a: string, b: string): boolean {
-  const norm = (text: string) =>
-    collapse(text)
-      .toLowerCase()
-      .replace(/['"‘’“”]/g, "")
-      .replace(/[\s.:;,!?]+$/, "");
-  const x = norm(a);
-  const y = norm(b);
-  if (x === "" || y === "") return false;
-  return x === y || (x.length > 15 && y.startsWith(x)) || (y.length > 15 && x.startsWith(y));
-}
-
 /** Whether an element sits in comments, related links, a footer or navigation. */
 function besideArticle(element: Element): boolean {
   for (let at: Element | null = element; at !== null && at !== document.body; ) {
@@ -144,7 +142,7 @@ function readArticle() {
   return new Readability<Element>(copy, { serializer: (node) => node as Element }).parse();
 }
 
-/** The article's body as blocks, in page order. */
+/** What is read on the page, as blocks in reading order. */
 export function extract(): Block[] {
   if (document.body === null) return [];
   const article = readArticle();
@@ -160,7 +158,7 @@ export function extract(): Block[] {
     if (at < 0) return null;
     const { text, element } = found[i];
     const end = shown.map[at + text.length - 1] + 1;
-    return { start: shown.map[at], end, text, source: element };
+    return { start: shown.map[at], end, text, role: "body", source: element };
   });
   placeHidden(found, pieces, stream);
   recoverCut(found, pieces, shown, stream, visible);
@@ -170,19 +168,19 @@ export function extract(): Block[] {
   body = withRestoredHeadings(body, shown, stream, visible, article.title);
   const lives = body.map((piece) => stream.nodes[piece.start].parentElement ?? document.body);
   skip(body, lives, commonAncestor(lives));
-  const blocks: Block[] = [];
-  for (const piece of body) {
-    if (piece.hidden || piece.rule !== undefined) continue;
-    const [from, to] = shownSpan(shown, piece.start, piece.end);
-    if (from === to) continue;
-    const at = shown.map.slice(from, to);
-    blocks.push({
-      text: shown.text.slice(from, to),
-      nodes: at.map((index) => stream.nodes[index]),
-      offsets: at.map((index) => stream.offsets[index]),
-    });
+  const { header, unplaced } = findHeader(stream, findLines(stream, visible), body, article);
+  const placed: Item[] = [];
+  for (const piece of [...body, ...header]) {
+    // A section label is found so it isn't taken for the headline, but it isn't read: it is
+    // the site's filing, not the article.
+    if (piece.role === "section") piece.rule ??= "section label";
+    if (piece.rule === undefined && !piece.hidden) {
+      placed.push({ role: piece.role, text: piece.text, at: [piece.start, piece.end] });
+    }
   }
-  return blocks;
+  // A title the page doesn't show is read first.
+  placed.sort((a, b) => (a.at?.[0] ?? 0) - (b.at?.[0] ?? 0));
+  return blocksOf([...unplaced, ...placed], shown, stream);
 }
 
 /** The element holding all of these, or null when there are none. */
@@ -194,6 +192,27 @@ function commonAncestor(elements: Element[]): Element | null {
   return container;
 }
 
+/** Each item as a block of what shows of it on the page, or of its text alone when it isn't on
+ * the page. */
+function blocksOf(items: Item[], shown: Shown, stream: Stream): Block[] {
+  const blocks: Block[] = [];
+  for (const item of items) {
+    if (item.at === undefined) {
+      blocks.push({ text: item.text, nodes: [], offsets: [] });
+      continue;
+    }
+    const [from, to] = shownSpan(shown, item.at[0], item.at[1]);
+    if (from === to) continue;
+    const at = shown.map.slice(from, to);
+    blocks.push({
+      text: shown.text.slice(from, to),
+      nodes: at.map((index) => stream.nodes[index]),
+      offsets: at.map((index) => stream.offsets[index]),
+    });
+  }
+  return blocks;
+}
+
 /** Where the nearest placed pieces before and after piece i end and start. */
 function between(pieces: (Piece | null)[], i: number, length: number): [number, number] {
   const after = pieces.slice(0, i).findLast((piece) => piece !== null)?.end ?? 0;
@@ -213,7 +232,7 @@ function placeHidden(found: Run[], pieces: (Piece | null)[], stream: Stream): vo
     const at = stream.text.indexOf(text, after);
     if (at >= 0 && at + text.length <= before) {
       const end = at + text.length;
-      pieces[i] = { start: at, end, text, source: element, hidden: true };
+      pieces[i] = { start: at, end, text, role: "body", source: element, hidden: true };
     }
   });
 }
@@ -249,7 +268,7 @@ function recoverCut(
     let k = 0;
     for (const word of tokens(text)) if (k < wanted.length && word === wanted[k]) k++;
     if (wanted.length > 0 && k === wanted.length) {
-      pieces[i] = { start: span[0], end: span[1], text, source: element };
+      pieces[i] = { start: span[0], end: span[1], text, role: "body", source: element };
     }
   });
 }
@@ -272,7 +291,7 @@ function describedInstead(
   const start = shown.map[at];
   const end = shown.map[at + description.length - 1] + 1;
   const source = stream.nodes[start].parentElement ?? document.body;
-  return [{ start, end, text: description, source }];
+  return [{ start, end, text: description, role: "body", source }];
 }
 
 /** Puts added pieces among the body's, in page order. */
@@ -330,7 +349,7 @@ function withContinuedBody(body: Piece[], stream: Stream, visible: Visible): Pie
       const at = stream.text.indexOf(run.text, cursor);
       if (at < 0 || at + run.text.length > span[1]) continue;
       cursor = at + run.text.length;
-      added.push({ start: at, end: cursor, text: run.text, source: run.element });
+      added.push({ start: at, end: cursor, text: run.text, role: "body", source: run.element });
     }
   }
   return merged(body, added);
@@ -372,7 +391,7 @@ function withRestoredHeadings(
       0,
     );
     if (linked >= 0.8 * words(text) || (title != null && similar(text, title))) continue;
-    candidates.push({ start: span[0], end: span[1], text, source: heading });
+    candidates.push({ start: span[0], end: span[1], text, role: "body", source: heading });
   }
   // Shown words in the stream span [from, to) that no candidate holds.
   const gapWords = (from: number, to: number) => {
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`
Expected: `444 passed, 1 xfailed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `68 files already formatted` (scratch 67, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 16 files … No fixes applied.`

- [x] **Step 5: Commit (owner)** — `Read the headline, and the title without a highlight when the page doesn't show it`

## Task 4: The standfirst, byline and date

Between the headline and the body's first prose, the header finder finds the standfirst (a block named like one, or a short sentence on the line right after the headline), the byline (ranked by how surely it is one, and widened to its author box) and the date (a `<time>`, or a date-shaped run). A byline and date above the headline are read after it. Failing those, a "By" line inside the article is read where it stands, and otherwise Readability's byline and published time are read with the header, unplaced. A header item over several lines with nothing between them is read a line to a sentence in one paragraph (decision 5), so a sentence's `p` is now its block's paragraph rather than its block.

- [x] **Step 1: Write the failing tests.** `tests/page/fixtures/header.html`: the header outside `<article>`, with a section label, a standfirst, a byline over two lines and a `<time>` (new):

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>The orchard that came back | Valley News</title>
  </head>
  <body>
    <nav><a href="/">Valley News</a> <a href="/science">Science</a> <a href="/food">Food</a></nav>
    <header class="story-header">
      <div class="story-kicker"><a href="/science">Science</a></div>
      <h1>The orchard that came back</h1>
      <p class="story-dek">Forty old trees, a team of volunteers and three hard winters.</p>
      <div class="story-author"><div>Mina Okafor</div><div>Orchards reporter</div></div>
      <time datetime="2026-11-12">12 November 2026</time>
    </header>
    <article>
      <p>The orchard on the hill was planted in 1961 by a farmer who wanted apples that would
        keep through the winter, and most of his trees are still standing today.</p>
      <p>Nobody pruned the trees for thirty years, so the branches grew long and tangled, and the
        crop got smaller every autumn until the trust took the orchard over.</p>
      <p>By the third autumn the orchard gave more fruit than the trust could sell, and the rest
        went to the school, the shop and anyone who knocked on the gate.</p>
    </article>
  </body>
</html>
```

`tests/page/fixtures/header-above.html`: the byline and date above the headline. The description in its `<head>` matters: without one, Readability's excerpt is the first paragraph, which the standfirst rule then takes (see Review focus) (new):

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Pears on the valley wall</title>
    <meta name="description" content="Who planted the pears, and who owns them now.">
  </head>
  <body>
    <main>
      <div class="post-meta">
        <span class="post-author">By Ada Park</span>
        <span class="post-date">March 3, 2026</span>
      </div>
      <h1>Pears on the valley wall</h1>
      <div class="post-body">
        <p>The pears along the valley wall were planted by monks, or so the story goes, though
          nobody has found a record of it, and the trees themselves are not that old, which the
          village historian points out to anyone who will listen.</p>
        <p>What is certain is that they fruit every year, wall or no wall, and that the village
          has argued about who owns them for as long as anyone can remember.</p>
      </div>
    </main>
  </body>
</html>
```

`tests/page/fixtures/article.html`: an author and a publication time in the metadata only, and a description for the same reason as above

```diff
diff --git a/tests/page/fixtures/article.html b/tests/page/fixtures/article.html
index ccd2493..2c5520d 100644
--- a/tests/page/fixtures/article.html
+++ b/tests/page/fixtures/article.html
@@ -3,6 +3,9 @@
   <head>
     <meta charset="utf-8">
     <title>The Quiet Orchard</title>
+    <meta name="description" content="Forty trees in an abandoned orchard still bear fruit.">
+    <meta name="author" content="Mina Okafor">
+    <meta property="article:published_time" content="2026-11-12T09:00:00Z">
   </head>
   <body>
     <div class="cookie-banner"><p>We use cookies to improve your experience. Accept them all?</p></div>
```

`tests/page/test_page_script.py`: four header tests, and the article fixture's count back to 17

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
index 040d5cd..ca94946 100644
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -131,7 +131,7 @@ def test_init_on_the_article_gives_its_contract_example(page: Page) -> None:
     assert page.evaluate("window.__lector.token") == TOKEN
 
 
-@pytest.mark.parametrize(("fixture", "count"), [("article.html", 15), ("no-article.html", 7)])
+@pytest.mark.parametrize(("fixture", "count"), [("article.html", 17), ("no-article.html", 7)])
 def test_init_answers_meet_the_python_contract(page: Page, fixture: str, count: int) -> None:
     open_fixture(page, fixture)
     inject(page)
@@ -347,6 +347,41 @@ def test_sections_after_the_article_are_skipped(page: Page) -> None:
     ]
 
 
+def test_the_header_outside_the_article_is_read_before_it(page: Page) -> None:
+    """The headline, standfirst, byline and date sit above the article element, and the
+    section label above the headline isn't read."""
+    open_fixture(page, "header.html")
+    inject(page)
+    assert paragraphs(init(page))[:4] == [
+        "The orchard that came back",
+        "Forty old trees, a team of volunteers and three hard winters.",
+        "Mina Okafor Orchards reporter",
+        "12 November 2026",
+    ]
+
+
+def test_a_byline_over_two_lines_is_a_sentence_a_line_in_one_paragraph(page: Page) -> None:
+    """The name and the job are in boxes of their own, with nothing between them in the page's
+    text, so read as one they would run together as "OkaforOrchards"."""
+    open_fixture(page, "header.html")
+    inject(page)
+    sentences = init(page)["sentences"]
+    assert [(s["t"], s["p"]) for s in sentences[2:4]] == [
+        ("Mina Okafor", 2),
+        ("Orchards reporter", 2),
+    ]
+
+
+def test_a_byline_and_date_above_the_headline_are_read_after_it(page: Page) -> None:
+    open_fixture(page, "header-above.html")
+    inject(page)
+    assert paragraphs(init(page))[:3] == [
+        "Pears on the valley wall",
+        "By Ada Park",
+        "March 3, 2026",
+    ]
+
+
 def test_a_title_the_page_does_not_show_is_read_first_with_nothing_highlighted(
     page: Page,
 ) -> None:
@@ -360,6 +395,16 @@ def test_a_title_the_page_does_not_show_is_read_first_with_nothing_highlighted(
     assert highlighted(page) == []
 
 
+def test_a_byline_and_date_only_in_the_metadata_are_read_after_the_headline(page: Page) -> None:
+    open_fixture(page, "article.html")
+    inject(page)
+    sentences = init(page)["sentences"]
+    assert sentences[1:3] == [
+        {"t": "Mina Okafor", "p": 1, "unplaced": True},
+        {"t": "November 12, 2026", "p": 2, "unplaced": True},
+    ]
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
```

`tests/contract/init-answer.json`: the metadata's byline and date, unplaced, after the headline

```diff
diff --git a/tests/contract/init-answer.json b/tests/contract/init-answer.json
index fb18af1..1033c0e 100644
--- a/tests/contract/init-answer.json
+++ b/tests/contract/init-answer.json
@@ -1,19 +1,21 @@
 {
   "sentences": [
     { "t": "The Quiet Orchard", "p": 0 },
-    { "t": "How an old orchard came back", "p": 1 },
-    { "t": "Dr. Ada Park walked the rows at dawn.", "p": 2 },
-    { "t": "She counted forty trees that still bore fruit.", "p": 2 },
-    { "t": "Mr. Lee had planted them in 1961, when the valley was still farmland.", "p": 3 },
-    { "t": "Most of his neighbours sold up long ago.", "p": 3 },
-    { "t": "The soil was tired, not dead.", "p": 4 },
-    { "t": "Park said so in her first report.", "p": 4 },
-    { "t": "What grows there now", "p": 5 },
-    { "t": "Russets, which keep until spring.", "p": 6 },
-    { "t": "Bramleys for cooking.", "p": 7 },
-    { "t": "They need a long season!", "p": 7 },
-    { "t": "Nobody plants an orchard for themselves.", "p": 8 },
-    { "t": "Is that why it lasts?", "p": 9 },
-    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 10 }
+    { "t": "Mina Okafor", "p": 1, "unplaced": true },
+    { "t": "November 12, 2026", "p": 2, "unplaced": true },
+    { "t": "How an old orchard came back", "p": 3 },
+    { "t": "Dr. Ada Park walked the rows at dawn.", "p": 4 },
+    { "t": "She counted forty trees that still bore fruit.", "p": 4 },
+    { "t": "Mr. Lee had planted them in 1961, when the valley was still farmland.", "p": 5 },
+    { "t": "Most of his neighbours sold up long ago.", "p": 5 },
+    { "t": "The soil was tired, not dead.", "p": 6 },
+    { "t": "Park said so in her first report.", "p": 6 },
+    { "t": "What grows there now", "p": 7 },
+    { "t": "Russets, which keep until spring.", "p": 8 },
+    { "t": "Bramleys for cooking.", "p": 9 },
+    { "t": "They need a long season!", "p": 9 },
+    { "t": "Nobody plants an orchard for themselves.", "p": 10 },
+    { "t": "Is that why it lasts?", "p": 11 },
+    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 12 }
   ]
 }
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/page/test_page_script.py tests/safari -q`
Expected: 8 failed, 110 passed: the four header tests, and the contract example, its count, the tick test and the bridge test, which now hold the metadata's byline and date.

- [x] **Step 3: Implement.** `page/header.ts`: the standfirst, the byline and the date, above the headline or from the metadata, and the reading order

```diff
diff --git a/page/header.ts b/page/header.ts
index 5dea119..64a2a1d 100644
--- a/page/header.ts
+++ b/page/header.ts
@@ -1,9 +1,10 @@
-// The header finder: the headline near the top of the article, found in the page's visible
-// lines, and the section label just above it, found so it isn't taken for the headline. A title
-// the page doesn't show is read without a highlight.
+// The header finder: the headline, the standfirst, the byline and the date near the top of the
+// article, found in the page's visible lines, and the section label just above the headline,
+// found so it isn't taken for the headline. What the page's metadata names but the page doesn't
+// show is read without a highlight.
 
 import { type Item, names, type Piece, type Role, similar, words } from "./pieces";
-import { collapse, type Stream } from "./stream";
+import { collapse, type Stream, spanOf } from "./stream";
 
 /** A run of visible text in one block, as the page shows it: a line of the page. */
 export interface Line {
@@ -15,11 +16,25 @@ export interface Line {
 /** What Readability read from the page's metadata. */
 export interface Meta {
   title?: string | null;
+  byline?: string | null;
+  excerpt?: string | null;
+  publishedTime?: string | null;
 }
 
 type Visible = (element: Element | null) => boolean;
 
+// The shown text between two stream offsets, a space between lines.
+type ShownText = (start: number, end: number) => string;
+
 const KICKER = /kicker|eyebrow|section|categor|rubric|label|topic|overline|flag|(^|[-_ ])tag/i;
+// "dek" not followed by a letter: "article-dek", and "ContentHeaderDek" as well.
+const STANDFIRST =
+  /dek(?![a-z])|standfirst|subtitle|subhead|summary|description|excerpt|lede|intro|strap/i;
+const BYLINE = /byline|author|contributor|writer|posted-?by/i;
+const AUTHOR = "[rel=author], [itemprop=author]";
+const CONTROL = "button, [role=button], select, input";
+// A control's label, which a byline box can hold besides the name.
+const CONTROL_TEXT = /^(share|save|follow|print|listen|bookmark|subscribe|show more)\b/i;
 const INLINE = new Set([
   "inline",
   "inline-block",
@@ -30,6 +45,8 @@ const INLINE = new Set([
 ]);
 // A site's menu holds more links than a section's navigation does.
 const SECTION_NAV_LINKS = 15;
+// A byline or byline box is no longer than this.
+const BYLINE_CHARACTERS = 160;
 const MONTH =
   "(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\\.?";
 const DATE = new RegExp(
@@ -125,9 +142,112 @@ function near(element: Element): Element[] {
   return out;
 }
 
-/** The headline and section label around the body's pieces, as header pieces found on the
- * page, or the title as an item to read without a highlight when the page doesn't show it. A
- * body piece found to be the headline takes its role. */
+const namedAuthor = (element: Element) => BYLINE.test(names(element)) || element.matches(AUTHOR);
+
+/** How surely a line near the headline is a byline: 2 when it starts "By", or it or its parent
+ * is named as an author, or it is mostly the byline Readability found; 1 when only an element
+ * further out is (a byline box holding share buttons as well); 0 when nothing says so. */
+function bylineStrength(stream: Stream, unit: Line, byline: string | null): number {
+  const text = stream.text.slice(unit.start, unit.end);
+  if (text.length > BYLINE_CHARACTERS || CONTROL_TEXT.test(text)) return 0;
+  const own = [unit.element, unit.element.parentElement].filter((e) => e !== null);
+  if (
+    /^by(\s|:|$)/i.test(text) ||
+    own.some(namedAuthor) ||
+    unit.element.querySelector(AUTHOR) !== null ||
+    (byline !== null &&
+      byline.length < 80 &&
+      text.includes(byline) &&
+      byline.length >= 0.5 * text.length)
+  ) {
+    return 2;
+  }
+  return near(unit.element).some(namedAuthor) ? 1 : 0;
+}
+
+/** The byline's extent: the outermost author-named element around the line (up to four levels)
+ * that holds no date, control or more than BYLINE_CHARACTERS, so "By" and the name in elements of
+ * their own, or a name and the writer's job, are read as one byline. It starts before the line
+ * only to take in a "By". */
+function bylineBox(stream: Stream, unit: Line, shown: ShownText): [number, number] | null {
+  let box: [number, number] | null = null;
+  for (const e of near(unit.element)) {
+    if (!namedAuthor(e)) continue;
+    if (e.querySelector(`time, ${CONTROL}`) !== null || e.closest(CONTROL) !== null) continue;
+    const span = spanOf(stream, e);
+    if (
+      span === null ||
+      span[1] - span[0] > BYLINE_CHARACTERS ||
+      DATE.test(stream.text.slice(span[0], span[1]))
+    ) {
+      continue;
+    }
+    if (span[0] <= unit.start && span[1] >= unit.end) box = span;
+  }
+  if (box !== null && box[0] < unit.start && !/^by:?$/i.test(shown(box[0], unit.start))) {
+    box = [unit.start, box[1]];
+  }
+  return box;
+}
+
+/** The byline and the date in a line near the headline, either or both. A byline needs at
+ * least `minStrength` (see bylineStrength). */
+function bylineAndDate(
+  stream: Stream,
+  unit: Line,
+  byline: string | null,
+  minStrength: number,
+  shown: ShownText,
+): Piece[] {
+  const text = stream.text.slice(unit.start, unit.end);
+  if (text.length > BYLINE_CHARACTERS) return [];
+  const out: Piece[] = [];
+  let date: [number, number] | null = null;
+  const time = unit.element.closest("time") ?? unit.element.querySelector("time");
+  if (time !== null) {
+    const span = spanOf(stream, time);
+    if (span !== null && span[0] >= unit.start && span[1] <= unit.end) date = span;
+  }
+  if (date === null) {
+    const match = DATE.exec(text);
+    if (match !== null) {
+      date = [unit.start + match.index, unit.start + match.index + match[0].length];
+    }
+  }
+  if (minStrength > 0 && bylineStrength(stream, unit, byline) >= minStrength) {
+    // The byline is its box, or else the line without its date, trimmed of separators.
+    const box = date === null ? bylineBox(stream, unit, shown) : null;
+    let start = box?.[0] ?? unit.start;
+    let end = box?.[1] ?? unit.end;
+    if (date !== null) {
+      if (date[0] - unit.start > unit.end - date[1]) end = date[0];
+      else start = date[1];
+    }
+    while (start < end && /[\s·|•,–—-]/.test(stream.text[start])) start++;
+    while (end > start && /[\s·|•,–—-]/.test(stream.text[end - 1])) end--;
+    // "By Jane Doe on 1 May": the word joining the byline to its date.
+    const joiner = /\s+(on|at|posted|published|updated)$/i.exec(stream.text.slice(start, end));
+    if (joiner !== null) end -= joiner[0].length;
+    if (/\p{L}/u.test(stream.text.slice(start, end))) {
+      out.push({ start, end, role: "byline", text: shown(start, end), source: unit.element });
+    }
+  }
+  if (date !== null) {
+    const [start, end] = date;
+    out.push({
+      start,
+      end,
+      role: "date",
+      text: stream.text.slice(start, end),
+      source: unit.element,
+    });
+  }
+  return out;
+}
+
+/** The header around the body's pieces: header pieces found on the page, and items the
+ * metadata names that the page doesn't show. A body piece found to be a header item takes its
+ * role, and one the header items hold most of is skipped as "header". */
 export function findHeader(
   stream: Stream,
   lines: Line[],
@@ -146,13 +266,20 @@ export function findHeader(
     text: textOf(line),
     source: line.element,
   });
+  const shown: ShownText = (start, end) =>
+    collapse(
+      lines
+        .filter((line) => line.end > start && line.start < end)
+        .map((line) => stream.text.slice(Math.max(line.start, start), Math.min(line.end, end)))
+        .join(" "),
+    );
   const lineAt = (offset: number) => {
     const index = lines.findIndex((line) => line.end > offset);
     return index < 0 ? lines.length : index;
   };
   // The headline: a line matching the title just above the body, or one of the body's own first
   // pieces (Readability sometimes starts its body with the page's header).
-  const bodyLine = lineAt(kept[0].start);
+  let bodyLine = lineAt(kept[0].start);
   let headline = -1;
   const title = meta.title ?? "";
   for (let i = bodyLine - 1; i >= Math.max(0, bodyLine - 60) && title !== ""; i--) {
@@ -161,12 +288,14 @@ export function findHeader(
       break;
     }
   }
+  let firstBody = 0;
   let headlineIsPiece = false;
   const titled =
     title === "" ? -1 : kept.slice(0, 4).findIndex((piece) => similar(piece.text, title));
   if (headline < 0 && titled >= 0) {
     kept[titled].role = "headline";
     headlineIsPiece = true;
+    firstBody = titled + 1;
     headline = lineAt(kept[titled].start);
   }
   // Or a line among those first pieces that Readability dropped as a repeat of the title.
@@ -176,6 +305,8 @@ export function findHeader(
     for (let i = bodyLine + 1; i < Math.min(until, bodyLine + 15, lines.length); i++) {
       if (similar(textOf(lines[i]), title)) {
         headline = i;
+        const after = kept.findIndex((piece) => piece.start >= lines[i].end);
+        firstBody = after < 0 ? kept.length : after;
         break;
       }
     }
@@ -193,6 +324,7 @@ export function findHeader(
   if (headline < 0 && stream.nodes[kept[0].start].parentElement?.closest("h1") != null) {
     kept[0].role = "headline";
     headlineIsPiece = true;
+    firstBody = 1;
     headline = bodyLine;
   }
   if (headline >= 0 && !headlineIsPiece) header.push(lineAsPiece(lines[headline], "headline"));
@@ -212,5 +344,187 @@ export function findHeader(
       header.push(lineAsPiece(line, "section"));
     }
   }
+  // Between the headline and the body: the standfirst, the byline and the date. Readability
+  // sometimes starts its body with them, so its first few pieces are looked at too.
+  if (firstBody < kept.length) bodyLine = lineAt(kept[firstBody].start);
+  // The header ends at the first piece of real prose, so header lines Readability dropped
+  // among header pieces it kept (a byline between its standfirst and its date) are looked at
+  // too.
+  const prose = kept.slice(firstBody, firstBody + 4).find((piece) => words(piece.text) >= 20);
+  const headerEnd = prose === undefined ? bodyLine : Math.max(bodyLine, lineAt(prose.start));
+  const units: Line[] = [];
+  const from = headline >= 0 ? headline + 1 : Math.max(0, bodyLine - 15);
+  for (let i = from; i < headerEnd && i < from + 15; i++) {
+    const line = lines[i];
+    if (line.element.closest("figure, figcaption, nav") !== null) continue;
+    // A line a kept piece holds whole is looked at as that piece.
+    if (i >= bodyLine && kept.some((p) => p.start <= line.start && p.end >= line.end)) continue;
+    units.push(line);
+  }
+  // Readability sometimes keeps only the end of the body's first line ("on 28 July" from "By
+  // Jane Doe on 28 July"), so that line is looked at whole too.
+  if (
+    firstBody < kept.length &&
+    bodyLine < lines.length &&
+    lines[bodyLine].start < kept[firstBody].start &&
+    headline < bodyLine
+  ) {
+    units.push(lines[bodyLine]);
+  }
+  // The pieces Readability kept around the headline: any before it (a date above it, say) and
+  // the first few after it.
+  const leading = [
+    ...kept.slice(0, firstBody).filter((piece) => piece.role !== "headline"),
+    ...kept.slice(firstBody, firstBody + 4),
+  ];
+  let standfirst = false;
+  const has = (role: Role) =>
+    header.some((p) => p.role === role) ||
+    body.some((p) => p.role === role && (p.rule === undefined || p.rule === "header"));
+  // A line that is surely a byline wins over one that is only inside a byline box.
+  const minStrength = units.some((unit) => bylineStrength(stream, unit, meta.byline ?? null) === 2)
+    ? 2
+    : 1;
+  const consider = (unit: Line, piece: Piece | null, afterHeadline: boolean, first: boolean) => {
+    const text = stream.text.slice(unit.start, unit.end);
+    // A piece the header items found already hold is read as them.
+    if (piece !== null) {
+      const held = header.reduce(
+        (sum, p) => sum + Math.max(0, Math.min(p.end, unit.end) - Math.max(p.start, unit.start)),
+        0,
+      );
+      if (held > 0 && held >= 0.6 * (unit.end - unit.start)) {
+        piece.rule = "header";
+        return;
+      }
+    }
+    // One byline and one date: the first found wins.
+    const found = bylineAndDate(stream, unit, meta.byline ?? null, minStrength, shown).filter(
+      (p) => !has(p.role),
+    );
+    // A body piece is taken as header only when the header items are most of it, so a
+    // paragraph that mentions a date stays a paragraph.
+    const covered = found.reduce((sum, p) => sum + p.end - p.start, 0);
+    if (found.length > 0 && (piece === null || covered >= 0.6 * (unit.end - unit.start))) {
+      if (piece !== null) {
+        // A body piece that is all byline and date becomes them.
+        piece.role = found[0].role;
+        if (found.length === 1 && found[0].start === unit.start && found[0].end === unit.end) {
+          return;
+        }
+        piece.rule = "header";
+      }
+      header.push(...found);
+      return;
+    }
+    // A short sentence on the line right after the headline is a standfirst too.
+    const dek = first && words(text) >= 3 && words(text) <= 40 && /[.!?]["”’)]?$/.test(text);
+    if (
+      !standfirst &&
+      text.length <= 400 &&
+      (dek ||
+        (words(text) >= 6 &&
+          (near(unit.element).some((e) => STANDFIRST.test(names(e))) ||
+            (meta.excerpt != null &&
+              meta.excerpt.length > 30 &&
+              similar(text.slice(0, 60), meta.excerpt.slice(0, 60))) ||
+            (piece === null && afterHeadline && unit.element.closest("h2") !== null))))
+    ) {
+      standfirst = true;
+      if (piece !== null) piece.role = "standfirst";
+      else
+        header.push({
+          start: unit.start,
+          end: unit.end,
+          role: "standfirst",
+          text,
+          source: unit.element,
+        });
+    }
+  };
+  units.forEach((unit, i) => {
+    consider(unit, null, i < 3, headline >= 0 && unit === lines[headline + 1]);
+  });
+  for (const piece of leading) {
+    const live = stream.nodes[piece.start].parentElement;
+    if (live === null) continue;
+    const unit = { start: piece.start, end: piece.end, element: live };
+    consider(unit, piece, false, headline >= 0 && lineAt(piece.start) === headline + 1);
+  }
+  // Some sites put the byline and date above the headline.
+  for (
+    let i = headline - 1;
+    i >= Math.max(0, headline - 4) && (!has("byline") || !has("date"));
+    i--
+  ) {
+    const line = lines[i];
+    if (line.element.closest("figure, figcaption, nav") !== null) continue;
+    if (header.some((p) => p.start === line.start)) continue;
+    header.push(
+      ...bylineAndDate(stream, line, meta.byline ?? null, 1, shown).filter((p) => !has(p.role)),
+    );
+  }
+  // A byline Readability took from elsewhere on the page is read where it stands when the line
+  // says "By" (an interview's "By Chloé Lula" at its end), but only inside the article: up to
+  // three lines past its last piece, so a related article's card further down isn't taken for
+  // it.
+  if (!has("byline") && meta.byline != null && headline >= 0) {
+    const want = collapse(meta.byline).toLowerCase();
+    const last = lineAt(kept[kept.length - 1].start);
+    for (const line of lines.slice(headline + 1, last + 4)) {
+      const text = textOf(line);
+      if (/^by:?\s+/i.test(text) && text.replace(/^by:?\s+/i, "").toLowerCase() === want) {
+        header.push(lineAsPiece(line, "byline"));
+        break;
+      }
+    }
+  }
+  // Otherwise the metadata's byline and date are read with the header, without a highlight.
+  if (!has("byline") && meta.byline != null && /\p{L}/u.test(meta.byline)) {
+    unplaced.push({ role: "byline", text: collapse(meta.byline) });
+  }
+  if (!has("date") && meta.publishedTime != null) {
+    const date = new Date(meta.publishedTime);
+    if (!Number.isNaN(date.getTime())) {
+      const text = date.toLocaleDateString("en-US", {
+        year: "numeric",
+        month: "long",
+        day: "numeric",
+        timeZone: "UTC",
+      });
+      unplaced.push({ role: "date", text });
+    }
+  }
   return { header, unplaced };
 }
+
+const ROLES: Role[] = ["section", "headline", "standfirst", "byline", "date", "body"];
+
+/** Placed items in page order, with the others put where a listener expects them: a byline or
+ * date above the headline after it, an unplaced headline first, and an unplaced byline or date
+ * after the last header item. */
+export function readOrder(placed: Item[], unplaced: Item[]): Item[] {
+  const out = [...placed].sort((a, b) => (a.at?.[0] ?? 0) - (b.at?.[0] ?? 0));
+  const headline = out.findIndex((item) => item.role === "headline");
+  const above = out
+    .slice(0, Math.max(0, headline))
+    .filter((item) => item.role === "byline" || item.role === "date");
+  for (const item of above) out.splice(out.indexOf(item), 1);
+  const moved = [...above, ...unplaced].sort(
+    (a, b) => ROLES.indexOf(a.role) - ROLES.indexOf(b.role),
+  );
+  for (const item of moved) {
+    if (item.role === "section") out.unshift(item);
+    else if (item.role === "headline") {
+      const at = out.findIndex((it) => it.role !== "section");
+      out.splice(at < 0 ? out.length : at, 0, item);
+    } else {
+      let at = 0;
+      out.forEach((it, i) => {
+        if (it.role !== "body") at = i + 1;
+      });
+      out.splice(at, 0, item);
+    }
+  }
+  return out;
+}
```

`page/main.ts`: a sentence's `p` is its block's paragraph

```diff
diff --git a/page/main.ts b/page/main.ts
index 46caa05..6b2265f 100644
--- a/page/main.ts
+++ b/page/main.ts
@@ -41,11 +41,12 @@ const lector: LectorPage = {
     sentences = locateSentences(blocks);
     highlighted = -1;
     return {
-      sentences: sentences.map((sentence) =>
-        blocks[sentence.block].nodes.length === 0
-          ? { t: sentence.text, p: sentence.block, unplaced: true }
-          : { t: sentence.text, p: sentence.block },
-      ),
+      sentences: sentences.map((sentence) => {
+        const { nodes, paragraph } = blocks[sentence.block];
+        return nodes.length === 0
+          ? { t: sentence.text, p: paragraph, unplaced: true }
+          : { t: sentence.text, p: paragraph };
+      }),
     };
   },
   tick(state) {
```

`page/extract.ts`: the reading order, and a header item over several lines read a line to a sentence in one paragraph

```diff
diff --git a/page/extract.ts b/page/extract.ts
index d919051..ab8a204 100644
--- a/page/extract.ts
+++ b/page/extract.ts
@@ -1,12 +1,12 @@
 // Finds what is read on the page. Readability reads a copy of the page and keeps the article's
 // text, and each piece of that text is found again in what the live page shows, so it is read
 // and highlighted where it is. Named rules skip what isn't read, and the header finder adds the
-// headline. The live page is only read: Readability changes the document it is given, so it
-// gets a copy.
+// headline, standfirst, byline and date around the body. The live page is only read:
+// Readability changes the document it is given, so it gets a copy.
 
 import { Readability } from "@mozilla/readability";
 import { align } from "./align";
-import { findHeader, findLines } from "./header";
+import { findHeader, findLines, type Line, readOrder } from "./header";
 import {
   type Item,
   isProse,
@@ -30,11 +30,13 @@ import {
 
 /** A block's text as the page shows it, whitespace collapsed, and the text node and offset
  * behind each of its characters. A block with no nodes isn't on the page, and is read without
- * a highlight. */
+ * a highlight. Blocks with the same paragraph, the lines of one header item, are skipped over
+ * together. */
 export interface Block {
   text: string;
   nodes: Text[];
   offsets: number[];
+  paragraph: number;
 }
 
 /** A run of text in one block of an article, and the element holding it. */
@@ -168,7 +170,8 @@ export function extract(): Block[] {
   body = withRestoredHeadings(body, shown, stream, visible, article.title);
   const lives = body.map((piece) => stream.nodes[piece.start].parentElement ?? document.body);
   skip(body, lives, commonAncestor(lives));
-  const { header, unplaced } = findHeader(stream, findLines(stream, visible), body, article);
+  const lines = findLines(stream, visible);
+  const { header, unplaced } = findHeader(stream, lines, body, article);
   const placed: Item[] = [];
   for (const piece of [...body, ...header]) {
     // A section label is found so it isn't taken for the headline, but it isn't read: it is
@@ -178,9 +181,7 @@ export function extract(): Block[] {
       placed.push({ role: piece.role, text: piece.text, at: [piece.start, piece.end] });
     }
   }
-  // A title the page doesn't show is read first.
-  placed.sort((a, b) => (a.at?.[0] ?? 0) - (b.at?.[0] ?? 0));
-  return blocksOf([...unplaced, ...placed], shown, stream);
+  return blocksOf(readOrder(placed, unplaced), lines, shown, stream);
 }
 
 /** The element holding all of these, or null when there are none. */
@@ -193,26 +194,57 @@ function commonAncestor(elements: Element[]): Element | null {
 }
 
 /** Each item as a block of what shows of it on the page, or of its text alone when it isn't on
- * the page. */
-function blocksOf(items: Item[], shown: Shown, stream: Stream): Block[] {
+ * the page. Each item is a paragraph of its own. A header item whose text runs over several of the page's lines with nothing between them (a byline's
+ * "By" on a line above the name) is a block for each line, in one paragraph, so the words
+ * either side of the break aren't read as one. The body is read as Readability's pieces hold
+ * it: a drop cap is a line of its own. */
+function blocksOf(items: Item[], lines: Line[], shown: Shown, stream: Stream): Block[] {
   const blocks: Block[] = [];
+  let paragraph = -1;
   for (const item of items) {
     if (item.at === undefined) {
-      blocks.push({ text: item.text, nodes: [], offsets: [] });
+      blocks.push({ text: item.text, nodes: [], offsets: [], paragraph: ++paragraph });
       continue;
     }
-    const [from, to] = shownSpan(shown, item.at[0], item.at[1]);
-    if (from === to) continue;
-    const at = shown.map.slice(from, to);
-    blocks.push({
-      text: shown.text.slice(from, to),
-      nodes: at.map((index) => stream.nodes[index]),
-      offsets: at.map((index) => stream.offsets[index]),
-    });
+    const [start, end] = item.at;
+    const breaks =
+      item.role === "body"
+        ? []
+        : lineStarts(lines, start, end).filter((at) => stream.text[at - 1] !== " ");
+    let opened = false;
+    for (const [i, from] of [start, ...breaks].entries()) {
+      const [first, last] = shownSpan(shown, from, breaks[i] ?? end);
+      if (first === last) continue;
+      const at = shown.map.slice(first, last);
+      if (!opened) {
+        paragraph++;
+        opened = true;
+      }
+      blocks.push({
+        text: shown.text.slice(first, last),
+        nodes: at.map((index) => stream.nodes[index]),
+        offsets: at.map((index) => stream.offsets[index]),
+        paragraph,
+      });
+    }
   }
   return blocks;
 }
 
+/** Where each line that starts inside the stream span (start, end) starts. */
+function lineStarts(lines: Line[], start: number, end: number): number[] {
+  let low = 0;
+  let high = lines.length;
+  while (low < high) {
+    const middle = (low + high) >> 1;
+    if (lines[middle].start <= start) low = middle + 1;
+    else high = middle;
+  }
+  const out: number[] = [];
+  for (let i = low; i < lines.length && lines[i].start < end; i++) out.push(lines[i].start);
+  return out;
+}
+
 /** Where the nearest placed pieces before and after piece i end and start. */
 function between(pieces: (Piece | null)[], i: number, length: number): [number, number] {
   const after = pieces.slice(0, i).findLast((piece) => piece !== null)?.end ?? 0;
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`
Expected: `448 passed, 1 xfailed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `68 files already formatted` (scratch 67, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 16 files … No fixes applied.`

- [x] **Step 5: Commit (owner)** — `Read the standfirst, byline and date, from the page or else from its metadata`

## Task 5: Tables, a row to a paragraph

A table's cells are read in page order, each a sentence, and the cells of one row share a paragraph (decision 3). Code is read as written, with its line breaks collapsed like any whitespace: its test passes before this task's code too, since nothing changes how code is read; it pins the design session's decision.

- [x] **Step 1: Write the failing test.** `tests/page/fixtures/table.html`: a table with a header row and two rows, and a code block (new):

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Setting up the orchard log</title>
  </head>
  <body>
    <article>
      <h1>Setting up the orchard log</h1>
      <p>The orchard log is a small program the volunteers run each evening, and it reads its
        settings from the environment, so each of them sets these before the first run.</p>
      <table>
        <thead><tr><th>Setting</th><th>Purpose</th></tr></thead>
        <tbody>
          <tr><td>LOG_DIR</td><td>Where each day's counts are kept</td></tr>
          <tr><td>LOG_TREES</td><td>The trees counted, by row and number</td></tr>
        </tbody>
      </table>
      <p>Then the program is started from the orchard's own folder, with the day's date, and it
        asks for each tree's count in turn until every row is done.</p>
      <pre><code>cd ~/orchard
orchard-log --date 2026-11-12</code></pre>
      <p>A day with no counts is written as an empty file, so a missing day can be told apart
        from a day when the volunteers simply found no fruit on the trees.</p>
    </article>
  </body>
</html>
```

`tests/page/test_page_script.py`: the table and code tests

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
index ca94946..f56ca75 100644
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -405,6 +405,26 @@ def test_a_byline_and_date_only_in_the_metadata_are_read_after_the_headline(page
     ]
 
 
+def test_a_table_is_read_a_row_to_a_paragraph_and_a_cell_to_a_sentence(page: Page) -> None:
+    open_fixture(page, "table.html")
+    inject(page)
+    sentences = init(page)["sentences"]
+    assert [(s["t"], s["p"]) for s in sentences[2:8]] == [
+        ("Setting", 2),
+        ("Purpose", 2),
+        ("LOG_DIR", 3),
+        ("Where each day's counts are kept", 3),
+        ("LOG_TREES", 4),
+        ("The trees counted, by row and number", 4),
+    ]
+
+
+def test_code_is_read_as_written(page: Page) -> None:
+    open_fixture(page, "table.html")
+    inject(page)
+    assert "cd ~/orchard orchard-log --date 2026-11-12" in texts(init(page))
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/page/test_page_script.py -q`
Expected: 1 failed, 52 passed: the table test, where each cell is a paragraph of its own.

- [x] **Step 3: Implement.** `page/extract.ts`: cells of one row share a paragraph

```diff
diff --git a/page/extract.ts b/page/extract.ts
index ab8a204..b755e8e 100644
--- a/page/extract.ts
+++ b/page/extract.ts
@@ -30,7 +30,7 @@ import {
 
 /** A block's text as the page shows it, whitespace collapsed, and the text node and offset
  * behind each of its characters. A block with no nodes isn't on the page, and is read without
- * a highlight. Blocks with the same paragraph, the lines of one header item, are skipped over
+ * a highlight. Blocks with the same paragraph, the cells of one table row, are skipped over
  * together. */
 export interface Block {
   text: string;
@@ -194,15 +194,20 @@ function commonAncestor(elements: Element[]): Element | null {
 }
 
 /** Each item as a block of what shows of it on the page, or of its text alone when it isn't on
- * the page. Each item is a paragraph of its own. A header item whose text runs over several of the page's lines with nothing between them (a byline's
+ * the page. Each item is a paragraph of its own, but the cells of a table row are one; a cell
+ * that holds several paragraphs (an essay laid out in a table) keeps them apart. A header
+ * item whose text runs over several of the page's lines with nothing between them (a byline's
  * "By" on a line above the name) is a block for each line, in one paragraph, so the words
  * either side of the break aren't read as one. The body is read as Readability's pieces hold
  * it: a drop cap is a line of its own. */
 function blocksOf(items: Item[], lines: Line[], shown: Shown, stream: Stream): Block[] {
   const blocks: Block[] = [];
+  // The table cell the last block was in, if any.
+  let cell: Element | null = null;
   let paragraph = -1;
   for (const item of items) {
     if (item.at === undefined) {
+      cell = null;
       blocks.push({ text: item.text, nodes: [], offsets: [], paragraph: ++paragraph });
       continue;
     }
@@ -217,7 +222,14 @@ function blocksOf(items: Item[], lines: Line[], shown: Shown, stream: Stream): B
       if (first === last) continue;
       const at = shown.map.slice(first, last);
       if (!opened) {
-        paragraph++;
+        const within = stream.nodes[at[0]].parentElement?.closest("td, th") ?? null;
+        const nextCell =
+          within !== null &&
+          cell !== null &&
+          within !== cell &&
+          within.parentElement === cell.parentElement;
+        if (!nextCell) paragraph++;
+        cell = within;
         opened = true;
       }
       blocks.push({
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`
Expected: `450 passed, 1 xfailed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `68 files already formatted` (scratch 67, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 16 files … No fixes applied.`

- [x] **Step 5: Commit (owner)** — `Read a table a row to a paragraph and a cell to a sentence`

## Task 6: Each of the owner's articles reads exactly what its verdict reads

The verdict test from slice 4 checked the body only. Now that the header and the rules are in, it checks the whole reading, word for word and in order, against each verdict the owner judged an article. [brickle-9594](http://127.0.0.1:8765/#brickle-9594), which passed the body-only check, joins [brickle-7134](http://127.0.0.1:8765/#brickle-7134) as a strict expected failure: it reads the store page's ratings and product details too, pinned in the roadmap.

- [x] **Step 1: Write the test.** `tests/page/test_corpus_verdicts.py`

```diff
diff --git a/tests/page/test_corpus_verdicts.py b/tests/page/test_corpus_verdicts.py
index d2edb1d..d6bbf3d 100644
--- a/tests/page/test_corpus_verdicts.py
+++ b/tests/page/test_corpus_verdicts.py
@@ -1,6 +1,7 @@
-"""Each of the owner's captures that they judged an article reads every piece of body their
-verdict reads, in order. Text read besides it (the header, captions, reference lists) isn't
-checked here. Skipped when there are no verdicts: data/ is gitignored."""
+"""Each of the owner's captures that they judged an article reads exactly what their verdict
+reads, in order: the header and the body, word for word. A verdict saying the page isn't an
+article isn't checked, since Lector reads any page as Readability finds it. Skipped when there
+are no verdicts: data/ is gitignored."""
 
 import json
 import re
@@ -12,9 +13,11 @@ from corpus import captures, load, replay
 from playwright.sync_api import Page
 from test_page_script import init, inject, texts
 
-# The owner kept this verdict as saved, though the extractor reads it differently, since they
-# weren't sure what is right for a book on the Internet Archive.
-KEPT_AS_SAVED = {"brickle-7134"}
+# Pages read differently from their verdicts, on purpose. The owner kept brickle-7134's verdict
+# as saved, unsure what is right for a book on the Internet Archive, and brickle-9594, an
+# Amazon book page, reads its ratings and product details as well, which the roadmap's
+# extraction gaps pin for later.
+KNOWN = {"brickle-7134": "kept as saved", "brickle-9594": "a store page, pinned in the roadmap"}
 
 
 def verdict(directory: Path) -> Any:
@@ -25,8 +28,8 @@ ARTICLES = [
     pytest.param(
         directory,
         id=directory.name,
-        marks=[pytest.mark.xfail(strict=True, reason="kept as saved")]
-        if directory.name in KEPT_AS_SAVED
+        marks=[pytest.mark.xfail(strict=True, reason=KNOWN[directory.name])]
+        if directory.name in KNOWN
         else [],
     )
     for directory in captures()
@@ -38,30 +41,12 @@ def words(text: str) -> list[str]:
     return re.findall(r"[^\W_]+", text)
 
 
-def find(run: list[str], within: list[str], start: int) -> int:
-    """Where the run of words first occurs in `within` at or after start, or -1."""
-    for at in range(start, len(within) - len(run) + 1):
-        if within[at : at + len(run)] == run:
-            return at
-    return -1
-
-
 @pytest.mark.skipif(not ARTICLES, reason="no verdicts in data/corpus")
 @pytest.mark.parametrize("directory", ARTICLES)
-def test_a_capture_reads_the_body_its_verdict_reads(page: Page, directory: Path) -> None:
+def test_a_capture_reads_what_its_verdict_reads(page: Page, directory: Path) -> None:
     capture = load(directory)
     replay(page, capture.url, capture.html)
     inject(page)
-    read = words(" ".join(texts(init(page))))
-    unread: list[str] = []
-    position = 0
-    for item in verdict(directory)["read"]:
-        if item["role"] != "body":
-            continue
-        run = words(item["text"])
-        at = find(run, read, position)
-        if at < 0:
-            unread.append(item["text"][:80])
-        else:
-            position = at + len(run)
-    assert unread == []
+    read = " ".join(words(" ".join(texts(init(page)))))
+    expected = " ".join(words(" ".join(item["text"] for item in verdict(directory)["read"])))
+    assert read == expected
```

- [x] **Step 2: Run it**

Run: `uv run pytest tests/page/test_corpus_verdicts.py -q -rx`
Expected: `30 passed, 2 xfailed`, the two named `kept as saved` and `a store page, pinned in the roadmap`. (Its guard: against Task 2's code it fails on 29 of the 30.)

- [x] **Step 3: Run the gates**

Run: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`
Expected: `449 passed, 2 xfailed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `68 files already formatted` (scratch 67, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 16 files … No fixes applied.`

- [x] **Step 4: Commit (owner)** — `Check that each of the owner's articles reads exactly what its verdict reads`

## Task 7: "Nothing to read on this page."

With no page refused for what kind of page it is (decision 1), the message `lector read` gives when `init` finds nothing says that.

- [x] **Step 1: Write the failing test.** `tests/test_cli.py`

```diff
diff --git a/tests/test_cli.py b/tests/test_cli.py
index 9dbb702..d08a690 100644
--- a/tests/test_cli.py
+++ b/tests/test_cli.py
@@ -200,12 +200,12 @@ def test_a_failed_reading_says_why(lector: Lector, capsys: pytest.CaptureFixture
     assert lector.tab.log == ["start", "destroy"]
 
 
-def test_a_page_with_no_article_is_left_before_the_voice_loads(
+def test_a_page_with_nothing_to_read_is_left_before_the_voice_loads(
     lector: Lector, capsys: pytest.CaptureFixture[str]
 ) -> None:
     lector.tab = FakeTab(sentences=())
     assert main(["read"]) == 1
-    assert capsys.readouterr().err == "No article text found on this page.\n"
+    assert capsys.readouterr().err == "Nothing to read on this page.\n"
     assert lector.calls == []
     assert lector.tab.log == ["start", "destroy"]
 
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/test_cli.py -q`
Expected: 1 failed, 26 passed, on the old message.

- [x] **Step 3: Implement.** `src/lector/cli.py`

```diff
diff --git a/src/lector/cli.py b/src/lector/cli.py
index cb85ca8..1bce3bc 100644
--- a/src/lector/cli.py
+++ b/src/lector/cli.py
@@ -43,7 +43,7 @@ def main(argv: Sequence[str] | None = None) -> int:
         tab = SafariTab.front()
         sentences = tab.start()
         if not sentences:
-            return _failed("No article text found on this page.")
+            return _failed("Nothing to read on this page.")
         print(f"Found {len(sentences)} sentences. Loading the voice…", flush=True)
         synth = load_voice(settings.voice)
         ended = read(tab, synth, sentences, settings, after_tick=status.draw)
```

- [x] **Step 4: Run the gates**

Run: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`
Expected: `449 passed, 2 xfailed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `68 files already formatted` (scratch 67, plus this plan); basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 16 files … No fixes applied.`

- [x] **Step 5: Commit (owner)** — `Say "Nothing to read on this page." when nothing is found`

## Task 8: Close out the slice

- [x] **Review the slice's diffs end to end** (agent), against spec §4.1 steps 3–5 and §5.1 and the Slice 5 entry, and sweep this plan and the spec for anything deferred without a home. **Found:** `scripts/smoke_safari.py` ticked sentence 2 and expected it to highlight its own text, but the contract example's sentence 2 is now an unplaced byline, so the script would have failed in Safari. Not caught by the tests, which don't run it. **Fixed** (a deviation from this plan, approved as an edit to a gated file, the owner's to commit): it ticks sentence 3, "How an old orchard came back", the first placed one, and a new assertion ticks an unplaced sentence and expects the highlight empty (Safari's string answer `"0"`), the first real-Safari check of the unplaced path. Ruff and basedpyright clean on the script; it isn't run until the owner says. The sweep found the spec's deferrals homed: the column-heading reading and the run-together words to slice 6, `sentences.json` in the capture scripts still to the next slice that touches them, the flex-box highlight to the on-page controls phase.
- [x] **The smoke script in real Safari** (owner said go, 2026-11-28; `Smoke test passed.`): `uv run python scripts/smoke_safari.py`. It opens its own window on the article fixture, checks `init` against the new contract example (now with two unplaced sentences), a tick and `destroy`, and closes the window. Expected: "Smoke test passed."
- [x] **The owner's walk in their own Safari** (owner, 2026-11-28; the smoke script passed first, `Smoke test passed.`, 139 ticks, Safari's answer 5.5 ms median and 24.4 ms at most). Steps 1 and 4 to 6 held as expected: the message wording, a table row as the unit ⌥↓ moves by, code read as decided, Ctrl-C. Step 2 found the gist's file-name prefix read as a date, which led to Task 9; the description read as the headline is as the established rules say. Original outline: In outline: a page with nothing to read (`about:blank`, unchecked in Safari until then) gets "Nothing to read on this page."; [brickle-12142](http://127.0.0.1:8765/#brickle-12142)'s article, live, reads its header, its code as written and its table a row at a time, with ⌥↓ moving a row; and the walk watches a header item's highlight, the place Review focus 2 and 5 would show.
- [x] **Amend the spec** (agent): §4.1 step 3, the header finder's place after the rules, and the unplaced sentence's shape (decision 4); §5.1, tables (decision 3) and a header item over several lines (decision 5); §7, the column-heading reading (T3) and the body's run-together words to the clean-up slice; §9, the header-and-filters questions settled.
- [x] **The slice index** (agent): slice 6's entry gains the column-heading reading and the run-together words; the Result note, written after the smoke script and the walk, and the slice marked done. The roadmap's extraction gaps gain the GitHub file view; the spec's date rule gains the file-name exception.
- [x] **AGENTS.md stack notes** (agent): without a description, Readability's excerpt is the page's first paragraph, which the standfirst rule then matches; and the escape note, which had itself been damaged (two literal U+2028 and one U+2029 in it), rewritten with the escapes built by `chr()` and widened to `\u00ad`, `\u2014` and `\u00e9`, which this slice's writes also decoded.
- [x] **Tick this plan's boxes** (agent).
- [ ] **Merge (owner):** `git checkout main && git merge phase2-slice5-header-and-skips`

## Task 9: A file name isn't a date

Found in the owner's walk (2026-11-28) on [brickle-12142](http://127.0.0.1:8765/#brickle-12142), a gist: the line under the description is the file's name, "2026-03-11_openrouter-ai-in-claude-code.md", and the header finder read its prefix as the article's date. The owner's ruling (G1): a file name holds no date, and the description stays read as the headline, as any title is. The rule, in the header finder's date step: a line that is one unbroken word ending in a file extension holds no date. On the 69 dates the corpus places, 16 come from a date-shaped run inside a longer line, and this is the only one whose line is a file name, so brickle-12142 is the only page it changes; the owner's other 31 article verdicts are unaffected. Two things the owner did not choose, for the record: a hostname rule for GitHub (G3, the first rule to name a site) and skipping the header inside a `markdown-body` box (G2, which would also drop the description, but would cost any other site that uses the class its header, unmeasured).

- [x] **Step 1: Write the failing test.** `tests/page/fixtures/file-view.html` (new): a gist's shape, the description as the first heading, the file name in a link under it, and the file's rendered text in a `markdown-body` box.

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Notes on orchard pruning · Gist</title>
  </head>
  <body>
    <header class="gist-header">
      <h1>Notes on orchard pruning</h1>
      <div class="file-header"><a href="/raw/pruning">2026-03-11_orchard-pruning.md</a></div>
    </header>
    <article class="markdown-body">
      <h1>Pruning an old orchard</h1>
      <p>Start with the dead wood, which is easy to see in winter and filled three trailers the
        first year, then open up the middle of each tree so the light can reach the fruit.</p>
      <p>Leave the big limbs alone for the first two seasons, because a tree cut back too hard
        puts everything into soft shoots and gives almost no fruit for years afterwards.</p>
    </article>
  </body>
</html>
```

`tests/page/test_page_script.py`: the new test, which expects the description first and the file's own heading and text after it:

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
index f56ca75..64fbbbc 100644
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -425,6 +425,20 @@ def test_code_is_read_as_written(page: Page) -> None:
     assert "cd ~/orchard orchard-log --date 2026-11-12" in texts(init(page))
 
 
+def test_a_file_name_that_starts_with_a_date_is_not_read_as_a_date(page: Page) -> None:
+    """A gist shows its file's name under its description, and the name's prefix is a date
+    only by chance. The description is read as the headline, as any title is, and the name
+    is not read at all."""
+    open_fixture(page, "file-view.html")
+    inject(page)
+    assert [text[:30] for text in paragraphs(init(page))] == [
+        "Notes on orchard pruning",
+        "Pruning an old orchard",
+        "Start with the dead wood, whic",
+        "Leave the big limbs alone for ",
+    ]
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/page/test_page_script.py -q -k file_name`
Expected: 1 failed, 53 deselected: `At index 1 diff: '2026-03-11' != 'Pruning an old orchard'`.

- [x] **Step 3: Implement.** `page/header.ts`: the guard, as one edit.

```diff
diff --git a/page/header.ts b/page/header.ts
index 64a2a1d..2bb732a 100644
--- a/page/header.ts
+++ b/page/header.ts
@@ -190,8 +190,12 @@ function bylineBox(stream: Stream, unit: Line, shown: ShownText): [number, numbe
   return box;
 }
 
+// One unbroken word ending in a file extension: a file name, whose prefix is a date only by
+// chance ("2026-03-11_notes.md").
+const FILE_NAME = /^\S+\.[A-Za-z0-9]{1,5}$/;
+
 /** The byline and the date in a line near the headline, either or both. A byline needs at
- * least `minStrength` (see bylineStrength). */
+ * least `minStrength` (see bylineStrength). A file name holds no date. */
 function bylineAndDate(
   stream: Stream,
   unit: Line,
@@ -208,7 +212,7 @@ function bylineAndDate(
     const span = spanOf(stream, time);
     if (span !== null && span[0] >= unit.start && span[1] <= unit.end) date = span;
   }
-  if (date === null) {
+  if (date === null && !FILE_NAME.test(text)) {
     const match = DATE.exec(text);
     if (match !== null) {
       date = [unit.start + match.index, unit.start + match.index + match[0].length];
```

- [x] **Step 4: The owner's verdict** (agent, on the owner's say-so; `data/` is gitignored, so nothing to commit): brickle-12142's `verdict.json` loses its `date` item "2026-03-11", with a note marking who asked, so the verdict test expects what the owner chose. Before this, the verdict test fails on that page and on no other (`1 failed, 29 passed, 2 xfailed`); after, `30 passed, 2 xfailed`.

- [x] **Step 5: Run the gates**

Run: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`
Expected: `450 passed, 2 xfailed, 3 warnings` (the warnings are torch's, inside the Kokoro test); ruff `All checks passed!`; `68 files already formatted`; basedpyright `0 errors, 0 warnings, 0 notes`; tsc prints nothing; Biome `Checked 16 files … No fixes applied.` The 128 replays and the 30 article verdicts pass (`158 passed, 2 xfailed` for the two files together).

- [x] **Step 6: Commit (owner)** — `Don't read the date-shaped prefix of a file name as a date`

## Done when

The corpus tests pass in full: 30 of the owner's 32 article verdicts read exactly, the other two strict expected failures, and all 128 captures hold the replay invariants. In the owner's Safari a page with nothing to read gets "Nothing to read on this page." and brickle-12142 reads as decided (its gist's file name no longer read as a date, Task 9). All six gates are green: `450 passed, 2 xfailed`, ruff clean, 68 files formatted, basedpyright 0 errors, tsc clean, Biome 16 files.

## Self-review

- **Spec coverage.** §4.1 step 3 (header finder): Tasks 3–4. Step 4 (named skip rules): Tasks 1–2; each piece carries the name of the rule that skipped it. Step 5 (nothing found): Tasks 1 and 7 under decision 1. Unplaced sentences: Tasks 3–4 with decision 4. §5.1's lists: every rule and header item is in Tasks 1–4; tables Task 5; code Task 5's pin. §6's fixtures: a header outside `<article>` (`header.html`), captions in `figure` (`skipped.html`), a table and a code block (`table.html`), a page with nothing to read (Task 1's empty-page test). Corpus against verdicts in full: Task 6.
- **Names across tasks.** `Piece`, `Item` and `Role` live in `pieces.ts` from Task 3 on (`Piece` from Task 1); `skip(pieces, lives, container)` from Task 1; `findLines`, `findHeader` and `readOrder` from `header.ts` (the last from Task 4); `Block.paragraph` from Task 4. Each task's diff applies to the one before it.
- **Deferred, with homes:** the column-heading reading and the body's run-together words, to slice 6's listening session (Task 8 records them); undetected non-articles, to the roadmap's extraction gaps (`3620aa5`); `sentences.json` in the capture scripts, still to the next slice that touches them; the flex-box highlight, to the on-page controls phase.
- **Proportion.** About 1,300 lines of diff over 23 files, most of them the prototype's rules and header finder carried across, each owned by the task whose fixture tests it.
