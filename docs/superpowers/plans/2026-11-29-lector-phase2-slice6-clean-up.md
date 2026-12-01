# Lector Phase 2 · Slice 6 — What Kokoro hears: Implementation Plan

Kokoro is given each sentence read as people say it, while the page keeps highlighting its own text. A pure function in `lector.core` turns a sentence's page text into the spoken text by the rules the listening session chose by ear (footnote markers and citations dropped, web addresses, numbers, names and abbreviations said as people say them), and keeps, for each spoken character, the part of the page text it stands for: the map the on-page controls phase's word highlight will use. Two things only the page can see reach the Python side with each sentence in the contract: which characters are a footnote marker, and where two of the page's boxes meet with no space between them. The page script also stops cutting a citation in two at a sentence's end. Misbehaving pages are slice 7's, tabs slice 8's.

Source of truth for the design is [the spec](../specs/2026-11-12-lector-phase-2-reading-any-article-design.md) §4.1 (*What Kokoro hears*), §5.2 and §9; the slice's scope is the Slice 6 entry in [the index](2026-11-12-lector-phase2-slices.md). The rules are the listening session's, in [prototypes/clean-up](../../../prototypes/clean-up/README.md) (`apply.py` holds them all, in order), ported for behaviour, not structure.

Branch: `phase2-slice6-clean-up`, off `main` at `068021c`. Its first commits are the session's: the branch rule in AGENTS.md (`9fb8585`), the prototype (`e63ac68`), and the spec, index and roadmap amendments for what was heard (`3ecf925`, `fbbf5c0`).

## Global constraints

- **Files touched, and only these:** `page/marks.ts` (new), `page/sentences.ts`, `page/main.ts`, `page/contract.d.ts`; `src/lector/core/spoken.py` (new), `src/lector/core/session.py`, `src/lector/safari/contract.py`, `src/lector/app/host.py`; `scripts/listen.py`; `tests/core/test_spoken.py` (new), `tests/page/fixtures/marked.html` (new), `tests/page/fixtures/article.html`, `tests/contract/init-answer.json`, `tests/page/test_page_script.py`, `tests/safari/test_contract.py`, `tests/app/test_host.py`, `tests/core/test_kokoro.py`. Then the agent's docs: this plan, the spec, the slice index, the roadmap.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in the order each task lists them (tests first). A new file is one Write. A changed file is shown as a diff, which `git apply` takes, so the scratch copy can be rebuilt from this plan alone; a file changed in several places is one whole-file Write, checked with `cmp` against the scratch-verified copy first.
- **The smoke script runs only when the owner says so at that moment** (the window-closing fault, slice 8).
- **No new dependency.** misaki, Kokoro's text front end, is already a direct dependency (`misaki[en]>=0.9.4`); `spoken` reads its pronunciation dictionaries for splitting a domain's words.

## Decisions made before planning

1. **The rules are spec §5.2, as heard** (owner, 2026-11-29). Four listening rounds on real corpus sentences settled every kind: what is dropped (footnote markers, citation brackets, a tilde before a number, a comparison sign the words before it already say), what is said differently (web addresses in full as people say one, site names and emails with "dot" and "at" and their words split, a pause where two boxes meet, times, ranges, multipliers, comparison signs, K/M/B, "e.g." and "i.e.", underscored names, "#1", Roman numerals), and what is left as Kokoro says it (acronyms, other abbreviations, other numbers and symbols, and table cells, without their column headings). The prototype's `apply.py` is the reference, and Task 6's check compares the port with it on every corpus sentence.
2. **Code gets the same rules** (owner, 2026-11-29, round 4), so the page needn't say which sentences are code. Two prose rules misfire there and were heard and kept: a letter citation drops an array index (`localsplus[i]`), and a numbered listing gets a pause after each line number.
3. **The page's marks reach the Python side as offsets in the contract** (owner, 2026-11-29, option A over a text-only rule). `PageSentence` gains optional `marks` (each footnote marker's `[start, end)`) and `breaks` (where two boxes meet), in UTF-16 units of `t`, present only when there are some, as `unplaced` is. `parse_init` checks them and converts them to character offsets, and the session's `Sentence` carries them (defaulting to none), so the clean-up function sees offsets, never HTML: a later PDF reader could supply superscripts the same way. A text-only footnote rule found 135 of the corpus's 171 sentences with a numeric `<sup>` and matched 165 sentences that hold none (`int4`, `arm64`, `o1`, `Exp.1`, Goodreads' "stars2"). This settles spec §9's "where UTF-16 conversion happens": at the contract, on the way in; the on-page controls phase converts the map's character offsets back to UTF-16 when it draws the word highlight.
4. **The clean-up is `lector.core.spoken`**: `spoken(sentence) -> Spoken(text, source)`, where `source` gives each spoken character the `[start, end)` of the page text it stands for (its own character; the whole of what a rule replaced, less what the two share at either end; an empty span where a pause was put in). The contract's `t` stays the page text (invariant 3), the engine is given `spoken(s).text`, and its cache stays keyed by `Rendition`. A rule is a pattern and a replacement on a draft that keeps each character's span, run in a fixed order (web addresses before the underscored names inside them, K/M/B before ranges).
5. **A domain's run-together words are split with misaki's own dictionaries** (agent, the research pass). `wordninja` (last release 2019) and `wordsegment` (2018) are unmaintained; `symspellpy` (6.9.0, March 2025) is maintained and has a frequency-based `word_segmentation`, but it would be a new dependency and couldn't be tried without a download. The prototype's split, kept here, uses only words in Kokoro's gold and silver dictionaries, prefers gold, penalises short pieces and leaves a run of under 8 letters whole, so when it isn't sure it reads the name as Kokoro does today: "skills you need", "this person does not exist", "tech policy tracker" and "quanta magazine" split; "newyorker", "nytimes" and "simonsfoundation" stay whole. `symspellpy` is the fallback if those matter in use (the roadmap's clean-up gaps).
6. **A citation cut inside its brackets stays with its sentence** (agent; spec §7 gave this slice the question of whether a sentence break at a footnote should move). Found in scratch: WebKit's segmenter ends a sentence after the "[" of a citation that follows a full stop ("chemistry.[" and "2] She taught…", "Bruxelles.[" and "3]"), 42 times on 7 pages of the corpus, often leaving a sentence of only "3]" whose highlight shows half a citation. The rest of the brackets go with the sentence before. Sentences the segmenter doesn't split there ("…a single crate.1 The second filled nine.", "In 1993.[5][a] Next one.") stay one sentence, and only their marker leaves what Kokoro hears: they sound right, and moving the break would mean telling a marker from a number by text, which decision 3 measured.
7. **Found in scratch, refining what was heard** (agent; each is what the heard rule was for, and none changes a sentence the owner judged except as noted):
   - **No pause beside punctuation, either side.** The prototype skipped a pause after punctuation only, so where a link was followed by the page's own comma it doubled it (", ,"): [brickle-804](http://127.0.0.1:8765/#brickle-804) ("38VTUvK, , opens new tab", heard in round 1) and Quanta's "(opens a new tab), a Nobel Prize–winning…" on [public-26](http://127.0.0.1:8765/#public-26) and [public-27](http://127.0.0.1:8765/#public-27).
   - **Tidying is local.** The prototype removed every space before punctuation once anything was dropped; the port only closes the gap where a marker or a citation came out, so a page's own spaced ". . ." stays (the Eichmann book, [brickle-4006](http://127.0.0.1:8765/#brickle-4006)).
   - **An underscored name before a full stop is said as words** ("…was pg_clickhouse." as "pg clickhouse"): the heard pattern stopped at any following "." to keep out file names ("parse_all.rs"), which also kept out the end of a sentence. A run of underscores alone, a blank to fill in ("I said ___."), stays.
   - **"2.1x" is "2.1 times"**: the prototype's singular rule caught the "1" of "2.1" ([public-51](http://127.0.0.1:8765/#public-51)).
   - **A name's numeral is an ordinal by a list of names** (Richard, Henry, Elizabeth, Leo, Pius and 20 more), where the prototype listed five; after any other capitalised word the numeral is a number ("World War 2", "Part 2", "Bureau 4").
   - **The site-name endings** are the 12 heard plus 10 common ones (`app`, `us`, `ca`, `au`, `de`, `fr`, `tv`, `fm`, `info`, `xyz`); none occurs in the corpus outside a web address.
   - **A sentence of only a marker is spoken as nothing**: the player finishes empty audio on its first block (its test `test_empty_audio_finishes_on_the_first_block`), so the reading moves straight on.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `fbbf5c0` (this branch before the plan) and run there, task by task in plan order, each task's tests run red before its code, with the corpus under `data/` linked in so the corpus tests ran. Each **Expected:** line was observed in that copy. The copy lacks this plan file, which `ruff format --check` counts, so the real tree's "files already formatted" is the scratch figure plus one: the figures below already include it.

Specifically checked, rather than assumed:

- **The port says what was heard.** On all 15,058 corpus sentences, with each capture's own marks and breaks, `spoken()` was compared with the prototype's `apply.all_rules()`: identical on all but 18, each one of decision 7's refinements (9 doubled commas, 2 kept ". . .", 1 "2.1 times", 5 underscored names before a full stop, and [public-76](http://127.0.0.1:8765/#public-76)'s formula, below). The whole corpus takes 1.3 s, misaki's dictionaries included (34 ms to load, once).
- **The map holds on every corpus sentence**: each spoken character's span lies inside its sentence, the spans in the sentence's order. The tests check it on every case too.
- **The page's marks on the corpus:** 260 sentences on 13 pages carry marks and 164 on 14 carry breaks, and `init` takes the same time with them: 19 ms per page at the median, 45 ms at the 90th percentile, 112 ms at most, against 19, 41 and 113 without; the bundle is 136 KB, up from 133.
- **The citation fix** keeps the replay invariants and every verdict on all 128 captures (the verdict test compares words, which a moved sentence break doesn't change).
- **Real Kokoro, offline**, reads a cleaned sentence as its spoken words (Task 7's test).
- **WebKit's segmenter on citations**: "chemistry.[2] She" and "Latour.[8]" are cut after the "[", "In 1993.[5][a] Next one." and "(DM).1,2 Veterinarians" aren't, and "See the list [2]. Then." is cut after the full stop, as it should be.
- **A replay can time out under load.** In three of the eight full runs one corpus replay timed out waiting for its page to load (30 s): [public-70](http://127.0.0.1:8765/#public-70), [brickle-1130](http://127.0.0.1:8765/#brickle-1130) and [public-60](http://127.0.0.1:8765/#public-60), a different page each time, with the machine's load average near 8. Each passed when run again alone, and a later run of every page test passed in full, so if one times out at approval time, run it again before reading anything into it.
- **The audio-device test** (`test_plays_silence_through_the_default_output_device`) failed on every run while this plan was verified, and on the untouched real tree at the same time, as in slice 5: the Mac's output device. Task 0 checks it first; the counts below are with it passing.

## Review focus

The inputs this slice's tests don't exercise that are most likely to bite in use:

1. **Math laid out in boxes.** [public-76](http://127.0.0.1:8765/#public-76)'s formula "HK⋅n(M,x)=HAn,k(…)" puts each symbol in a box of its own, so the pause rule puts a comma between almost every symbol. The prototype did the same, it was never heard, and math-heavy pages are already one of the roadmap's extraction gaps.
2. **A brand the dictionary splits.** Only runs of 8 letters or more that split cheaply into known words are split, but a name made of words ("goodreads" as "good reads", "openrouter" as "open router") is split as words too. Round 2 heard it on site names and accepted it.
3. **Safari's computed styles for breaks.** The breaks come from each element's computed `display` on the live page, which only the owner's walk sees in real Safari (Task 8); WebKit and Safari agree on flex items in the fixtures.
4. **A page whose markers aren't any of the named kinds** (a `<span class="ref">`, a link to `#r12`) keeps its numbers in what Kokoro hears, as now. The marker names are the corpus's: `sup`, links to `#fn`, `#footnote`, `#_edn`, `#_ftn`, `#cite_note`, `#note`, and boxes named for a footnote.
5. **An index or a code comment in brackets** loses a single bracketed letter ("[i]", "[a]"), as heard and kept in round 4.

---

## Task 0: Pre-flight: is the Mac's audio output the cause of the failing test?

`test_plays_silence_through_the_default_output_device` failed on every scratch run while this plan was verified, and on the untouched real tree on this branch at the same time, after passing at the start of the session. It plays two silent words through the default output device and fails when the device never asks for the audio within 5 seconds, so the suspect is the device, as in slice 5's Task 0. This task confirms it before any code is applied. It changes no files.

- [x] **Step 1: Run the test on the branch as it stands**

Run: `uv run pytest tests/core/test_player.py -q`
Expected: if the device is the cause, `1 failed, 13 passed` with `the device never asked for the audio`; if it now passes, `14 passed`, and the later counts below hold as written.

- [x] **Step 2: If it fails, look at the device** (not needed) (read-only; each command asks first)

Run: `uv run python -c "import sounddevice as sd; print(sd.query_devices(kind='output')); print(sd.default.device)"`
Expected: the default output device by name. Note which it is and whether it's the one the owner expects.

- [x] **Step 3: Try the owner's fix, if one shows** (not needed) (owner): pick the output device in System Settings → Sound, or reconnect a Bluetooth or USB device, then run Step 1 again. Expected: `14 passed`.

- [x] **Step 4: Record the outcome here** (agent). If it still fails with a device that plays sound, read every task's pytest line below as one fewer passed and `1 failed`, that test and no other.

**Outcome (2026-11-30):** Step 1 gave `14 passed in 0.50s`, so the failure had cleared and Steps 2 and 3 weren't needed. The counts below hold as written. Nothing is committed.

## Task 1: A citation cut inside its brackets stays with its sentence

WebKit's segmenter ends a sentence inside a citation that follows a full stop ("Stengers studied chemistry.[" and "2] She taught…"), so the highlight shows half a citation and a paragraph's closing citations become a sentence of their own ("3]"). The rest of the brackets join the sentence they follow. Only the page script changes.

- [x] **Step 1: Write the failing test** in `tests/page/test_page_script.py`

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
index 64fbbbc..6e8ed92 100644
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -439,6 +439,21 @@ def test_a_file_name_that_starts_with_a_date_is_not_read_as_a_date(page: Page) -
     ]
 
 
+def test_a_citation_cut_inside_its_brackets_stays_with_its_sentence(page: Page) -> None:
+    """WebKit's segmenter ends a sentence inside "chemistry.[2] She", after the "[", and on a
+    page whose citations close a paragraph that leaves a sentence of only "2]"."""
+    page.set_content(
+        "<article><p>Stengers studied chemistry at the university.[2] She taught in Brussels.[3]"
+        "</p><p>Prigogine won the Nobel prize for chemistry in the year 1977.[4][5]</p></article>"
+    )
+    inject(page)
+    assert texts(init(page)) == [
+        "Stengers studied chemistry at the university.[2]",
+        "She taught in Brussels.[3]",
+        "Prigogine won the Nobel prize for chemistry in the year 1977.[4][5]",
+    ]
+
+
 def test_a_title_before_a_name_does_not_end_a_sentence(page: Page) -> None:
     page.set_content(
         "<p>Dr. Smith met Mrs. Jones and Prof. Okafor. They talked. "
```

- [x] **Step 2: Run it and watch it fail**

Run: `uv run pytest tests/page/test_page_script.py -k citation_cut -q`
Expected: FAIL, `1 failed, 54 deselected`: the first sentence is `'Stengers studied chemistry at the university.['`, cut inside its brackets, and `'Prigogine won the Nobel prize for chemistry in the year 1977.['` is followed by a sentence of `'4][5]'`.

- [x] **Step 3: Implement** in `page/sentences.ts` (two regions: one whole-file Write)

```diff
diff --git a/page/sentences.ts b/page/sentences.ts
index c567fc2..083e583 100644
--- a/page/sentences.ts
+++ b/page/sentences.ts
@@ -16,11 +16,15 @@ const TITLE = /\b(?:Mr|Mrs|Ms|Mx|Dr|Prof|Rev|Gen|Col|Capt|Lt|Sgt|Gov|Sen|Rep)\.$
 const LINE_BREAKS = /[\n\r\v\f\u0085\u2028\u2029]/g;
 // A sentence must have a letter or a digit to be read.
 const READABLE = /[\p{L}\p{N}]/u;
+// The rest of a citation the segmenter cut inside its brackets: "2]" or "3][4]".
+const CUT_CITATION = /^[^\]\s]{1,9}\](?:\[[^\]\s]{1,9}\])*/;
 
 const segmenter = new Intl.Segmenter("en", { granularity: "sentence" });
 
 /** Where each sentence in the text starts and ends. Line breaks are segmented as spaces,
- * one character for one so the offsets hold, and a break just after a title is joined. */
+ * one character for one so the offsets hold, and a break just after a title is joined. A
+ * citation just after a full stop is cut inside its brackets ("chemistry.[" and "2] She"), so
+ * the rest of its brackets go with the sentence they follow. */
 function sentenceSpans(text: string): [number, number][] {
   const spans: [number, number][] = [];
   let joinNext = false;
@@ -30,6 +34,14 @@ function sentenceSpans(text: string): [number, number][] {
     else spans.push([index, index + segment.length]);
     joinNext = TITLE.test(segment.trimEnd());
   }
+  for (const [k, span] of spans.entries()) {
+    const next = spans[k + 1];
+    if (next === undefined || !text.slice(span[0], span[1]).endsWith("[")) continue;
+    const rest = CUT_CITATION.exec(text.slice(next[0], next[1]));
+    if (rest === null) continue;
+    span[1] = next[0] + rest[0].length;
+    next[0] = span[1];
+  }
   return spans;
 }
 
```

- [x] **Step 4: Run the test, then the gates**

Run: `uv run pytest tests/page/test_page_script.py -k citation_cut -q`
Expected: `1 passed, 54 deselected`.

Run: `uv run pytest -q` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: `451 passed, 2 xfailed`; ruff `All checks passed!`; `69 files already formatted`; basedpyright `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 16 files … No fixes applied.`

- [x] **Step 5: Commit (owner)**: `Keep a citation the segmenter cuts inside its brackets with the sentence it follows`

## Task 2: The page's footnote markers and box boundaries in the contract

The page tells the app, with each placed sentence, which characters are a footnote marker and where two boxes meet with nothing between them in its text, as offsets in UTF-16 units; `parse_init` checks them and carries them, as character offsets, into the session's `Sentence`. Nothing uses them yet: Task 3 does. The contract example gains both, from the article fixture's footnote ("crate.1") and a new stat tile ("40trees still bear fruit.", two boxes in a flex box), so it now holds 18 sentences; the smoke script's indices (3 and 1) are before the new one, so they hold.

- [x] **Step 1: The fixtures** (tests first)

`tests/page/fixtures/marked.html` (new):

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Marked</title>
    <meta name="description" content="A page of footnote markers and boxes that meet.">
  </head>
  <body>
    <article>
      <h1>Marked</h1>
      <p>Stengers studied chemistry.<sup><a href="#cite_note-2">[2]</a></sup> She taught in Brussels for many years.</p>
      <p>It was set in the 19<sup>th</sup> century, as the notes say.<a href="#fn3">3</a></p>
      <p>A <b>bold</b>word inside one box stays a single word when it is read.</p>
      <div style="display: flex"><span>&gt;12x</span><span>Revenue growth since the year before</span></div>
      <p><span style="float: left; font-size: 3em">S</span>everal rows of trees still stand by the old wall.</p>
    </article>
  </body>
</html>
```

`tests/page/fixtures/article.html`:

```diff
diff --git a/tests/page/fixtures/article.html b/tests/page/fixtures/article.html
index 2c5520d..558931e 100644
--- a/tests/page/fixtures/article.html
+++ b/tests/page/fixtures/article.html
@@ -33,6 +33,7 @@
         <p hidden>This paragraph is hidden from readers.</p>
         <p style="display: none">So is this one.</p>
         <p>The first harvest filled a single crate.<sup>1</sup> The second filled nine. <button type="button">Read more</button></p>
+        <p style="display: flex; gap: 0.5em"><span>40</span><span>trees still bear fruit.</span></p>
         <script>window.fixtureScriptRan = true;</script>
       </article>
       <aside><p>Related essays you might enjoy.</p></aside>
```

`tests/contract/init-answer.json`:

```diff
diff --git a/tests/contract/init-answer.json b/tests/contract/init-answer.json
index 1033c0e..fab6fa2 100644
--- a/tests/contract/init-answer.json
+++ b/tests/contract/init-answer.json
@@ -16,6 +16,7 @@
     { "t": "They need a long season!", "p": 9 },
     { "t": "Nobody plants an orchard for themselves.", "p": 10 },
     { "t": "Is that why it lasts?", "p": 11 },
-    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 12 }
+    { "t": "The first harvest filled a single crate.1 The second filled nine.", "p": 12, "marks": [[40, 41]] },
+    { "t": "40trees still bear fruit.", "p": 13, "breaks": [2] }
   ]
 }
```

- [x] **Step 2: Write the failing tests**

`tests/page/test_page_script.py` (two regions: one whole-file Write):

```diff
diff --git a/tests/page/test_page_script.py b/tests/page/test_page_script.py
index 6e8ed92..1216dcb 100644
--- a/tests/page/test_page_script.py
+++ b/tests/page/test_page_script.py
@@ -131,7 +131,7 @@ def test_init_on_the_article_gives_its_contract_example(page: Page) -> None:
     assert page.evaluate("window.__lector.token") == TOKEN
 
 
-@pytest.mark.parametrize(("fixture", "count"), [("article.html", 17), ("no-article.html", 7)])
+@pytest.mark.parametrize(("fixture", "count"), [("article.html", 18), ("no-article.html", 7)])
 def test_init_answers_meet_the_python_contract(page: Page, fixture: str, count: int) -> None:
     open_fixture(page, fixture)
     inject(page)
@@ -439,6 +439,22 @@ def test_a_file_name_that_starts_with_a_date_is_not_read_as_a_date(page: Page) -
     ]
 
 
+def test_footnote_markers_and_boxes_that_meet_are_marked(page: Page) -> None:
+    """A marker is a superscript, a link to a note, or a box named for one, holding short text:
+    a superscript "th" isn't one. Bold text inside a paragraph is in the paragraph's box, a
+    flex box's items are boxes of their own, and so is a floated drop cap."""
+    open_fixture(page, "marked.html")
+    inject(page)
+    assert init(page)["sentences"][1:] == [
+        {"t": "Stengers studied chemistry.[2]", "p": 1, "marks": [[27, 30]]},
+        {"t": "She taught in Brussels for many years.", "p": 1},
+        {"t": "It was set in the 19th century, as the notes say.3", "p": 2, "marks": [[49, 50]]},
+        {"t": "A boldword inside one box stays a single word when it is read.", "p": 3},
+        {"t": ">12xRevenue growth since the year before", "p": 4, "breaks": [4]},
+        {"t": "Several rows of trees still stand by the old wall.", "p": 5, "breaks": [1]},
+    ]
+
+
 def test_a_citation_cut_inside_its_brackets_stays_with_its_sentence(page: Page) -> None:
     """WebKit's segmenter ends a sentence inside "chemistry.[2] She", after the "[", and on a
     page whose citations close a paragraph that leaves a sentence of only "2]"."""
```

`tests/safari/test_contract.py` (two regions: one whole-file Write):

```diff
diff --git a/tests/safari/test_contract.py b/tests/safari/test_contract.py
index 1ac4db1..6f1a312 100644
--- a/tests/safari/test_contract.py
+++ b/tests/safari/test_contract.py
@@ -53,6 +53,23 @@ def test_an_unplaced_sentence_becomes_a_sentence_like_any_other() -> None:
     assert parse_init(text) == (Sentence("Mina Okafor", 0), Sentence("One.", 1))
 
 
+def test_marks_and_breaks_become_offsets_in_the_sentence() -> None:
+    text = (
+        '{"sentences": [{"t": "A crate.1 Then nine.", "p": 0, "marks": [[8, 9]]},'
+        ' {"t": "40trees bear.", "p": 1, "breaks": [2]}]}'
+    )
+    assert parse_init(text) == (
+        Sentence("A crate.1 Then nine.", 0, marks=((8, 9),)),
+        Sentence("40trees bear.", 1, breaks=(2,)),
+    )
+
+
+def test_offsets_after_an_emoji_count_characters_not_utf16_units() -> None:
+    """The page counts an emoji as two units; Python counts it as one character."""
+    text = '{"sentences": [{"t": "🍎 crate.1 Now", "p": 0, "marks": [[9, 10]], "breaks": [11]}]}'
+    assert parse_init(text) == (Sentence("🍎 crate.1 Now", 0, marks=((8, 9),), breaks=(10,)),)
+
+
 def test_an_article_with_no_sentences_is_not_malformed() -> None:
     assert parse_init('{"sentences": []}') == ()
 
@@ -75,6 +92,21 @@ def test_an_article_with_no_sentences_is_not_malformed() -> None:
         '{"sentences": [{"t": "One.", "p": 0, "unplaced": false}]}',
         '{"sentences": [{"t": "One.", "p": 0, "unplaced": 1}]}',
         '{"sentences": [{"t": "One.", "p": 0, "unplaced": true, "tag": "P"}]}',
+        '{"sentences": [{"t": "One.1", "p": 0, "marks": [4, 5]}]}',
+        '{"sentences": [{"t": "One.1", "p": 0, "marks": {"4": 5}}]}',
+        '{"sentences": [{"t": "One.1", "p": 0, "marks": [[4]]}]}',
+        '{"sentences": [{"t": "One.1", "p": 0, "marks": [[5, 4]]}]}',
+        '{"sentences": [{"t": "One.1", "p": 0, "marks": [[4, 6]]}]}',
+        '{"sentences": [{"t": "One.12", "p": 0, "marks": [[4, 6], [5, 6]]}]}',
+        '{"sentences": [{"t": "One.12", "p": 0, "marks": [[5, 6], [4, 5]]}]}',
+        '{"sentences": [{"t": "One.1", "p": 0, "marks": [[4.0, 5]]}]}',
+        '{"sentences": [{"t": "One.1", "p": 0, "marks": [[true, 5]]}]}',
+        '{"sentences": [{"t": "🍎1", "p": 0, "marks": [[1, 3]]}]}',
+        '{"sentences": [{"t": "40trees", "p": 0, "breaks": 2}]}',
+        '{"sentences": [{"t": "40trees", "p": 0, "breaks": [0]}]}',
+        '{"sentences": [{"t": "40trees", "p": 0, "breaks": [7]}]}',
+        '{"sentences": [{"t": "40trees", "p": 0, "breaks": [4, 2]}]}',
+        '{"sentences": [{"t": "40trees", "p": 0, "breaks": [2, 2]}]}',
     ],
 )
 def test_malformed_init_answers_are_refused(text: str) -> None:
```

- [x] **Step 3: Run them and watch them fail**

Run: `uv run pytest tests/safari/test_contract.py tests/page/test_page_script.py -q`
Expected: FAIL, `4 failed, 112 passed`: the two new contract tests (`Sentence` has no `marks`), the contract example (the page sends no `marks` or `breaks` yet) and the marked fixture (`{'t': 'Stengers studied chemistry.[2]', 'p': 1} != {… 'marks': [[27, 30]]}`). The 15 new malformed answers already fail to parse, since `marks` and `breaks` are unknown fields: they pass red and stay passing for the right reason once known.

- [x] **Step 4: Implement**

`page/marks.ts` (new):

```ts
// What only the page can tell about a sentence's text, for what is spoken: which characters are
// a footnote marker, and where two of the page's boxes meet with nothing between them in its
// text ("40" in one box and "trees" in the next read as "40trees").

import type { Block } from "./extract";
import { collapse } from "./stream";

// Elements that hold a footnote or citation marker: a superscript, a link to a note, or a box
// named for one.
const MARKER =
  'sup, a[href*="#fn"], a[href*="#footnote"], a[href*="#_edn"], a[href*="#_ftn"], ' +
  'a[href*="#cite_note"], a[href*="#note"], [class*="footnote"], [class*="fn-ref"]';
// A marker's whole text is short: numbers ("5", "1,2", "3–5"), or one letter or sign, either
// perhaps in brackets. A superscript "th" or a footnote's own paragraph isn't one.
const MARKER_TEXT = /^\[?[\d,–\- ]{1,9}\]?$|^\[?[a-z*†‡]\]?$/i;

/** The [start, end) offsets in the sentence block.text[start, end) of each footnote marker. */
export function marksOf(block: Block, start: number, end: number): [number, number][] {
  const marks: [number, number][] = [];
  const known = new Map<Element, boolean>();
  for (let i = start; i < end; i++) {
    const element = block.nodes[i]?.parentElement;
    if (element == null) continue;
    let marker = known.get(element);
    if (marker === undefined) {
      const holder = element.closest(MARKER);
      marker = holder !== null && MARKER_TEXT.test(collapse(holder.textContent ?? ""));
      known.set(element, marker);
    }
    if (!marker) continue;
    const last = marks.at(-1);
    if (last !== undefined && last[1] === i - start) last[1]++;
    else marks.push([i - start, i - start + 1]);
  }
  return marks;
}

/** The offsets in the sentence block.text[start, end) where two boxes meet with no space. */
export function breaksOf(block: Block, start: number, end: number): number[] {
  const breaks: number[] = [];
  const boxes = new Map<Element, Element>();
  const boxOf = (element: Element): Element => {
    let box = boxes.get(element);
    if (box === undefined) {
      box = layoutBox(element);
      boxes.set(element, box);
    }
    return box;
  };
  for (let i = start + 1; i < end; i++) {
    const before = block.nodes[i - 1]?.parentElement;
    const after = block.nodes[i]?.parentElement;
    if (before == null || after == null || before === after) continue;
    if (block.text[i - 1] === " " || block.text[i] === " ") continue;
    if (boxOf(before) !== boxOf(after)) breaks.push(i - start);
  }
  return breaks;
}

/** The box an element's text is laid out in: the nearest element that isn't inline, or an
 * item of a flex or grid box, which is a box of its own whatever its display. An element
 * with `display: contents` has no box. */
function layoutBox(element: Element): Element {
  for (let at: Element | null = element; at !== null; at = at.parentElement) {
    const display = getComputedStyle(at).display;
    if (display === "contents") continue;
    if (!display.startsWith("inline")) return at;
    const parent = at.parentElement;
    if (parent !== null && /flex|grid/.test(getComputedStyle(parent).display)) return at;
  }
  return document.body;
}
```

`page/contract.d.ts`:

```diff
diff --git a/page/contract.d.ts b/page/contract.d.ts
index c896bf7..2dfe674 100644
--- a/page/contract.d.ts
+++ b/page/contract.d.ts
@@ -28,11 +28,16 @@ interface InitAnswer {
 
 /** A sentence's text exactly as on the page, with whitespace collapsed, and the index of the
  * paragraph it's in. An unplaced sentence isn't on the page, such as a byline that is only in the
- * page's metadata: it is read with nothing highlighted. */
+ * page's metadata: it is read with nothing highlighted. A placed one says what only the page can
+ * tell about its text, as offsets in `t` in UTF-16 units, each present only when there are some:
+ * the [start, end) of each footnote marker, which isn't spoken, and where two of the page's
+ * boxes meet with nothing between them in its text, which is spoken as a pause. */
 interface PageSentence {
   t: string;
   p: number;
   unplaced?: true;
+  marks?: [number, number][];
+  breaks?: number[];
 }
 
 /** The app's state on each tick: the sentence to highlight. */
```

`page/main.ts` (two regions: one whole-file Write):

```diff
diff --git a/page/main.ts b/page/main.ts
index 6b2265f..e7d084b 100644
--- a/page/main.ts
+++ b/page/main.ts
@@ -10,6 +10,7 @@
 import { type Block, extract } from "./extract";
 import { createHighlight } from "./highlight";
 import { listenForKeys } from "./keys";
+import { breaksOf, marksOf } from "./marks";
 import { type Located, locateSentences, rangeOf } from "./sentences";
 
 // A page injected twice keeps only the newest script.
@@ -42,10 +43,16 @@ const lector: LectorPage = {
     highlighted = -1;
     return {
       sentences: sentences.map((sentence) => {
-        const { nodes, paragraph } = blocks[sentence.block];
-        return nodes.length === 0
-          ? { t: sentence.text, p: paragraph, unplaced: true }
-          : { t: sentence.text, p: paragraph };
+        const block = blocks[sentence.block];
+        if (block.nodes.length === 0) {
+          return { t: sentence.text, p: block.paragraph, unplaced: true };
+        }
+        const answer: PageSentence = { t: sentence.text, p: block.paragraph };
+        const marks = marksOf(block, sentence.start, sentence.end);
+        if (marks.length > 0) answer.marks = marks;
+        const breaks = breaksOf(block, sentence.start, sentence.end);
+        if (breaks.length > 0) answer.breaks = breaks;
+        return answer;
       }),
     };
   },
```

`src/lector/core/session.py`:

```diff
diff --git a/src/lector/core/session.py b/src/lector/core/session.py
index c1c5a00..3a4c773 100644
--- a/src/lector/core/session.py
+++ b/src/lector/core/session.py
@@ -23,6 +23,11 @@ MAX_SPEED = 2.0
 class Sentence:
     text: str
     paragraph: int
+    # What only the page can tell about the text, as offsets in it: the [start, end) of each
+    # footnote marker, which isn't spoken, and where two of the page's boxes meet with nothing
+    # between them in its text ("40trees"), which is spoken as a pause.
+    marks: tuple[tuple[int, int], ...] = ()
+    breaks: tuple[int, ...] = ()
 
 
 @dataclass(frozen=True, slots=True)
```

`src/lector/safari/contract.py` (two regions: one whole-file Write):

```diff
diff --git a/src/lector/safari/contract.py b/src/lector/safari/contract.py
index b803f5e..db14524 100644
--- a/src/lector/safari/contract.py
+++ b/src/lector/safari/contract.py
@@ -79,15 +79,58 @@ def parse_commands(text: str) -> tuple[Command, ...]:
 
 
 def _sentence(item: object) -> Sentence:
+    fields = _fields(item, "t", "p", optional=("unplaced", "marks", "breaks"))
     # An unplaced sentence isn't on the page, so the page highlights nothing while it is read.
     # Only the page acts on that, so the session isn't told.
-    if isinstance(item, dict) and "unplaced" in item:
-        fields = _fields(item, "t", "p", "unplaced")
-        if fields["unplaced"] is not True:
-            raise ContractError(f"unplaced isn't true: {fields['unplaced']!r}")
-    else:
-        fields = _fields(item, "t", "p")
-    return Sentence(_text(fields["t"]), _index(fields["p"]))
+    if "unplaced" in fields and fields["unplaced"] is not True:
+        raise ContractError(f"unplaced isn't true: {fields['unplaced']!r}")
+    text = _text(fields["t"])
+    # The page counts in UTF-16 units, as JavaScript strings do; Python counts characters.
+    at = _characters(text)
+    marks = _marks(fields.get("marks", []), at)
+    breaks = _breaks(fields.get("breaks", []), at, len(text))
+    return Sentence(text, _index(fields["p"]), marks, breaks)
+
+
+def _characters(text: str) -> dict[int, int]:
+    """For each UTF-16 offset in the text that falls between two characters, the character
+    offset there. An offset inside a character that takes two units, such as an emoji, isn't one."""
+    at: dict[int, int] = {}
+    units = 0
+    for index, character in enumerate(text):
+        at[units] = index
+        units += 2 if ord(character) > 0xFFFF else 1
+    at[units] = len(text)
+    return at
+
+
+def _offset(value: object, at: dict[int, int]) -> int:
+    if isinstance(value, bool) or not isinstance(value, int) or value not in at:
+        raise ContractError(f"not an offset in the sentence: {value!r}")
+    return at[value]
+
+
+def _marks(value: object, at: dict[int, int]) -> tuple[tuple[int, int], ...]:
+    if not isinstance(value, list):
+        raise ContractError(f"marks isn't a list: {value!r}")
+    marks: list[tuple[int, int]] = []
+    for mark in value:
+        if not isinstance(mark, list) or len(mark) != 2:
+            raise ContractError(f"a mark isn't a start and an end: {mark!r}")
+        start, end = _offset(mark[0], at), _offset(mark[1], at)
+        if start >= end or (marks and start < marks[-1][1]):
+            raise ContractError(f"marks overlap or are out of order: {value!r}")
+        marks.append((start, end))
+    return tuple(marks)
+
+
+def _breaks(value: object, at: dict[int, int], length: int) -> tuple[int, ...]:
+    if not isinstance(value, list):
+        raise ContractError(f"breaks isn't a list: {value!r}")
+    breaks = tuple(_offset(point, at) for point in value)
+    if any(not 0 < point < length for point in breaks) or list(breaks) != sorted(set(breaks)):
+        raise ContractError(f"breaks aren't inside the sentence, in order: {value!r}")
+    return breaks
 
 
 def _command(item: object) -> Command:
@@ -129,9 +172,9 @@ def _load(text: str) -> object:
         raise ContractError(f"not JSON: {error}") from error
 
 
-def _fields(value: object, *names: str) -> dict[str, object]:
-    """The object's fields, which must be exactly these."""
-    if not isinstance(value, dict) or set(value) != set(names):
+def _fields(value: object, *names: str, optional: tuple[str, ...] = ()) -> dict[str, object]:
+    """The object's fields, which must be exactly these, and any of the optional ones."""
+    if not isinstance(value, dict) or not set(names) <= set(value) <= {*names, *optional}:
         raise ContractError(f"expected an object with {', '.join(names)}: {value!r}")
     return value
 
```

- [x] **Step 5: Run the tests, then the gates**

Run: `uv run pytest tests/safari/test_contract.py tests/page/test_page_script.py -q`
Expected: `116 passed`.

Run: `uv run pytest -q` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: `469 passed, 2 xfailed`; ruff `All checks passed!`; `69 files already formatted`; basedpyright `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 17 files … No fixes applied.`

- [x] **Step 6: Commit (owner)**: `Send each sentence's footnote markers and box boundaries to the app, as offsets in its text`

## Task 3: The spoken text and its map, with what only the page can tell

`lector.core.spoken` makes what Kokoro is given: the page text with the footnote markers left out and a pause where two boxes meet, and for each spoken character the span of page text it stands for. The rules that work on the text alone come in Tasks 4 to 6, each added to `_RULES`; here the list is empty.

- [x] **Step 1: Write the failing tests** in `tests/core/test_spoken.py` (new)

```python
"""What Kokoro is given for a sentence, and the map from it back to the page text. The cases
are from the corpus the rules were chosen on by ear."""

import pytest

from lector.core.session import Sentence
from lector.core.spoken import Spoken, spoken


def assert_maps_into(sentence: Sentence, result: Spoken) -> None:
    """Every spoken character stands for a span of the sentence, in the sentence's order."""
    assert len(result.source) == len(result.text)
    assert all(0 <= start <= end <= len(sentence.text) for start, end in result.source)
    starts = [start for start, _ in result.source]
    assert starts == sorted(starts)


def say(text: str, marks: tuple[tuple[int, int], ...] = (), breaks: tuple[int, ...] = ()) -> str:
    """The sentence as spoken, its map checked on the way."""
    sentence = Sentence(text, 0, marks, breaks)
    result = spoken(sentence)
    assert_maps_into(sentence, result)
    return result.text


# The map


def test_a_sentence_with_nothing_to_change_is_spoken_as_on_the_page() -> None:
    sentence = Sentence("Dr. Ada Park walked the rows at dawn.", 0)
    result = spoken(sentence)
    assert result.text == sentence.text
    assert result.source == tuple((i, i + 1) for i in range(len(sentence.text)))


def test_a_pause_stands_for_the_empty_span_where_it_was_put() -> None:
    sentence = Sentence("40trees still bear fruit.", 0, breaks=(2,))
    result = spoken(sentence)
    assert result.text == "40, trees still bear fruit."
    assert result.source[2:4] == ((2, 2), (2, 2))
    assert result.source[4] == (2, 3)
    assert_maps_into(sentence, result)


def test_text_after_a_dropped_marker_keeps_its_own_spans() -> None:
    sentence = Sentence("A crate.1 Then nine.", 0, marks=((8, 9),))
    result = spoken(sentence)
    assert result.text == "A crate. Then nine."
    assert result.source[9:13] == ((10, 11), (11, 12), (12, 13), (13, 14))
    assert_maps_into(sentence, result)


# What only the page can tell


@pytest.mark.parametrize(
    ("text", "marks", "said"),
    [
        (
            "The first harvest filled a single crate.1 The second filled nine.",
            ((40, 41),),
            "The first harvest filled a single crate. The second filled nine.",
        ),
        (
            "Literature, and Informatics1 and more.",
            ((27, 28),),
            "Literature, and Informatics and more.",
        ),
        ("Stengers studied chemistry.[2]", ((27, 30),), "Stengers studied chemistry."),
        ("Mellitus (DM).1,2 Veterinarians", ((14, 17),), "Mellitus (DM). Veterinarians"),
        ("Ball 1", ((5, 6),), "Ball"),
        ("2]", ((0, 2),), ""),
    ],
)
def test_footnote_markers_are_not_spoken(
    text: str, marks: tuple[tuple[int, int], ...], said: str
) -> None:
    assert say(text, marks=marks) == said


@pytest.mark.parametrize(
    ("text", "breaks", "said"),
    [
        ("list 1 of 4European diplomats", (11,), "list 1 of 4, European diplomats"),
        ("1 of 5 stars2 of 5 stars", (12,), "1 of 5 stars, 2 of 5 stars"),
        ("85%Employees in key functions", (3,), "85%, Employees in key functions"),
        # Punctuation is already a pause.
        ("The short link 38VTUvK, opens new tab", (22,), "The short link 38VTUvK, opens new tab"),
        # A drop cap is a letter in a box of its own, the rest of its word in the next.
        ("Several rows of trees", (1,), "Several rows of trees"),
        ("In S everal", (4,), "In S everal"),
    ],
)
def test_a_pause_goes_where_two_boxes_meet(text: str, breaks: tuple[int, ...], said: str) -> None:
    assert say(text, breaks=breaks) == said


def test_no_pause_goes_inside_or_beside_a_dropped_marker() -> None:
    assert say("Revenue1Growth", marks=((7, 8),), breaks=(7, 8)) == "RevenueGrowth"
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/core/test_spoken.py -q`
Expected: FAIL, `1 error`: `ModuleNotFoundError: No module named 'lector.core.spoken'`.

- [x] **Step 3: Implement** in `src/lector/core/spoken.py` (new)

```python
"""What Kokoro is given for a sentence: its page text, read as people say it, and for each
character of that, the part of the page text it stands for.

The page text is what the page shows and highlights; it never changes. The spoken text drops
what isn't said aloud (footnote markers, citation brackets) and spells out what Kokoro would
misread ("5:00", "$5.2M", "CLAUDE_CONFIG_DIR"), so the word highlight can find each spoken word
on the page from the map. The rules were chosen by ear on real articles.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

from lector.core.session import Sentence


@dataclass(frozen=True, slots=True)
class Spoken:
    """A sentence as spoken. Each character of `text` has a span [start, end) of the page text
    it stands for: its own character when it is the page's, the whole of what it replaced
    otherwise, and an empty span where it was put in, such as a pause."""

    text: str
    source: tuple[tuple[int, int], ...]


def spoken(sentence: Sentence) -> Spoken:
    draft = _Draft(sentence.text)
    _page_marks(draft, sentence)
    for rule in _RULES:
        rule(draft)
    draft.sub(r"\s+", " ")
    draft.sub(r"^ | $", "")
    return Spoken(draft.text, tuple(draft.source))


# Punctuation Kokoro already pauses at.
PAUSES = ",;:.!?"
# What may follow a dropped piece of text for the space before it to go too.
DROPS_SPACE = " .,;:!?)]”’"


class _Draft:
    """The spoken text as the rules make it, with the page span behind each character."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.source = [(i, i + 1) for i in range(len(text))]

    def replace(self, start: int, end: int, new: str) -> None:
        """Replace text[start:end] with new. The characters both share at either end keep
        their own spans; the rest stand for the whole of what they replace."""
        old = self.text[start:end]
        while old and new and old[0] == new[0]:
            old, new, start = old[1:], new[1:], start + 1
        while old and new and old[-1] == new[-1]:
            old, new, end = old[:-1], new[:-1], end - 1
        if start < end:
            span = (self.source[start][0], self.source[end - 1][1])
        else:
            at = self.source[start - 1][1] if start > 0 else 0
            span = (at, at)
        self.text = self.text[:start] + new + self.text[end:]
        self.source[start:end] = [span] * len(new)

    def drop(self, start: int, end: int) -> None:
        """Leave out text[start:end], and the space before it when a space or punctuation
        follows ("a word [12] then", "a crate.1 The"), and the brackets left empty around it."""
        text = self.text
        followed = end == len(text) or text[end] in DROPS_SPACE
        while start > 0 and text[start - 1] == " " and followed:
            start -= 1
        if start > 0 and end < len(text) and text[start - 1] == "(" and text[end] == ")":
            start, end = start - 1, end + 1
            while start > 0 and text[start - 1] == " ":
                start -= 1
        self.replace(start, end, "")

    def sub(self, pattern: str, replacement: str | Callable[[re.Match[str]], str]) -> None:
        """Replace every match, as `re.sub` would, keeping each character's span."""
        for match in reversed(list(re.finditer(pattern, self.text))):
            new = replacement(match) if callable(replacement) else match.expand(replacement)
            if new != match.group(0):
                self.replace(match.start(), match.end(), new)


# --- What only the page can tell ---------------------------------------------------------------


def _page_marks(draft: _Draft, sentence: Sentence) -> None:
    """Drop the footnote markers and pause where two boxes meet, while the draft is still the
    page text the offsets count in. A pause isn't put beside punctuation, which is one, or
    after a drop cap: a letter in a box of its own at the start of a word ("S" and "everal")."""
    text = sentence.text
    edits: list[tuple[int, int, str | None]] = [(start, end, None) for start, end in sentence.marks]
    for at in sentence.breaks:
        drop_cap = text[at - 1].isalpha() and (at == 1 or text[at - 2] == " ")
        marked = any(start <= at <= end for start, end in sentence.marks)
        beside_punctuation = text[at - 1] in PAUSES or text[at] in PAUSES
        if not drop_cap and not marked and not beside_punctuation:
            edits.append((at, at, ", "))
    for start, end, new in sorted(edits, key=lambda edit: edit[0], reverse=True):
        if new is None:
            draft.drop(start, end)
        else:
            draft.replace(start, end, new)


# The rules that change the text, in the order they run.
_RULES: tuple[Callable[[_Draft], None], ...] = ()
```

- [x] **Step 4: Run the tests, then the gates**

Run: `uv run pytest tests/core/test_spoken.py tests/test_import_boundary.py -q`
Expected: `17 passed` (the import-boundary test imports every module under `lector.core`, the new one included).

Run: `uv run pytest -q` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: `485 passed, 2 xfailed`; ruff `All checks passed!`; `71 files already formatted`; basedpyright `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 17 files … No fixes applied.`

- [x] **Step 5: Commit (owner)**: `Make each sentence's spoken text, without its footnote markers and with a pause where two boxes meet, mapped to the page text`

## Task 4: Citations, the tilde, web addresses, site names, emails and underscored names

What is dropped (a bracketed citation the page doesn't mark, a tilde before a number) and what is said as people say it (a web address in full with "dot" and "slash", a site name or email with "dot" and "at" and its words split, an underscored name as words). The word split reads misaki's dictionaries, so the module gains three imports at its top as well as its rules at its end.

- [x] **Step 1: Write the failing tests**, appended to `tests/core/test_spoken.py`

```diff
diff --git a/tests/core/test_spoken.py b/tests/core/test_spoken.py
index c33389e..e8dce37 100644
--- a/tests/core/test_spoken.py
+++ b/tests/core/test_spoken.py
@@ -97,3 +97,115 @@ def test_a_pause_goes_where_two_boxes_meet(text: str, breaks: tuple[int, ...], s
 
 def test_no_pause_goes_inside_or_beside_a_dropped_marker() -> None:
     assert say("Revenue1Growth", marks=((7, 8),), breaks=(7, 8)) == "RevenueGrowth"
+
+
+# Dropped
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        ("Stengers studied chemistry.[2] She taught.", "Stengers studied chemistry. She taught."),
+        (
+            "[1][2] A countercultural movement expresses it.",
+            "A countercultural movement expresses it.",
+        ),
+        ("It was true [3–5], and [citation needed] known.", "It was true, and known."),
+        ("A letter note [a] here.", "A letter note here."),
+        ("[1]", ""),
+        # A bracketed year isn't a citation.
+        ("Google Chrome for FREE [2023]", "Google Chrome for FREE [2023]"),
+    ],
+)
+def test_citation_brackets_are_not_spoken(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        ("So I wrote ~25 lines of SQL.", "So I wrote 25 lines of SQL."),
+        ("A ~50% chance of it.", "A 50% chance of it."),
+        ("rustc + Cargo~3 minbuild", "rustc + Cargo 3 minbuild"),
+        # Not before a number: a path in a home folder.
+        ("Create ~/.claude-zai first.", "Create ~/.claude-zai first."),
+    ],
+)
+def test_a_tilde_before_a_number_is_not_spoken(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+# Addresses and names
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        (
+            "Forked from: https://forge.ed3d.net/ed3dnet/snippets/notes.md",
+            "Forked from: forge dot ed3d dot net slash ed3dnet slash snippets slash notes dot md",
+        ),
+        (
+            "It is here: https://www.amazon.com/dp/1609184963/.",
+            "It is here: amazon dot com slash dp slash 1609184963.",
+        ),
+        (
+            "Published: https://doi.org/10.1038/s41598-023-40125-5",
+            "Published: doi dot org slash 10 dot 1038 slash s41598-023-40125-5",
+        ),
+        ("See www.reddit.com/r/rust today.", "See reddit dot com slash r slash rust today."),
+    ],
+)
+def test_a_web_address_is_said_in_full_as_people_say_one(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        ("(c) Copyright skillsyouneed.com", "(c) Copyright skills you need dot com"),
+        (
+            "It’s as easy as thispersondoesnotexist.com.",
+            "It’s as easy as this person does not exist dot com.",
+        ),
+        ("forum.defcon.org", "forum dot defcon dot org"),
+        (
+            "Track it via techpolicytracker.org, where",
+            "Track it via tech policy tracker dot org, where",
+        ),
+        # A name the dictionary can't split, or a short one, stays whole.
+        (
+            "Read it on newyorker.com and reddit.com.",
+            "Read it on newyorker dot com and reddit dot com.",
+        ),
+        (
+            "Damien Williams, damien.p.williams@charlotte.edu, is",
+            "Damien Williams, damien dot p dot williams at charlotte dot edu, is",
+        ),
+        ("Wood mw337@kent.ac.uk, Karen", "Wood mw337 at kent dot ac dot uk, Karen"),
+    ],
+)
+def test_a_site_or_email_is_said_with_dot_and_at_and_its_words_apart(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        ("Even when CLAUDE_CONFIG_DIR is set.", "Even when claude config dir is set."),
+        (
+            "Five tables: zines, zine_products and orders.",
+            "Five tables: zines, zine products and orders.",
+        ),
+        ("SELECT 1337, pg_typeof(1337);", "SELECT 1337, pg typeof(1337);"),
+        ("Box::into_raw_with_allocator", "Box::into raw with allocator"),
+        ("Ends with CLAUDE_CONFIG_DIR.", "Ends with claude config dir."),
+        ("Edit parse_all.rs first.", "Edit parse_all.rs first."),
+        ("The __asm__ line is there.", "The asm line is there."),
+        ("I said ___.", "I said ___."),
+        # Not inside a path: the path is read as written.
+        ("See main/2026-02-18_z-ai notes.", "See main/2026-02-18_z-ai notes."),
+    ],
+)
+def test_a_name_joined_with_underscores_is_said_as_words(text: str, said: str) -> None:
+    assert say(text) == said
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/core/test_spoken.py -q`
Expected: FAIL, `25 failed, 21 passed`: every new case but the five that already read as written (a bracketed year, a tilde before a path, an underscored name in a path, a file name, and a blank of underscores).

- [x] **Step 3: Implement** in `src/lector/core/spoken.py` (two regions: one whole-file Write)

```diff
diff --git a/src/lector/core/spoken.py b/src/lector/core/spoken.py
index 9a7bb41..4c87aa4 100644
--- a/src/lector/core/spoken.py
+++ b/src/lector/core/spoken.py
@@ -7,6 +7,9 @@ misread ("5:00", "$5.2M", "CLAUDE_CONFIG_DIR"), so the word highlight can find e
 on the page from the map. The rules were chosen by ear on real articles.
 """
 
+import functools
+import importlib.resources
+import json
 import re
 from collections.abc import Callable
 from dataclasses import dataclass
@@ -106,5 +109,219 @@ def _page_marks(draft: _Draft, sentence: Sentence) -> None:
             draft.replace(start, end, new)
 
 
-# The rules that change the text, in the order they run.
-_RULES: tuple[Callable[[_Draft], None], ...] = ()
+# --- Dropped ------------------------------------------------------------------------------------
+
+CITATION = r"\[(?:\d{1,3}[a-z]?(?:\s*[,–-]\s*\d{1,3}[a-z]?)*|citation needed|note \d+|[a-z])\]"
+
+
+def _citations(draft: _Draft) -> None:
+    """A bracketed citation the page doesn't mark: "[12]", "[3–5]", "[citation needed]",
+    "[a]". A bracketed year ("[2023]") isn't one."""
+    for match in reversed(list(re.finditer(CITATION, draft.text))):
+        draft.drop(match.start(), match.end())
+
+
+def _tilde(draft: _Draft) -> None:
+    """ "~25" is said as "25": "roughly" is a word the author didn't write. Between a word and a
+    number ("Cargo~3 min") it becomes a space."""
+    draft.sub(r"(?<!\w)~\s?(?=\d)", "")
+    draft.sub(r"(?<=\w)~(?=\d)", " ")
+
+
+# --- Addresses and names --------------------------------------------------------------------------
+
+URL = r"\b(?:https?://|www\.)[^\s<>()\"“”]+"
+TLD = r"(?:com|org|net|edu|gov|io|ai|dev|app|co|uk|us|ca|au|de|fr|me|rs|tv|fm|info|xyz)"
+DOMAIN = rf"(?<![@/\w.-])(?:[a-z0-9-]+\.)+{TLD}\b(?![\w/@-])"
+EMAIL = r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"
+# Punctuation that ends a sentence or a clause after an address, not part of it.
+TRAILING = ".,;:!?)’”"
+
+
+def _web_addresses(draft: _Draft) -> None:
+    """A web address in full as people say one: without "https" or "www", with "dot" and
+    "slash" ("forge dot ed3d dot net slash snippets")."""
+
+    def say(match: re.Match[str]) -> str:
+        whole = match.group(0)
+        url = whole.rstrip(TRAILING)
+        bare = re.sub(r"^(?:https?://)?(?:www\.)?", "", url)
+        host, _, path = bare.partition("/")
+        parts = [_host(host)] + [part.replace(".", " dot ") for part in path.split("/") if part]
+        return " slash ".join(parts) + whole[len(url) :]
+
+    draft.sub(URL, say)
+
+
+def _sites_and_emails(draft: _Draft) -> None:
+    """A site's name or an email address with "dot" and "at", the run-together words of each
+    part split where the dictionary finds them ("skills you need dot com")."""
+
+    def email(match: re.Match[str]) -> str:
+        local, domain = match.group(0).split("@", 1)
+        return " dot ".join(local.split(".")) + " at " + _host(domain)
+
+    draft.sub(EMAIL, email)
+    draft.sub(DOMAIN, lambda match: _host(match.group(0)))
+
+
+def _host(host: str) -> str:
+    labels = host.lower().removeprefix("www.").split(".")
+    return " dot ".join(" ".join(_words(label)) for label in labels)
+
+
+# Not inside a path or a file name ("main/2026_notes", "parse_all.rs"), but before a full stop.
+NAME = r"(?<![\w/.-])\w+(?:_\w+)+(?![\w/-]|\.\w)"
+
+
+def _underscored_names(draft: _Draft) -> None:
+    """A name joined with underscores as words, an all-capitals part in lower case:
+    "CLAUDE_CONFIG_DIR" as "claude config dir"."""
+
+    def say(match: re.Match[str]) -> str:
+        parts = [part for part in match.group(0).split("_") if part]
+        if not parts:  # a blank to fill in ("I said ___.")
+            return match.group(0)
+        return " ".join(part.lower() if part.isupper() else part for part in parts)
+
+    draft.sub(NAME, say)
+
+
+# --- Splitting run-together words -----------------------------------------------------------------
+
+# Short words a split may use however short; other pieces of two letters or fewer aren't words.
+COMMON_SHORT = frozenset(
+    {
+        "a",
+        "i",
+        "an",
+        "as",
+        "at",
+        "be",
+        "by",
+        "do",
+        "go",
+        "he",
+        "if",
+        "in",
+        "is",
+        "it",
+        "me",
+        "my",
+        "no",
+        "of",
+        "on",
+        "or",
+        "so",
+        "to",
+        "up",
+        "us",
+        "we",
+        "you",
+        "the",
+        "and",
+        "for",
+        "not",
+        "are",
+        "was",
+        "can",
+        "but",
+        "our",
+        "new",
+        "all",
+        "one",
+        "two",
+        "ten",
+        "get",
+        "how",
+        "why",
+        "who",
+        "out",
+        "off",
+        "now",
+        "day",
+        "way",
+        "big",
+        "top",
+        "art",
+        "law",
+        "web",
+        "dev",
+        "pro",
+        "hub",
+        "ink",
+        "age",
+        "air",
+        "sun",
+        "sea",
+        "man",
+        "men",
+        "war",
+        "end",
+    }
+)
+# A run shorter than this is left whole: short names ("reddit", "github") are more often a name
+# than words run together.
+SPLIT_LENGTH = 8
+
+
+@functools.cache
+def _lexicon() -> tuple[frozenset[str], frozenset[str]]:
+    """Kokoro's own pronunciation dictionaries (misaki's): the words it is surest of, and the
+    rest."""
+    data = importlib.resources.files("misaki").joinpath("data")
+
+    def words(name: str) -> frozenset[str]:
+        entries = json.loads(data.joinpath(name).read_text(encoding="utf-8"))
+        return frozenset(word.lower() for word in entries if word.isalpha())
+
+    gold = words("us_gold.json")
+    return gold, words("us_silver.json") - gold
+
+
+def _words(run: str) -> list[str]:
+    """The words a run of letters is made of ("skillsyouneed" as "skills you need"), or the run
+    whole when it is short, is a word itself, or doesn't split into words cheaply."""
+    text = run.lower()
+    gold, silver = _lexicon()
+    if len(text) < SPLIT_LENGTH or not text.isalpha() or text in gold:
+        return [run]
+
+    def cost(piece: str) -> float | None:
+        if piece not in gold and piece not in silver:
+            return None
+        if len(piece) <= 2 and piece not in COMMON_SHORT:
+            return None
+        extra = 2 if len(piece) == 3 and piece not in COMMON_SHORT else 0
+        return (1.0 if piece in gold else 2.5) + extra
+
+    @functools.cache
+    def best(i: int) -> tuple[float, tuple[str, ...]] | None:
+        if i == len(text):
+            return 0.0, ()
+        found: tuple[float, tuple[str, ...]] | None = None
+        for j in range(i + 1, len(text) + 1):
+            piece_cost = cost(text[i:j])
+            rest = best(j) if piece_cost is not None else None
+            if piece_cost is not None and rest is not None:
+                total = piece_cost + rest[0]
+                if found is None or total < found[0]:
+                    found = (total, (text[i:j], *rest[1]))
+        return found
+
+    found = best(0)
+    # A split whose pieces cost much more than a common word each was guessed, not found.
+    if found is None or len(found[1]) < 2 or found[0] > 1.6 * len(found[1]):
+        return [run]
+    return list(found[1])
+
+
+# The rules that change the text, in the order they run: a web address before the names inside
+# it.
+_RULES: tuple[Callable[[_Draft], None], ...] = (
+    _citations,
+    _tilde,
+    _web_addresses,
+    _sites_and_emails,
+    _underscored_names,
+)
```

- [x] **Step 4: Run the tests, then the gates**

Run: `uv run pytest tests/core/test_spoken.py tests/test_import_boundary.py -q`
Expected: `47 passed`.

Run: `uv run pytest -q` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: `515 passed, 2 xfailed`; ruff `All checks passed!`; `71 files already formatted`; basedpyright `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 17 files … No fixes applied.`

- [x] **Step 5: Commit (owner)**: `Drop citation brackets and a tilde before a number, and say web addresses, sites, emails and underscored names as people do`

## Task 5: Numbers

Times, K/M/B, ranges, comparison signs, multipliers and "#1", in that order: a scale before a range ("$16-40M"), and both before a comparison or a multiplier reads their numbers. The first test checks what a replaced stretch stands for in the map, on a time.

- [x] **Step 1: Write the failing tests**, appended to `tests/core/test_spoken.py`

```diff
diff --git a/tests/core/test_spoken.py b/tests/core/test_spoken.py
index e8dce37..aa53c7f 100644
--- a/tests/core/test_spoken.py
+++ b/tests/core/test_spoken.py
@@ -209,3 +209,112 @@ def test_a_site_or_email_is_said_with_dot_and_at_and_its_words_apart(text: str,
 )
 def test_a_name_joined_with_underscores_is_said_as_words(text: str, said: str) -> None:
     assert say(text) == said
+
+
+# Numbers
+
+
+def test_what_a_rule_says_instead_stands_for_what_it_replaced() -> None:
+    sentence = Sentence("Meet at 5:00 today.", 0)
+    result = spoken(sentence)
+    assert result.text == "Meet at 5 o'clock today."
+    # The "5" both share keeps its own span; the rest stands for ":00".
+    assert result.source[8] == (8, 9)
+    assert set(result.source[9:17]) == {(9, 12)}
+    assert result.source[-6:] == tuple((i, i + 1) for i in range(13, 19))
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        ("Jul 13, 2023 9:00 AM", "Jul 13, 2023 9 AM"),
+        ("October 16, 2024 at 6:05 a.m.", "October 16, 2024 at 6 oh 5 a.m."),
+        ("It starts at 5:00, then stops.", "It starts at 5 o'clock, then stops."),
+        ("Nov 12, 2026 at 3:35 PM EST", "Nov 12, 2026 at 3 35 PM EST"),
+        ("05:51", "5 51"),
+        # A clock time to the second isn't a time of day said this way.
+        ("Logged 12:30:45 exactly.", "Logged 12:30:45 exactly."),
+    ],
+)
+def test_a_time_is_said_as_people_say_one(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        (
+            "A post-tax income of $100k/yr in 1969.",
+            "A post-tax income of $100 thousand a year in 1969.",
+        ),
+        ('"$5.2M/yr", via a link', '"$5.2 million a year", via a link'),
+        ("From $16-40M down to less.", "From $16 to 40 million down to less."),
+        ("He owns more than 870m shares.", "He owns more than 870 million shares."),
+        ("wiping $180bn (£135bn) off", "wiping $180 billion (£135 billion) off"),
+        ("This post is 30k words long.", "This post is 30 thousand words long."),
+        ("Qwen 3.8 27B on my laptop", "Qwen 3.8 27 billion on my laptop"),
+        # A resolution keeps its letter, and a model's name isn't a number.
+        ("Around 20 minutes of 4K video.", "Around 20 minutes of 4K video."),
+        ('"qwen/qwen3.5-397b-a17b"', '"qwen/qwen3.5-397b-a17b"'),
+    ],
+)
+def test_k_m_and_b_are_said_as_thousand_million_and_billion(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        ("Showing 1-50 of 51", "Showing 1 to 50 of 51"),
+        ("It took about 6-9 months.", "It took about 6 to 9 months."),
+        ("From 15–18 October.", "From 15 to 18 October."),
+        ("(c) 2011-2026", "(c) 2011 to 2026"),
+        # A date isn't a range.
+        ("Measured 2026-11-12.", "Measured 2026-11-12."),
+    ],
+)
+def test_a_range_is_said_with_to(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        ("n = 24, p < 0.001).", "n = 24, p less than 0.001)."),
+        ("Disk capacity (>= 2GB) and", "Disk capacity (greater than or equal to 2GB) and"),
+        ("With <= 20 employees.", "With less than or equal to 20 employees."),
+        ("Customers ≥ $100K revenue", "Customers greater than or equal to $100 thousand revenue"),
+        ("A >10% chance of it.", "A greater than 10% chance of it."),
+        (">11,900", "greater than 11,900"),
+        # The words before it already say it.
+        ("For more than >5 minutes at once.", "For more than 5 minutes at once."),
+        # Not before a number: code.
+        ("if (x < y) return", "if (x < y) return"),
+    ],
+)
+def test_a_comparison_sign_is_said_in_words(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        ("It was 18x faster.", "It was 18 times faster."),
+        ("Slower: 1.12× the time on x64.", "Slower: 1.12 times the time on x64."),
+        ("About 2.1x the cost.", "About 2.1 times the cost."),
+        ("Yield: 3 to 4 servings 1x", "Yield: 3 to 4 servings 1 time"),
+        ('"5826298 x 5826899 x 582697 in"', '"5826298 times 5826899 times 582697 in"'),
+        ("16.5 × 16 cm on the monitor.", "16.5 times 16 cm on the monitor."),
+        (">12x", "greater than 12 times"),
+        # Not a multiplier: hexadecimal, and an x before a number.
+        ("The value 0x1F on x64.", "The value 0x1F on x64."),
+    ],
+)
+def test_a_multiplier_is_said_as_times(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+def test_a_number_sign_before_a_number_is_said_as_number() -> None:
+    assert say("A case that result #10 is fine, #hashtag.") == (
+        "A case that result number 10 is fine, #hashtag."
+    )
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/core/test_spoken.py -q`
Expected: FAIL, `32 failed, 52 passed`: every new case but the six that already read as written (a clock time to the second, a resolution, a model's name, a date, a sign in code, and hexadecimal beside an x before a number).

- [x] **Step 3: Implement** in `src/lector/core/spoken.py` (one region, at the end)

```diff
diff --git a/src/lector/core/spoken.py b/src/lector/core/spoken.py
index 4c87aa4..3a327d0 100644
--- a/src/lector/core/spoken.py
+++ b/src/lector/core/spoken.py
@@ -316,12 +316,104 @@ def _words(run: str) -> list[str]:
     return list(found[1])
 
 
+# --- Numbers ----------------------------------------------------------------------------------
+
+TIME = r"(?<!:)\b(\d{1,2}):(\d\d)\b(?!:)(\s?[AaPp]\.?[Mm]\b\.?)?"
+
+
+def _times(draft: _Draft) -> None:
+    """ "5:00" as "5 o'clock", "9:05" as "9 oh 5", "3:35" as "3 35", "9:00 AM" as "9 AM"."""
+
+    def say(match: re.Match[str]) -> str:
+        hour = match.group(1).lstrip("0") or "12"
+        minute, meridiem = match.group(2), match.group(3) or ""
+        if minute == "00":
+            return f"{hour}{meridiem}" if meridiem else f"{hour} o'clock"
+        if minute.startswith("0"):
+            return f"{hour} oh {minute[1]}{meridiem}"
+        return f"{hour} {minute}{meridiem}"
+
+    draft.sub(TIME, say)
+
+
+SCALE = {"k": "thousand", "m": "million", "b": "billion", "bn": "billion"}
+SCALED = r"(?<![\w.-])([$£€]?)(\d[\d.,]*)(?:\s?[–-]\s?(\d[\d.,]*))?\s?(bn|[kKmMbB])\b(?!-)"
+
+
+def _scales(draft: _Draft) -> None:
+    """K, M and B after a number as thousand, million and billion ("$5.2M", "870m shares",
+    "$16-40M"), and "/yr" as "a year". A screen resolution keeps its letter ("4K")."""
+
+    def say(match: re.Match[str]) -> str:
+        sign, number, upper, letter = match.groups()
+        if not sign and not upper and letter == "K" and re.fullmatch(r"\d", number):
+            return match.group(0)
+        span = f"{number} to {upper}" if upper else number
+        return f"{sign}{span} {SCALE[letter.lower()]}"
+
+    draft.sub(SCALED, say)
+    draft.sub(r"/yr\b", " a year")
+
+
+RANGE = r"(?<![\w.-])(\d+)\s?[–-]\s?(\d+)(?![\w-])"
+
+
+def _ranges(draft: _Draft) -> None:
+    """ "1-3" and "15–18" as "1 to 3" and "15 to 18". A date ("2026-11-12") isn't a range."""
+    draft.sub(RANGE, r"\1 to \2")
+
+
+SIGNS = {
+    ">=": "greater than or equal to",
+    "<=": "less than or equal to",
+    "≥": "greater than or equal to",
+    "≤": "less than or equal to",
+    ">": "greater than",
+    "<": "less than",
+}
+SIGN = r"(?<![\w<>=-])(>=|<=|≥|≤|>|<)\s?(?=[$£€]?\d)"
+# Words just before a sign that already say it ("more than >5 minutes").
+ALREADY_SAID = r"(?:(?:more|greater|fewer|less) than|at (?:least|most)|over|under|above|below)\s*$"
+
+
+def _comparisons(draft: _Draft) -> None:
+    """A comparison sign before a number in words, or dropped where the words before it
+    already say it. Kokoro says nothing for > and <."""
+
+    def say(match: re.Match[str]) -> str:
+        if re.search(ALREADY_SAID, draft.text[: match.start()]):
+            return ""
+        return SIGNS[match.group(1)] + " "
+
+    draft.sub(SIGN, say)
+
+
+MULTIPLIER = r"\b(\d+(?:\.\d+)?)\s?[×x](?=\W|$)"
+
+
+def _multipliers(draft: _Draft) -> None:
+    """An x or × after a number as "times" ("12x faster", "5826298 x 5826899"), "time" after 1."""
+    draft.sub(MULTIPLIER, lambda m: f"{m.group(1)} {'time' if m.group(1) == '1' else 'times'}")
+
+
+def _number_signs(draft: _Draft) -> None:
+    """ "#1" as "number 1"."""
+    draft.sub(r"(?<!\w)#(?=\d)", "number ")
+
+
 # The rules that change the text, in the order they run: a web address before the names inside
-# it.
+# it, a scale before a range ("$16-40M"), and a range before a comparison or a multiplier reads
+# its numbers.
 _RULES: tuple[Callable[[_Draft], None], ...] = (
     _citations,
     _tilde,
     _web_addresses,
     _sites_and_emails,
     _underscored_names,
+    _times,
+    _scales,
+    _ranges,
+    _comparisons,
+    _multipliers,
+    _number_signs,
 )
```

- [x] **Step 4: Run the tests, then the gates**

Run: `uv run pytest tests/core/test_spoken.py tests/test_import_boundary.py -q`
Expected: `85 passed`.

Run: `uv run pytest -q` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: `553 passed, 2 xfailed`; ruff `All checks passed!`; `71 files already formatted`; basedpyright `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 17 files … No fixes applied.`

- [x] **Step 5: Commit (owner)**: `Say times, K M and B, ranges, comparison signs, multipliers and number signs as people do`

## Task 6: "e.g.", "i.e." and Roman numerals, and what stays as Kokoro says it

The last two rules, and a test that what Kokoro already says well ("U.S.", "etc.", "et al.", acronyms, years, money, "&", "±") is left as it is.

- [x] **Step 1: Write the failing tests**, appended to `tests/core/test_spoken.py`

```diff
diff --git a/tests/core/test_spoken.py b/tests/core/test_spoken.py
index aa53c7f..d6766b2 100644
--- a/tests/core/test_spoken.py
+++ b/tests/core/test_spoken.py
@@ -318,3 +318,54 @@ def test_a_number_sign_before_a_number_is_said_as_number() -> None:
     assert say("A case that result #10 is fine, #hashtag.") == (
         "A case that result number 10 is fine, #hashtag."
     )
+
+
+# Words
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        ("Identical to e.g. contamination.", "Identical to for example contamination."),
+        ("Processes (e.g., infection), trauma.", "Processes (for example, infection), trauma."),
+        ("Were “congruent,” i.e., matched.", "Were “congruent,” that is, matched."),
+        ("E.g. this one.", "For example this one."),
+    ],
+)
+def test_e_g_and_i_e_are_said_in_english(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        ("CHAPTER II: COMPLEXITY", "CHAPTER 2: COMPLEXITY"),
+        ("Roots in World War II.", "Roots in World War 2."),
+        ("Detected on a lead II electrocardiogram.", "Detected on a lead 2 electrocardiogram."),
+        ("Final Fantasy XIV has, at last,", "Final Fantasy 14 has, at last,"),
+        ("Main sections—Bureau IV, under", "Main sections—Bureau 4, under"),
+        (
+            "The “lost king” Richard III from England",
+            "The “lost king” Richard the Third from England",
+        ),
+        ("Electing Pope Leo XIV, but", "Electing Pope Leo the Fourteenth, but"),
+        ("Greater VI values indicate it.", "Greater 6 values indicate it."),
+        # Not after a capitalised word, or not a numeral of two letters or more.
+        ("If so, IV fluid should be changed.", "If so, IV fluid should be changed."),
+        ("Generation X, the first punk band", "Generation X, the first punk band"),
+    ],
+)
+def test_a_roman_numeral_is_said_as_a_number(text: str, said: str) -> None:
+    assert say(text) == said
+
+
+@pytest.mark.parametrize(
+    "text",
+    [
+        "One survey among 2,212 U.S. adults, etc., in 2022.",
+        "Smith et al. found that AI, SEO and the FBI cost $1.5 billion, 5% more.",
+        "Data & Society, and/or the ’90s, ± 3.",
+    ],
+)
+def test_what_kokoro_says_well_is_left_as_it_is(text: str) -> None:
+    assert say(text) == text
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/core/test_spoken.py -q`
Expected: FAIL, `12 failed, 89 passed`: every new case but the two numerals left alone ("IV fluid", "Generation X") and the three sentences left as they are.

- [x] **Step 3: Implement** in `src/lector/core/spoken.py` (one region, at the end)

```diff
diff --git a/src/lector/core/spoken.py b/src/lector/core/spoken.py
index 3a327d0..f0d0b41 100644
--- a/src/lector/core/spoken.py
+++ b/src/lector/core/spoken.py
@@ -401,6 +401,99 @@ def _number_signs(draft: _Draft) -> None:
     draft.sub(r"(?<!\w)#(?=\d)", "number ")
 
 
+# --- Words ------------------------------------------------------------------------------------
+
+LATIN = {"e.g.": "for example", "i.e.": "that is"}
+
+
+def _latin(draft: _Draft) -> None:
+    """ "e.g." and "i.e." as "for example" and "that is"."""
+
+    def say(match: re.Match[str]) -> str:
+        said = LATIN[match.group(0).lower()]
+        return said.capitalize() if match.group(0)[0].isupper() else said
+
+    draft.sub(r"\b(?:[eE]\.g\.|[iI]\.e\.)", say)
+
+
+ROMAN = r"(\b[A-Za-z][\w”“’]*)? ?\b((?=[IVX]{2,}\b)X{0,3}(?:IX|IV|V?I{0,3}))\b"
+NUMERALS = {"I": 1, "V": 5, "X": 10}
+ORDINALS = (
+    "",
+    "First",
+    "Second",
+    "Third",
+    "Fourth",
+    "Fifth",
+    "Sixth",
+    "Seventh",
+    "Eighth",
+    "Ninth",
+    "Tenth",
+    "Eleventh",
+    "Twelfth",
+    "Thirteenth",
+    "Fourteenth",
+    "Fifteenth",
+)
+# Names whose numeral is an ordinal: "Richard III" is "Richard the Third". After any other word
+# the numeral is a plain number: "World War II", "Part II", "Final Fantasy XIV".
+REGNAL = frozenset(
+    {
+        "Richard",
+        "Henry",
+        "Elizabeth",
+        "George",
+        "Edward",
+        "Charles",
+        "James",
+        "William",
+        "Mary",
+        "Louis",
+        "Philip",
+        "Leo",
+        "Pius",
+        "John",
+        "Paul",
+        "Benedict",
+        "Gregory",
+        "Innocent",
+        "Clement",
+        "Federico",
+        "Carter",
+        "Frederick",
+        "Peter",
+        "Ivan",
+    }
+)
+
+
+def _roman_numerals(draft: _Draft) -> None:
+    """II and III anywhere, and IV to XXXIX after a capitalised word, as numbers; after a name,
+    as an ordinal."""
+
+    def say(match: re.Match[str]) -> str:
+        before, numeral = match.group(1), match.group(2)
+        if numeral not in ("II", "III") and (before is None or not before[0].isupper()):
+            return match.group(0)
+        value = _roman_value(numeral)
+        prefix = f"{before} " if before else ""
+        if before in REGNAL and value < len(ORDINALS):
+            return f"{prefix}the {ORDINALS[value]}"
+        return f"{prefix}{value}"
+
+    draft.sub(ROMAN, say)
+
+
+def _roman_value(numeral: str) -> int:
+    total = 0
+    for i, letter in enumerate(numeral):
+        value = NUMERALS[letter]
+        following = NUMERALS[numeral[i + 1]] if i + 1 < len(numeral) else 0
+        total += -value if following > value else value
+    return total
+
+
 # The rules that change the text, in the order they run: a web address before the names inside
 # it, a scale before a range ("$16-40M"), and a range before a comparison or a multiplier reads
 # its numbers.
@@ -416,4 +509,6 @@ _RULES: tuple[Callable[[_Draft], None], ...] = (
     _comparisons,
     _multipliers,
     _number_signs,
+    _latin,
+    _roman_numerals,
 )
```

- [x] **Step 4: Run the tests, then the gates**

Run: `uv run pytest tests/core/test_spoken.py tests/test_import_boundary.py -q`
Expected: `102 passed`.

Run: `uv run pytest -q` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: `570 passed, 2 xfailed`; ruff `All checks passed!`; `71 files already formatted`; basedpyright `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 17 files … No fixes applied.`

- [x] **Step 5: Check the port against what was heard** (agent, in scratch; it prints only counts and short excerpts of the corpus). It runs the prototype's `apply.all_rules()` and `spoken()` over `data/clean-up/sentences.json` (the session's collection, made by `prototypes/clean-up/collect.py`), with each capture's UTF-16 marks and joins converted to character offsets as `parse_init` does, and checks the map on every sentence. Save it in the scratch folder as `compare.py` and run it from the scratch copy's root:

```python
"""Compares lector.core.spoken with the prototype the owner heard, over every corpus sentence.
Run from the scratch copy's root: uv run python <scratch>/compare.py [differences to show]"""

import collections
import json
import sys
import time

sys.path.insert(0, "prototypes/clean-up")
from apply import all_rules

from lector.core.session import Sentence
from lector.core.spoken import spoken
from lector.safari.contract import _characters

pages = json.load(open("data/clean-up/sentences.json", encoding="utf-8"))
shown = int(sys.argv[1]) if len(sys.argv) > 1 else 30
differ, examples, count, started = collections.Counter(), [], 0, time.perf_counter()
for page in pages:
    for s in page["sentences"]:
        at = _characters(s["t"])
        marks = tuple((at[a], at[b]) for a, b in s.get("marks", []))
        sentence = Sentence(s["t"], s["p"], marks, tuple(at[j] for j in s.get("joins", [])))
        result = spoken(sentence)
        heard = " ".join(all_rules(s).split())
        count += 1
        assert len(result.source) == len(result.text)
        assert all(0 <= a <= b <= len(s["t"]) for a, b in result.source), s["t"]
        if result.text != heard:
            differ[page["id"]] += 1
            if len(examples) < shown:
                examples.append((page["id"], result.text[:150], heard[:150]))
seconds = round(time.perf_counter() - started, 1)
print(count, "sentences in", seconds, "s; differ:", sum(differ.values()))
print(differ.most_common(12))
for page_id, app, heard in examples:
    print(f"\n{page_id}\n   app  : {app}\n   heard: {heard}")
```

Expected: `15058 sentences in 1.4 s; differ: 18` (the time varies), each one of decision 7's refinements (on public-26, 27 and 73, brickle-804, public-39, 51, 61 and 67) or public-76's formula.

- [x] **Step 6: Commit (owner)**: `Say e.g., i.e. and Roman numerals as people do`

## Task 7: Kokoro is given the spoken text

The reading gives the engine each sentence's spoken text, and the page goes on highlighting the page text. `scripts/listen.py`, the listening check, speaks each sentence the same way and prints the spoken text under it when it differs, so the owner can hear any sentence as a reading would say it.

- [x] **Step 1: Write the failing tests**

`tests/app/test_host.py`:

```diff
diff --git a/tests/app/test_host.py b/tests/app/test_host.py
index 8954acf..4bddbab 100644
--- a/tests/app/test_host.py
+++ b/tests/app/test_host.py
@@ -70,6 +70,19 @@ def test_a_reading_runs_on_the_run_loop_to_its_end_and_leaves_the_page() -> None
     assert log == ["destroy", "output closed"]
 
 
+def test_kokoro_is_given_each_sentence_as_it_is_spoken() -> None:
+    """The contract example's footnote marker isn't spoken, and its two boxes meet at a pause."""
+    log: list[str] = []
+    synth = FakeSynth()
+    read(FakePage(log), synth, ARTICLE, SETTINGS, open_output=fake_output(log))
+    said = [text for text, _, _ in synth.calls]
+    assert said[-2:] == [
+        "The first harvest filled a single crate. The second filled nine.",
+        "40, trees still bear fruit.",
+    ]
+    assert said[:-2] == [sentence.text for sentence in ARTICLE[:-2]]
+
+
 def test_ctrl_c_ends_the_reading_and_closes_everything() -> None:
     log: list[str] = []
     page = FakePage(log)
```

`tests/core/test_kokoro.py` (two regions: one whole-file Write):

```diff
diff --git a/tests/core/test_kokoro.py b/tests/core/test_kokoro.py
index e128ac1..5a167a4 100644
--- a/tests/core/test_kokoro.py
+++ b/tests/core/test_kokoro.py
@@ -10,6 +10,8 @@ import numpy as np
 import pytest
 
 from lector.core.engine import KokoroNotDownloaded, KokoroSynth, Speech
+from lector.core.session import Sentence
+from lector.core.spoken import spoken
 
 # Over Kokoro's 510-phoneme limit, so it arrives in two chunks.
 LONG = (
@@ -108,6 +110,28 @@ def test_tokens_kokoro_left_untimed_are_dropped(kokoro: KokoroSynth) -> None:
     assert [t.text for t in speak(kokoro, "[3]").tokens] == ["[3"]
 
 
+def test_a_sentence_is_spoken_as_clean_up_says(kokoro: KokoroSynth) -> None:
+    text = spoken(Sentence("It raised $5.2M at 5:00, e.g. from CLAUDE_CONFIG_DIR.[3]", 0)).text
+    words = [t.text for t in speak(kokoro, text).tokens]
+    assert words == [
+        "It",
+        "raised",
+        "5.2",
+        "million",
+        "at",
+        "5",
+        "o'clock",
+        ",",
+        "for",
+        "example",
+        "from",
+        "claude",
+        "config",
+        "dir",
+        ".",
+    ]
+
+
 def test_a_voice_that_isnt_downloaded_says_how_to_get_it(kokoro: KokoroSynth) -> None:
     with pytest.raises(KokoroNotDownloaded, match="uv run hf download hexgrad/Kokoro-82M"):
         kokoro.synthesize("Hello.", "af_nonexistent", 1.0)
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/app/test_host.py tests/core/test_kokoro.py -q`
Expected: FAIL, `1 failed, 14 passed`: Kokoro is given `'The first harvest filled a single crate.1 The second filled nine.'`, the page text. The real-Kokoro test passes red, since it calls `spoken` itself: it pins that Kokoro reads the spoken words offline. If the weights aren't downloaded, its module skips.

- [x] **Step 3: Implement**

`src/lector/app/host.py` (two regions: one whole-file Write):

```diff
diff --git a/src/lector/app/host.py b/src/lector/app/host.py
index 89297bf..f109346 100644
--- a/src/lector/app/host.py
+++ b/src/lector/app/host.py
@@ -25,6 +25,7 @@ from lector.app.reader import Ended, Page, Reader
 from lector.core.engine import Engine, Synth
 from lector.core.player import Player, output
 from lector.core.session import Reading, ReadingSettings, Sentence
+from lector.core.spoken import spoken
 
 TICK_S = 0.040
 
@@ -42,7 +43,8 @@ def read(
     error the reading didn't expect is raised once the page, the audio output and the
     engine are closed. `after_tick` is given the reading after every tick."""
     player = Player()
-    with Engine(synth, [s.text for s in sentences]) as engine, open_output(player):
+    # Kokoro is given each sentence as it is spoken; the page keeps highlighting its own text.
+    with Engine(synth, [spoken(s).text for s in sentences]) as engine, open_output(player):
         reader = Reader(page, engine, player, tuple(sentences), settings, after_tick)
         ended = run(reader)
         if ended.reason != "gone":
```

`scripts/listen.py` (several regions: one whole-file Write):

```diff
diff --git a/scripts/listen.py b/scripts/listen.py
index 0a09a51..dd6c3f4 100644
--- a/scripts/listen.py
+++ b/scripts/listen.py
@@ -1,5 +1,6 @@
 """Speak text through the engine and the player to the default output device, as a
-listening check.
+listening check. Each sentence is spoken as a reading speaks it, after clean-up, and the
+spoken text is printed under the sentence when it differs.
 
     uv run scripts/listen.py
     uv run scripts/listen.py "Your own text. More of it." --voice af_bella
@@ -14,7 +15,8 @@ import time
 
 from lector.core.engine import Engine, KokoroSynth
 from lector.core.player import Player, output
-from lector.core.session import READ_AHEAD, Rendition, Synthesize
+from lector.core.session import READ_AHEAD, Rendition, Sentence, Synthesize
+from lector.core.spoken import spoken
 
 SAMPLE = (
     "Lector reads the article in front of you, one sentence at a time."
@@ -36,6 +38,7 @@ def main() -> None:
     parser.add_argument("--speed", type=float, default=1.0)
     args = parser.parse_args()
     sentences = re.split(r"(?<=[.!?])\s+", args.text.strip())
+    said = [spoken(Sentence(text, 0)).text for text in sentences]
 
     started = time.perf_counter()
     synth = KokoroSynth(args.voice)
@@ -45,7 +48,7 @@ def main() -> None:
         return Rendition(index, args.voice, args.speed)
 
     player = Player()
-    with Engine(synth, sentences) as engine, output(player):
+    with Engine(synth, said) as engine, output(player):
         for i, text in enumerate(sentences):
             last = min(i + READ_AHEAD, len(sentences) - 1)
             ahead = tuple(rendition(j) for j in range(i + 1, last + 1))
@@ -56,6 +59,8 @@ def main() -> None:
             waited = time.perf_counter() - asked
             print(f"{i + 1}/{len(sentences)}  after {waited:.2f} s, {speech.duration_s:.1f} s:")
             print(f"    {text}")
+            if said[i] != text:
+                print(f"    said: {said[i]}")
             player.play(rendition(i), speech)
             while player.finished is None:
                 time.sleep(0.01)
```

- [x] **Step 4: Run the tests, then the gates**

Run: `uv run pytest tests/app/test_host.py tests/core/test_kokoro.py -q`
Expected: `15 passed`.

Run: `uv run pytest -q` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: `572 passed, 2 xfailed`; ruff `All checks passed!`; `71 files already formatted`; basedpyright `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 17 files … No fixes applied.`

- [x] **Step 5: Commit (owner)**: `Give Kokoro each sentence as it is spoken, in a reading and in the listening script`

## Task 8: Close out the slice

- [ ] **Step 1: A warm reading makes no network connections** (owner; it reads the front Safari tab aloud). With any article in front: `uv run scripts/check_offline.py`. Expected: the reading runs and ends with `No network use.` (the dictionary split reads files only).

- [ ] **Step 2: The smoke script in real Safari** (owner, only if the owner says so at that moment: it opens and closes its own window). `uv run scripts/smoke_safari.py`. Expected: `ok: init found the 18 sentences WebKit finds` (so Safari's marks and breaks match WebKit's on the fixture), then the rest as before, and `Smoke test passed.`

- [ ] **Step 3: The owner's listening walk** (owner; the agent lists every step in the chat, as below). Each is `uv run lector read` with the page in the front Safari tab, listened to for a minute or two, Ctrl-C to stop:
  1. [Isabelle Stengers on Wikipedia](https://en.wikipedia.org/wiki/Isabelle_Stengers): no citation numbers heard; the highlight covers "…Bruxelles.[3]" as one sentence, the citation with it. *Judge:* do the citations go unheard?
  2. [The Openrouter gist](https://gist.github.com/scarnecchia/5a6c932e10a6bd071d4bcd120e1b3952): "Forked from: forge dot ed3d dot net slash…", "claude config dir", the code read with its names as words. *Judge:* as round 4?
  3. [Nvidia's chief resigns](https://www.theguardian.com/technology/2026/nov/12/nvidia-ceo-jensen-huang-resigns): "more than $180 billion (£135 billion)", "870 million shares". *Judge:* do the amounts read right?
  4. [Anthropic's IPO page](https://ipo.anthropic.com/us/): the stat tiles, "greater than twelve times", a pause between a figure and its label. *Judge:* as round 3?
  5. ~~The case for a bubble at life's start (Quanta)~~: dropped. Its "(opens a new tab)" notes are text no one sees and are no longer spoken (Task 10).
- [ ] **Step 4: Review the slice's diffs end to end** (agent), and sweep the spec, this plan and the prototype README for anything deferred without a home.
- [ ] **Step 5: Amend the spec** (agent): §4.1 *What Kokoro hears* (the contract's `marks` and `breaks`, the `Sentence` fields, `lector.core.spoken`); §4.2 invariant 3 (still holds: `t` is the page's text); §7 (the footnote sentence-break question settled, decision 6); §9's clean-up entry (the map's representation, UTF-16 at the contract, the word split, code). Note decision 7's refinements in §5.2.
- [ ] **Step 6: Write the slice index's Result note and tick this plan's boxes** (agent); update the roadmap if the walk teaches something.
- [ ] **Step 7: Merge (owner)**: `git checkout main && git merge phase2-slice6-clean-up`

## Task 9: Trillions, from the owner's walk

The owner's listening walk (Task 8, Step 3) heard "$4tn" read as "four tee enn" on [public-00](http://127.0.0.1:8765/#public-00), the Nvidia story. K, M and B are said as thousand, million and billion, and "tn" is the same kind of abbreviation, so it joins the rule (owner, 2026-12-01: "Yes let's add this to the rule"). The corpus has it twice, on public-00 ("$4tn" and "$5tn"), and nowhere else. Found in scratch: the corpus comparison of Task 6, Step 5 now differs on 20 sentences, not 18, the two more being these (the prototype the owner heard didn't know "tn"); Task 8's expected "differ: 18" is superseded by "differ: 20".

- [x] **Step 1: Write the failing tests**, in `tests/core/test_spoken.py` (one region)

```diff
diff --git a/tests/core/test_spoken.py b/tests/core/test_spoken.py
--- a/tests/core/test_spoken.py
+++ b/tests/core/test_spoken.py
@@ -253,6 +253,8 @@ def test_a_time_is_said_as_people_say_one(text: str, said: str) -> None:
         ("wiping $180bn (£135bn) off", "wiping $180 billion (£135 billion) off"),
         ("This post is 30k words long.", "This post is 30 thousand words long."),
         ("Qwen 3.8 27B on my laptop", "Qwen 3.8 27 billion on my laptop"),
+        ("valuing the company at $4tn.", "valuing the company at $4 trillion."),
+        ("a market cap of $5tn at one point", "a market cap of $5 trillion at one point"),
         # A resolution keeps its letter, and a model's name isn't a number.
         ("Around 20 minutes of 4K video.", "Around 20 minutes of 4K video."),
         ('"qwen/qwen3.5-397b-a17b"', '"qwen/qwen3.5-397b-a17b"'),
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/core/test_spoken.py -q`
Expected: FAIL, `2 failed, 101 passed`: Kokoro would be given "$4tn" and "$5tn" as they are.

- [x] **Step 3: Implement** in `src/lector/core/spoken.py` (one region: the table, the pattern and the docstring)

```diff
diff --git a/src/lector/core/spoken.py b/src/lector/core/spoken.py
--- a/src/lector/core/spoken.py
+++ b/src/lector/core/spoken.py
@@ -336,13 +336,14 @@ def _times(draft: _Draft) -> None:
     draft.sub(TIME, say)
 
 
-SCALE = {"k": "thousand", "m": "million", "b": "billion", "bn": "billion"}
-SCALED = r"(?<![\w.-])([$£€]?)(\d[\d.,]*)(?:\s?[–-]\s?(\d[\d.,]*))?\s?(bn|[kKmMbB])\b(?!-)"
+SCALE = {"k": "thousand", "m": "million", "b": "billion", "bn": "billion", "tn": "trillion"}
+SCALED = r"(?<![\w.-])([$£€]?)(\d[\d.,]*)(?:\s?[–-]\s?(\d[\d.,]*))?\s?(bn|tn|[kKmMbB])\b(?!-)"
 
 
 def _scales(draft: _Draft) -> None:
-    """K, M and B after a number as thousand, million and billion ("$5.2M", "870m shares",
-    "$16-40M"), and "/yr" as "a year". A screen resolution keeps its letter ("4K")."""
+    """K, M, B and tn after a number as thousand, million, billion and trillion ("$5.2M",
+    "870m shares", "$16-40M", "$4tn"), and "/yr" as "a year". A screen resolution keeps its
+    letter ("4K")."""
 
     def say(match: re.Match[str]) -> str:
         sign, number, upper, letter = match.groups()
```

- [x] **Step 4: Run the tests, then the gates**

Run: `uv run pytest tests/core/test_spoken.py tests/test_import_boundary.py -q`
Expected: `104 passed`.

Run: `uv run pytest -q` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: `574 passed, 2 xfailed`; ruff `All checks passed!`; `71 files already formatted`; basedpyright `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 17 files … No fixes applied.`

- [x] **Step 5: Commit (owner)**: `Say tn after a number as trillion`

## Task 10: A link's "(opens a new tab)" isn't spoken, from the owner's walk

Quanta's links carry "(opens a new tab)" in a span for screen readers that no one sees (`class="screen-reader-text"`), and Lector read it aloud after each linked name. The owner ruled that it isn't read, though the macOS screen reader does read it (owner, 2026-12-01: "A, now, and pin B for a roadmap item"). The rule is the phrase only: a note in brackets, "(opens a new tab)", "(opens in a new window)" and the like, is left out of what Kokoro is given. The page text and the highlight don't change. A link's own title without brackets ("opens new tab" after a short link on brickle-804) is read as written. The general fix, skipping visually hidden text in the page script, is pinned in the roadmap's extraction gaps (B): class names alone aren't safe (17 captures hold text in a box named `screen-reader` or `visually-hidden`, and some of it is a visible "By" or "Published On …"), so it needs a measurement on live pages. Found in scratch: the corpus comparison of Task 6, Step 5 now differs on 24 sentences, not 20: the 4 more are Quanta's (public-26 and 27), where the prototype the owner heard still said the phrase; Task 8's expected count is superseded by "differ: 24". Task 8's Quanta walk step (Step 3, item 5) is dropped: with the phrase left out there is nothing to hear there, and the test pins it.

- [x] **Step 1: Write the failing tests**, in `tests/core/test_spoken.py` (one region)

```diff
diff --git a/tests/core/test_spoken.py b/tests/core/test_spoken.py
--- a/tests/core/test_spoken.py
+++ b/tests/core/test_spoken.py
@@ -135,6 +135,31 @@ def test_a_tilde_before_a_number_is_not_spoken(text: str, said: str) -> None:
     assert say(text) == said
 
 
+@pytest.mark.parametrize(
+    ("text", "said"),
+    [
+        (
+            "said Bruce Damer (opens a new tab), a Santa Cruz biochemist",
+            "said Bruce Damer, a Santa Cruz biochemist",
+        ),
+        ("Listen on Spotify (opens a new tab) or TuneIn.", "Listen on Spotify or TuneIn."),
+        (
+            "Damer views their “hot spring hypothesis (opens a new tab)” as an extension.",
+            "Damer views their “hot spring hypothesis” as an extension.",
+        ),
+        (
+            "A 2010 analysis suggested (Opens in a new window) that it fails.",
+            "A 2010 analysis suggested that it fails.",
+        ),
+        ("Read the report (opens in new tab).", "Read the report."),
+        # Not a note in brackets: a link's own title is read.
+        ("https://tmsnrt.rs/38VTUvK, opens new tab", "tmsnrt dot rs slash 38VTUvK, opens new tab"),
+    ],
+)
+def test_a_new_tab_note_is_not_spoken(text: str, said: str) -> None:
+    assert say(text) == said
+
+
 # Addresses and names
 
 
```

- [x] **Step 2: Run them and watch them fail**

Run: `uv run pytest tests/core/test_spoken.py -q`
Expected: FAIL, `5 failed, 104 passed`: the five notes are spoken as they stand; the sixth case, a link's own title, already reads as written.

- [x] **Step 3: Implement** in `src/lector/core/spoken.py` (two regions: the rule, and its place in `_RULES`: one whole-file Write)

```diff
diff --git a/src/lector/core/spoken.py b/src/lector/core/spoken.py
--- a/src/lector/core/spoken.py
+++ b/src/lector/core/spoken.py
@@ -121,6 +121,17 @@ def _citations(draft: _Draft) -> None:
         draft.drop(match.start(), match.end())
 
 
+# A link's note for screen readers: pages hold it in text nobody sees, so it isn't spoken.
+NEW_TAB = r"(?i:\(opens (?:in )?(?:a )?new (?:tab|window)\))"
+
+
+def _new_tab_notes(draft: _Draft) -> None:
+    """A link's "(opens a new tab)" note, which a page keeps for screen readers and nobody
+    sees, left out."""
+    for match in reversed(list(re.finditer(NEW_TAB, draft.text))):
+        draft.drop(match.start(), match.end())
+
+
 def _tilde(draft: _Draft) -> None:
     """ "~25" is said as "25": "roughly" is a word the author didn't write. Between a word and a
     number ("Cargo~3 min") it becomes a space."""
@@ -500,6 +511,7 @@ def _roman_value(numeral: str) -> int:
 # its numbers.
 _RULES: tuple[Callable[[_Draft], None], ...] = (
     _citations,
+    _new_tab_notes,
     _tilde,
     _web_addresses,
     _sites_and_emails,
```

- [x] **Step 4: Run the tests, then the gates**

Run: `uv run pytest tests/core/test_spoken.py tests/test_import_boundary.py -q`
Expected: `110 passed`.

Run: `uv run pytest -q` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`
Expected: `580 passed, 2 xfailed`; ruff `All checks passed!`; `71 files already formatted`; basedpyright `0 errors, 0 warnings, 0 notes`; tsc clean; Biome `Checked 17 files … No fixes applied.`

- [x] **Step 5: Commit (owner)**: `Leave a link's "(opens a new tab)" note out of what Kokoro is given`

## Done when

The owner hears real pages read without citation brackets, footnote numbers or spelled-out web addresses, with the numbers, abbreviations and names the session flagged said as decided (Task 8's walk); `scripts/check_offline.py` finds no network use; and all six gates are green: `580 passed, 2 xfailed`, ruff clean, 71 files formatted, basedpyright 0 errors, tsc clean, Biome 17 files.

## Self-review

- **Spec coverage.** §5.2's rules: each has a test, and Task 6's check compares the whole set with what was heard. §4.1's map: Task 3, checked on every test case and on the corpus. §9's open questions for this slice: the rule set (decision 1), the map's representation (decision 4), where UTF-16 conversion happens (decision 3), plus the word split (decision 5) and code (decision 2). §7's footnote sentence break: decision 6. The index's tests: "each rule" (Tasks 3 to 6), "the map" (Task 3), "the import-boundary test still passing" (run in Tasks 3 to 6), "a real-Kokoro test on a cleaned sentence, offline" (Task 7).
- **Names across tasks.** `Sentence.marks` and `Sentence.breaks` (Task 2) are what `_page_marks` reads (Task 3); `spoken` and `Spoken` (Task 3) are what `host.read`, `listen.py` and the tests use (Task 7). The contract's `marks`/`breaks` are named the same on both sides.
- **Deferred, with a home:** a frequency-based word split (`symspellpy`), if names like "newyorker" matter in use, and math laid out in boxes: the roadmap's clean-up gaps and extraction gaps. "14C" and the made-up dollar case are already in the roadmap's clean-up gaps. The word highlight's use of the map, and its conversion back to UTF-16, are the on-page controls phase's. The capture scripts' `sentences.json` stays with the next slice that touches them.
