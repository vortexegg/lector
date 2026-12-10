# Lector Phase 2 · Slice 9 — Close-out: Implementation Plan

This slice walks the phase's exit criteria against the running system, chaining operations from different slices, and fixes what the walk finds. It adds no code before the walk: the offline check, the smoke script and the corpus tests the criteria need all exist. Whatever the walk turns up arrives as added tasks after Task 2, and the last task closes the phase.

Source of truth for the design is [the spec](../specs/2026-11-12-lector-phase-2-reading-any-article-design.md) §8 (exit criteria), §5.2 (what Kokoro hears) and §5.4 (tabs and windows); the slice's scope is the Slice 9 entry in [the index](2026-11-12-lector-phase2-slices.md).

Branch: `phase2-slice9-close-out`, off `main` at `7d4e868`.

## Global constraints

- **Files touched:** none before the walk. A fix task the walk adds names its own files. The agent edits and commits the docs: this plan, the slice index, the spec, the roadmap, the README and `AGENTS.md`.
- **Every task ends green on every gate** (`uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run basedpyright`, `npm run check`, `npm run lint`). Each task that changes code is its own commit, and the commit is the owner's.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in plan order.
- **The walk is the owner's**, in their own Safari, with sound. The agent's part: watch the reading's process with `lsof` during Run 1 (per-command approval), run the smoke script in a window of its own once the owner says Safari is free, and record what the owner reports.

## Decisions made before planning

The agent's proposals, for sign-off with this plan.

1. **O1. What happens to the walk's findings** (as in the first phase's close-out). Anything that breaks an exit criterion gets a fix here, as an added TDD task. A judgement about what is heard or read is the owner's. If a ruling on one sentence would change a rule that applies everywhere, the agent first brings the rule, its reach across the corpus and the options, per AGENTS.md, before anything changes.
2. **W1. Three runs, each on one of the owner's own bookmarks with a verdict, each chaining criteria from different slices.**
   - **Run 1:** [Imagination Age on Wikipedia](https://en.wikipedia.org/wiki/Imagination_Age) ([brickle-7309](http://127.0.0.1:8765/#brickle-7309)), in a private window, under `scripts/check_offline.py`, ended with Ctrl-C. It covers the citation markers the page marks and the bracketed citations it doesn't (criterion 4), a private window (6) and the offline check (7).
   - **Run 2:** [the OpenRouter gist](https://gist.github.com/scarnecchia/5a6c932e10a6bd071d4bcd120e1b3952) ([brickle-12142](http://127.0.0.1:8765/#brickle-12142)), the page code blocks were decided on by ear. The tab is moved three ways mid-reading, and the reading runs to its last sentence. It covers code read as written (3), web addresses said in full (4), a dragged tab (6), and the page left as it was after a moved tab's reading ends.
   - **Run 3:** an image opened at its own address, then [Understanding and Treating Diabetic Ketoacidosis](https://www.vetfolio.com/learn/article/understanding-and-treating-diabetic-ketoacidosis) ([brickle-3987](http://127.0.0.1:8765/#brickle-3987)) in a tab inside a tab group, ended by closing the tab. It covers nothing to read (3), footnote numbers after a full stop (4) and a tab group (6).

   The index's own example was a Substack article with a code block. None of the owner's Substack bookmarks has code; the gist is the page the design session judged code on.
3. **W2. "The page is left as it was" is checked in Safari's JavaScript console on Run 2**, the run whose tab moved, with the first phase's expression before and after: `[typeof window.__lector, CSS.highlights.size, document.adoptedStyleSheets.length]`.
4. **H1. Homes for the four pinned items that name no phase or slice.** The close-out's sweep (Task 3) has to give each a named home:
   - (a) the roadmap's *Known gaps in page extraction: a review pass* ("after the any-article phase's own slices");
   - (b) *Screen-reader-only text is read* (pinned as B);
   - (c) *The highlight fails in the owner's Safari on two pages* ("before the on-page controls phase redraws the highlight");
   - (d) brickle-7134, a strict expected failure in the verdict test ("kept as saved") that no roadmap entry names, which exit criterion 1 needs homed.

   **Recommended:**
   - (c) becomes a pinned design spike in the On-page controls phase's roadmap entry, run at that phase's `start-phase` with the owner as witness, since that phase redraws the highlight.
   - (a) and (b) become cross-cutting threads picked up when daily use, or the menu bar phase's flag-a-page feature, reports a page of their kind, as the owner ruled for misbehaving pages.
   - (d) joins (a)'s list as a difference the owner kept.

   **The alternative for (a) and (b):** a review-pass slice at the start of the on-page controls phase, with the owner judging each page as planned on 2026-12-04.

## What was verified before this plan was written

Checked on `phase2-slice9-close-out` at `7d4e868`, with the live pages loaded in Playwright's WebKit with the real page script and run through the app's `spoken()` (scripts in the session's scratch directory).

- **The gates:** `627 passed, 16 xfailed, 3 warnings`; ruff clean; `73 files already formatted`; basedpyright `0 errors`; tsc clean; Biome `Checked 17 files`. The 16 expected failures are the verdict test's `KNOWN` list. Each names its home in the roadmap's *Known gaps in page extraction*, by gap number or as an accepted cost, except brickle-7134 (H1 d).
- **A page with nothing to read:** a Wikimedia PNG opened at its own address and `about:blank` each answer `init` with no sentences. `example.com`, an RFC's plain text and google.com all answer some. Only the owner's Safari can say whether `do JavaScript` reaches an image document. If it doesn't, `lector read` says so as a Safari error, and the step falls back to `about:blank`.
- **Run 1's page, live:** 61 sentences, the first `Imagination Age`.
  - Sentence 4 holds `[further explanation needed]`, a Wikipedia maintenance tag that clean-up keeps: its citation pattern drops `[citation needed]` only. This is a ◆ judgement below.
  - Sentences 9, 13, 14 and 15 lose their citation markers: `His essay,[3] "The Age…` is said as `His essay, "The Age…`.
  - Across the corpus, a bracketed phrase clean-up keeps is mostly the page's own words: `[return]` 12 times, `[sic]` 5 and `[Music plays]` 5. So a rule that drops bracketed words would reach well beyond Wikipedia's tags.
- **Run 2's page, live:** 69 sentences.
  - Sentence 3 is `Forked from: https://forge.ed3d.net/…/2026-02-18_z-ai-in-claude-code.md`, said as `Forked from: forge dot ed3d dot net slash ed3dnet slash … dot md`.
  - Sentence 9 is said as `An openrouter API key (from open router dot ai)`.
  - Code is read as written, from sentence 12 (`mkdir -p ~/.claude-openrouter ~/.config/openrouter`) on.
  - Sentences 41 to 52 are a table read a cell to a sentence, underscored names as words (`CLAUDE_CONFIG_DIR` as `claude config dir`).
  - Sentence 51, `ANTHROPIC_DEFAULT_*_MODEL`, is said as `anthropic default*_MODEL`: the underscore rule stops at the asterisk. This is a ◆ judgement below.
  - Sentence 62, a web address inside code, is said as `openrouter base url=custom dot proxy dot example dot com slash v1 claudez`.
  - The last sentence, 69, is in the last paragraph with 68.
- **Run 3's page, live:** 111 sentences.
  - Sentence 3's `(DM).1,2 Veterinary…` is said as `(DM). Veterinary…`, and sentence 7's `energy.1 Without` as `energy. Without`.
  - Sentence 10's `i.e.` is said as `that is`.
- **The offline check, without Safari:** `check_offline.watch` around a real `af_heart` load and five walk-like sentences cleaned and synthesized, with web addresses, a site name, an email and footnote markers among them, so clean-up's dictionaries are used: `No network use.`, exit 0.
- **What the walk's expectations rest on:** the `cli` prints `Nothing to read on this page.` to stderr and exits 1; the endings print `Finished.`, `The page went away.` and `Stopped.` (exit 0, 0 and 130); `check_offline.py` keeps `lector read`'s status when there is no network use.

---

## Task 1: The criteria the agent checks

Criteria 1, 2 and 8 are the gates and the corpus tests, and the smoke script confirms in real Safari that nothing has moved since the tabs slice. This task changes no code.

- [x] **Step 1: Criteria 1, 2 and 8, the gates** (agent)

Run: `uv run pytest && uv run ruff check && uv run ruff format --check && uv run basedpyright && npm run check && npm run lint`
Expected: `627 passed, 16 xfailed`; ruff clean; `74 files already formatted` (scratch's 73, plus this plan); basedpyright `0 errors`; tsc clean; Biome `Checked 17 files`

- [x] **Step 2: Criterion 1's homes** (agent): each of the 16 `KNOWN` entries is checked against the roadmap entry it names; brickle-7134's home is written in Task 3 (H1 d).

- [x] **Step 3: The smoke script** (agent, once the owner says Safari is free; it opens its own window, silently, and closes it at the end)

Run: `uv run scripts/smoke_safari.py`
Expected: eight `ok:` lines, ending `Smoke test passed.` Observed 2026-12-10: all eight, the silent reading `5.9 s, 137 ticks, Safari's answer p50 5.8 ms, max 64.7 ms`, the moved tab found again in 19.2 ms.

## Task 2: The walk (owner, with the agent watching the network)

Three runs in the owner's Safari. Each command is run from the repo's root in a terminal window, not a Safari tab. Once the status line appears, click the article's text (not a link), so the page has the keys. After each run ends, run `echo $?` for the exit status.

**Judgements** the agent can see coming are marked ◆. Everything else is a check with an expected result.

- [x] **Run 1: Wikipedia in a private window, under the offline check** (criteria 4, 6 private window, 7)

  Before it, the agent starts the first phase's `lsof` poller in the background (per-command approval):

  ```zsh
  WATCHED='^(uv run |[^ ]*[Pp]ython[0-9.]* )scripts/check_offline[.]py'
  until pgrep -qf "$WATCHED"; do sleep 0.2; done
  pgrep -lf "$WATCHED"
  while PIDS=$(pgrep -f "$WATCHED" | paste -sd, -); [ -n "$PIDS" ]; do
    lsof -nP -a -i -p "$PIDS" 2>/dev/null | tail -n +2
    sleep 0.2
  done | sort | uniq -c
  echo "Process ended. Any connection seen is listed above."
  ```

  1. Open https://en.wikipedia.org/wiki/Imagination_Age in a new private window (⇧⌘N), and leave it in front.
  2. Run `uv run scripts/check_offline.py`. It prints `Watching process … for network use.` and `Found 61 sentences. Loading the voice…`, then the status line, `sentence 1 of 61`.
  3. Listen from sentence 1 to sentence 16. Expected:
     - no "[1]"-style number is heard anywhere;
     - sentence 9 is heard as "His essay, The Age of Imagination…", with no "3";
     - sentences 13, 14 and 15 are heard with no number after their quoted titles.
  4. ◆ Sentence 4 ends with Wikipedia's `[further explanation needed]` tag after "the ubiquity of information." It is heard as words. Is that right, or should it go? If it should go, the agent brings the rule before anything changes (O1).
  5. Ctrl-C: `Stopped.`, then `No network use.`, and `echo $?` gives 130.
  6. **Criterion 7:** the agent reports what the poller listed: both processes, and no connection, if it holds.

- [x] **Run 2: the gist, moved three ways mid-reading, to its last sentence** (criteria 3 code, 4 web addresses, 6 a dragged tab)

  Have a second Safari window open, with a tab or two in it.

  1. Open https://gist.github.com/scarnecchia/5a6c932e10a6bd071d4bcd120e1b3952 in a tab with another tab to its left, in the first window. Open the JavaScript console (Develop ▸ Show JavaScript Console), run the expression below, and note the answer `["undefined", 0, k]`. Click back on the page.

     ```js
     [typeof window.__lector, CSS.highlights.size, document.adoptedStyleSheets.length]
     ```

  2. Run `uv run lector read`. The status line reads `sentence 1 of 69`.
  3. **Criterion 4, web addresses:**
     - sentence 3 is heard as "Forked from: forge dot ed3d dot net slash ed3dnet slash snippets slash …, dot md", with no "https";
     - sentence 9 is heard as "An openrouter API key, from open router dot ai".
  4. **Criterion 3, code read as written:** sentence 12 is the shell command `mkdir -p ~/.claude-openrouter ~/.config/openrouter`, heard as Kokoro reads it.
  5. **Criterion 6, a moved tab,** while it reads, checking after each move that the voice goes on and the highlight follows:
     - drag the tab to another place in its window;
     - drag it into the second window's tab bar;
     - in the second window, close a tab to its left.
  6. ⌥↓ until the status line reads sentence 41: the "How it works" table, read a cell at a time with underscored names as words ("claude config dir").
     - ◆ Sentence 51, `ANTHROPIC_DEFAULT_*_MODEL`, is said as "anthropic default", then the asterisk and "MODEL" as Kokoro makes them. Is that acceptable?
  7. ⌥↓ to sentence 62: a web address inside code, heard as "openrouter base url equals custom dot proxy dot example dot com slash v1 claudez".
  8. ⌥↓ until the number stops moving (sentence 68), then ⌥→ to 69, and let it finish: `Finished.`, `echo $?` gives 0, and no highlight is left.
  9. In the tab's new window, the console expression gives the same answer as in step 1.

- [x] **Run 3: nothing to read, then footnote numbers in a tab group, ended by closing the tab** (criteria 3 nothing to read, 4 footnote numbers, 6 tab group)

  1. Open https://upload.wikimedia.org/wikipedia/commons/4/47/PNG_transparency_demonstration_1.png in a tab of its own, in front.
  2. Run `uv run lector read`. It prints `Nothing to read on this page.`, loads no voice, and `echo $?` gives 1. If it prints a Safari error instead, open `about:blank` in the tab and run it again: `Nothing to read on this page.` is expected there.
  3. Open https://www.vetfolio.com/learn/article/understanding-and-treating-diabetic-ketoacidosis in a tab inside a tab group, in front, and run `uv run lector read`. The status line reads `sentence 1 of 111`.
  4. **Criterion 4, footnote numbers:**
     - sentence 3 ends "…with diabetes mellitus, D M." and goes straight on to "Veterinary technicians…", with no "one, two";
     - sentence 7 ends "…for energy." with no "1".
     - Sentence 10 is heard with "that is" for "i.e.".
  5. ⌘W on the tab mid-sentence: the audio stops, `The page went away.`, and `echo $?` gives 0.

- [x] **Record the walk** (agent): fill in the table below from the owner's reports, then commit this plan.

| Run | What | Result |
| --- | --- | --- |
| 1 | Criteria 4 (citations), 6 (private window), 7 | Holds (2026-12-10). In a private window Safari's page gave 62 sentences (WebKit found 61); no citation number was heard in sentences 1 to 16. Ctrl-C printed `Stopped.` and `No network use.`, exit 130; the `lsof` poller saw both processes and no connection. |
| 2 | Criteria 3 (code), 4 (web addresses), 6 (three moves), the page left as it was | Holds (2026-12-10). The web addresses, the code blocks and the table read as expected; the reading carried on smoothly through each move (within the window, into another window, a tab to its left closed); the skips moved as expected; it ended `Finished.`, exit 0, no highlight left. The console read `["undefined", 0, 0]` before and after. |
| 3 | Criteria 3 (nothing to read), 4 (footnote numbers), 6 (tab group), closing the tab | Holds (2026-12-10). The image page printed `Nothing to read on this page.`, exit 1, so the `about:blank` fallback wasn't needed. The article in a tab group read as expected: no footnote numbers heard, "i.e." and "e.g." said as "that is" and "for example". ⌘W mid-sentence printed `The page went away.`, exit 0. |
| ◆ | Wikipedia's `[further explanation needed]` | Read as words, and kept (owner, 2026-12-10): Apple's screen reader reads it too. No rule changes. |
| ◆ | `ANTHROPIC_DEFAULT_*_MODEL` | Heard as "anthropic default asterisk model", and fine (owner, 2026-12-10). No rule changes. |

## Fixes the walk finds

None. Every run held, and the owner kept both ◆ judgements as they are, so no fix tasks were added and nothing needs a home.

## Task 3: Close out the slice and the phase

- [x] Review the slice's diffs end to end (agent)
- [x] Walk the index's Slice 9 entry line by line against what landed; sweep the spec's §7 and §9, the phase's slice plans' self-reviews and the prototype READMEs for anything deferred with no destination, and re-home every remainder (agent). H1's four items are homed as the owner chose.
- [x] Amend the spec (agent):
  - the status line says the phase is done;
  - §8's criteria are marked walked, with the date;
  - §9's tabs-slice line is marked settled, pointing at §4.1.
- [x] Record what was learned (agent):
  - the roadmap: Phase 2 marked done with the date; a close-out note on what the walk taught; H1's homes;
  - AGENTS.md: any stack note the walk turns up.
- [x] The README's *Use* section (agent): what is read now (the article on any page, captions and related lists skipped, citations and footnote numbers not spoken, web addresses said in full), `Nothing to read on this page.`, and a reading following a moved tab
- [x] Write the slice index's Result note, mark the phase done in the index, and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase2-slice9-close-out`

The next phase is On-page controls, which starts with `start-phase`.

## Done when

- Every exit criterion in spec §8 is walked and holds:
  - 1, 2 and 8 by Task 1;
  - 3, 4, 6 and 7 by the owner's walk in Task 2, with `No network use.` and nothing from the poller for 7;
  - 5 moved to the roadmap.
- Each ◆ judgement is recorded, and either fixed in this slice or re-homed with a destination.
- Any fix the walk called for has landed as its own task.
- H1's four items have named homes, brickle-7134 among them.
- All gates are green: `627 passed, 16 xfailed` and `74 files already formatted`, plus whatever the fix tasks add.

## Self-review

- **Index coverage:**
  - "Fixes the walk finds, as added TDD tasks": O1 and *Fixes the walk finds*.
  - "Docs; the roadmap's done mark and learnings": Task 3.
  - "Chaining operations across slices rather than repeating each slice's own check": each run joins extraction, clean-up and a tab or window case. Its example, a code article dragged to another window, is Run 2 on the gist.
- **Exit criteria coverage:**
  - 1 and 2: Task 1 Step 1 (the corpus, public and verdict tests) and Step 2 (the homes).
  - 3: Run 3 steps 1 and 2 (nothing to read) and Run 2 steps 4, 6 and 7 (code).
  - 4: Run 1 step 3 (citation markers, marked and bracketed), Run 2 steps 3 and 7 (web addresses), Run 3 step 4 (footnote numbers).
  - 6: Run 2 step 5 (three moves), Run 1 (a private window), Run 3 step 3 (a tab group).
  - 7: Run 1, from inside (the audit hook) and outside (`lsof`).
  - 8: Task 1 Step 1.
- **Spec §6's real-Safari line:** "the smoke script extended to a fixture that exercises the new extractor and a tab moved mid-reading". The smoke script compares `init` on the article fixture with the contract example, which the page script with Readability and the header finder produces. The tabs slice added the moved tab. Task 1 Step 3 runs it.
- **Placeholder scan:** the walk's table and the fix tasks are empty by design, filled from the walk. The sentence numbers and spoken forms are from the live pages on 2026-12-10, and a page can change before the walk; a step whose sentence has moved is judged by its text, not its number.
- **Deferred, with homes:** H1's four items, by the owner's choice in Task 3; any ◆ the owner keeps as it is needs no home.
