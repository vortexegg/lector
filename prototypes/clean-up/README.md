# Prototype: what Kokoro hears

Throwaway code from the listening session that opens the Reading any article phase's slice 6 (What Kokoro hears). None of it is app code.

**Question it answers:** which of a sentence's page text should Kokoro be given differently, judged by ear on real corpus sentences? The spec's §5.2 already drops citation brackets and footnote numbers and says a bare URL as its site's name; numbers, abbreviations and acronyms are left to Kokoro unless they sound wrong; slice 5 added two questions (a table cell after its column heading, and words run together where two boxes meet).

## What the session settled

The owner listened over four rounds on 2026-11-29: each rule on up to six sentences in round 1, the open ones heard with the text around them and with several versions in rounds 2 and 3. The verdicts are in `data/clean-up/verdicts.json`. In short (the spec's §5.2 has the rules in full):

- **Dropped:** footnote markers the page marks as one, citation brackets in the text, a `~` before a number (said as "tilde" now), and a comparison sign the words before it already say ("more than >5 minutes").
- **Said as people say them:**
  - a web address in full, without `https` or `www`, with "dot" and "slash";
  - a site name or email with "dot" and "at", its run-together words split, and its subdomain kept;
  - a pause where two boxes meet with no space ("4European", "85%Employees");
  - times ("five o'clock", "nine oh five");
  - ranges ("1 to 3");
  - "times" for an x or × between numbers or after one ("1 time" for 1);
  - "for example" and "that is";
  - underscored names as words;
  - "number 1" for `#1`;
  - `>`, `<`, `>=` and `≤` in words (Kokoro says nothing for `>` and `<` now);
  - K, M and B as thousand, million and billion, with `/yr` as "a year", except a resolution such as "4K";
  - Roman numerals as numbers: II and III anywhere, IV to XXXIX after a capitalised word, VI included, and a name's numeral as an ordinal ("Richard the Third").
- **Left as Kokoro says them:** acronyms, other abbreviations, other numbers and symbols, and **table cells, without their column headings**. Heard as whole tables in context, the headings added words and nothing else, which answers slice 5's question.
- **How web addresses are read** came from research the owner asked for: read-aloud apps that handle addresses at all offer skipping them as a setting (Speechify, NaturalReader, Audeus); screen readers such as VoiceOver read them in full; GOV.UK and spoken convention drop the scheme and say "dot" and "slash". The owner chose the whole address, spoken.

**Seen and not ruled on:** "14C" (carbon-14), whose number Kokoro drops (2 sentences, on public-75), and a dollar sign carried to a later number in a made-up sentence ("$1.5 billion, 5%" → "five dollars percent"), which no corpus sentence does.

## Run it

From the repo root (it needs the corpus under `data/corpus/` and the page tests' WebKit):

```bash
uv run python prototypes/clean-up/collect.py   # every sentence the page script reads, with page context (~40 s)
uv run python prototypes/clean-up/survey.py    # counts for each kind (--examples N --kind NAME)
uv run python prototypes/clean-up/g2p.py       # what Kokoro's text front end makes of each word (~20 s, silent)
uv run python prototypes/clean-up/render.py    # picks sentences per rule and renders WAVs (~2 min, silent)
uv run python prototypes/clean-up/render2.py   # round 2: open kinds in context, several versions (~4 min)
uv run python prototypes/clean-up/render3.py   # round 3: figures standing alone, signs, K/M/B (~2 min)
uv run python prototypes/clean-up/serve.py     # then open http://127.0.0.1:8766 (?round=2, ?round=3)
```

Everything it writes is under the gitignored `data/clean-up/`: `sentences.json`, `g2p.json`, `listen/` (the WAVs and `manifest.json`) and `verdicts.json`, the owner's verdicts keyed `rule/page/sentence index`, plus `rule/<name>` for a note on a whole rule.

## Files

| File | What it does |
| --- | --- |
| `collect.py` | Replays each capture in WebKit, runs the real page script, and records each sentence with the page's context: code or not, a table cell's column heading, the offsets of footnote markers (a `<sup>`, a link to a note, or a box named for one, holding short text such as `5`, `[12]` or `1,2`), and the offsets where two boxes meet with no space between them |
| `survey.py` | Counts each kind by pattern over the text, code sentences apart |
| `g2p.py` | Runs misaki, Kokoro's text front end, over every sentence, so a misreading can be found by search |
| `clean.py` | The candidate rules, applied one at a time so each sentence is heard with only its own rule changed |
| `render.py` | Picks up to six sentences a rule, spread over pages with the owner's first, and renders them with the app's `KokoroSynth` |
| `words.py` | Splits a run of letters into words with misaki's own dictionaries (gold costs less than silver, short pieces more), leaving a run it isn't sure of whole |
| `apply.py` | Every settled rule applied together, in order |
| `render2.py`, `render3.py`, `render4.py` | Rounds 2 to 4 (round 4 is code): each sentence heard with the text around it, several versions each, the settled rules applied to every version in round 3 |
| `metadata.py` | Loads the 80 public pages live and records what is read with nothing on the page to highlight beside the page's JSON-LD and meta tags (a capture strips them): the survey behind the roadmap's header failures. Makes ordinary requests to public pages; `data/clean-up/metadata.json` |
| `serve.py`, `index.html` | The listening page, all four rounds |

## Prototype versus real

- **The page's marks are the signal for footnotes and joins, not the text.** A text-only pattern for a footnote number found 135 of 171 sentences with a numeric `<sup>` and matched 165 sentences that hold none (`int4`, `arm64`, `o1`, `Exp.1`, Goodreads' "stars2"). Whether the contract carries such marks is the plan's question.
- **Code gets the same rules** (round 4, `render4.py` and `apply.py`, which applies every settled rule in order): the owner chose the rules on all ten code sentences, including the two where a prose rule misfires (a letter citation drops `[i]`; a numbered listing gets a pause after each line number).
- **The word split is a stand-in.** `words.py` splits "skillsyouneed" and "thispersondoesnotexist" and leaves "newyorker", "nytimes" and "simonsfoundation" whole. `wordninja` (a word splitter built on English word frequencies) wasn't tried, since it needs a download; the plan's research pass weighs it.
- **Names take an ordinal by a list here** (Richard, Henry, Elizabeth, George, Louis); the plan decides how a name is told from "World War II" or "Part II".
- The rules are written for listening, not for the app: no map back to page text, no tests, and rounds 1 and 2 apply each rule alone.
