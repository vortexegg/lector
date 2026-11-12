# Judging what a read-aloud tool reads from a web article

A tool reads web articles aloud. Before it speaks, an *extractor* decides which text on the page
is the article. You are judging three candidate extractors against the owner's rules.

## The owner's rules

**Should be read:**
- the article's body: every paragraph, the headings inside it, lists, block quotes, and tables
- the headline
- the standfirst (subtitle, dek: the line or two under the headline summing up the piece)
- the author's name, the date, and the section label (kicker) near the headline

**Should not be read (the owner doesn't want them, or doesn't care):**
- image captions and photo credits ("Photograph: …", "Credit: …", "Getty Images")
- "most viewed", "related", "recommended", "more from" lists
- newsletter sign-ups, subscribe pitches, calls to action, donation asks
- site boilerplate: navigation, menus, footers, cookie notices, "From Wikipedia, the free encyclopedia"
- teasers or links to other articles placed in or around the body
- also ads, share buttons, comment sections

Anything else (author bios at the end, footnotes, editor's notes, corrections): note it, but
treat it as a judgement call, not a failure.

## What you're given

Each article is an outline of every visible line of text on the page, in page order. Each line
starts with four marks:

- `H` the current extractor reads this line, `.` it doesn't
- `R` Readability reads it
- `X` the hybrid reads it (Readability without captions, plus the current extractor's lines
  that come before Readability's first paragraph, which is how it gets the headline area)
- `c` Readability marks this line as a figure caption

Long runs that all three read are folded: "(… N more lines …)". Runs of short lines nobody
reads (menus, footers) are folded into one sample line. Lines are clipped at about 200
characters.

## What to report, per article

First decide whether the page is an article at all. If it is a paywall page, a bot check, an
error, a video or audio page with little text, a link-list or home page, or a code
repository, mark it `not_an_article` with the reason, and skip the candidates.

Otherwise, for each candidate (`H`, `R`, `X`):

- `verdict`: `good` (reads the article as the owner wants, at most trivial slips), `minor`
  (small slips: a caption or two, a missing date, a short related list), or `bad` (misses a
  meaningful part of the body, misses the headline, reads a lot of junk, or reads the wrong
  thing entirely)
- `missed_body`: body text it fails to read, as a rough word count plus a short example
- `missing_header`: which of headline, standfirst, byline, date or section label are on the
  page but not read
- `junk`: the unwanted categories it reads, each with a short example
- `notes`: anything else worth knowing

Be concrete, quote short examples, and judge only from the outline. Don't guess about what the
page might contain beyond it.
