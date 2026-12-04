# The owner's feedback, by page (header session, slice 6b)

The owner's own words, kept as they batch their review. The agent holds its reply until they say they're done, then proposes rules for the whole batch, with each rule's reach on the corpus. Not committed code: a working note for the session.

## public-16 (Ars Technica, T-Mobile) — 2026-12-02

- "Too slow" is the page's section label. It ought to be excluded; it is read as body now.
- "Jon Brodkin" in the line "Jon Brodkin – Nov 11, 2026 3:32 PM | 71" is the author and should be read as the byline. It is untinted and not read now. The date is right (amber), the "71" comment count is right (not read).
- Headline and the description line are right (amber); the image credit is right (excluded).

## public-11 (the New Yorker's "Now What?")

Owner's sample (27 items, ticked from the first four interview sections, saved as `data/header-samples/public-11.json`): the headline, the standfirst ("Republicans have suffered one of the worst midterm defeats…"), the date, "Interviews have been edited and condensed.", then for each question the question, the interviewee's name and role, and the answers. Meant as an example of what to read across the whole page, not a complete verdict. The topic label ("for Democrats") was not ticked.

Cause of the page reading almost nothing: Readability deleted the wrapper of the whole article area because a class name contained "header", and kept the footer instead. A narrow retry (without that deletion when it keeps at least twice the words and 200 more) is in the prototype's copy; it changes this page only.

Still open for the batch: the interviewee name and role lines, the standfirst and the "edited and condensed" note (not read), and the topic label (read, probably shouldn't be).

### public-11: where it ended (2026-12-03)

Four changes in the prototype's `page/`, each reaching public-11 only among the 129 captures (checked by comparing every other capture's read text before and after):
- `extract.ts`: when Readability without its "unlikely candidate" deletion keeps at least twice the words and 200 more, the article is read again with all three of its clean-up steps off (a class name such as `...header-padding` had deleted the wrapper of the whole article area; the same class-name scoring cuts short lines such as an interviewee's name).
- `extract.ts`: a piece not found in the shown text but found once a leading separator is removed is placed without it (the role line ", Former Secretary of Transportation", where the comma is a hidden span).
- `header.ts`: the line right after the headline is a standfirst up to 60 words, not 40.

Result: the page reads about 14,800 of 15,745 words, with the headline, standfirst, date, and every question, interviewee name and role, and answer. The footer teasers are no longer read.

Held for the batch: the nine topic labels ("for Democrats" and so on) are read as body text. They are a table of contents and shouldn't be, but no rule that isn't about this site's markup is known yet; if none turns up, reading them is acceptable (owner, 2026-12-03). Safari paints no highlight on them (text directly in a flex box), so the review view can't show whether they are read; the harness's data does.

Not a rule to port: a byline from the metadata ("The New Yorker") isn't read, which is decision 5 and is ported separately.

## public-28 (The Conversation, extreme weather and investment)

Verdict saved by the owner (37 items). It differs from the extraction in four places:
1. The date "Published: November 12, 2026 8:42am EST" is read. The page wraps the hero image, headline and date in one `<figure>`, and the header finder skipped every line in a figure. Fixed (owner agreed, 2026-12-03): a figure that holds the headline is the page's header. Reaches public-28 and public-29 only; both gain a date.
2. "Jonas Gamso" in the author box at the end of the article is read where it stands (the extraction reads the metadata's name in the header, with nothing highlighted). Held for the batch. Owner's tentative view: an author name listed at the end of an article should be read there too; they recall other pages like it.
3. The affiliation line under the name ("Associate Professor of International Trade and Global Studies, Arizona State University") is read. Held with 2.
4. The hero caption above the headline ("Widespread flooding in Thailand in 2011 forced several major automakers to cut production. Paula Bronstein/Getty Images") is read: on the page it looks like a subtitle, not a caption. The mid-article caption ("An aerial view shows scores of vehicles…") is correctly left unread. Held: if no general rule separates the two, leaving the hero caption unread is acceptable (owner).

## public-29 (The Conversation, retail anchor stores)

Verdict saved by the owner (34 items). Same pattern as public-28, nothing new:
- Three authors listed at the end ("Vivek Astvansh", "Preetinder Kaur", "Pushpinder Gill"), each with an affiliation line under the name, are read where they stand. The extraction reads only "Vivek Astvansh", from the metadata, in the header with nothing highlighted; the metadata names all three. Held with public-28's items 2 and 3 (two pages so far, both The Conversation).
- The date is read through the figure fix. The hero caption ("Nearby stores might not actually…") is unread, as in the extraction; the owner accepts that while no general rule separates it from a caption.

## public-42 (Simon Willison's weblog, an entry with no headline of its own)

Verdict saved by the owner (33 items). Differs from the extraction in two places:
1. The extraction reads the site's name ("Simon Willison's Weblog", an `h1` at the top) as the headline, and the metadata's author as a byline with nothing highlighted. The owner reads neither: the entries on this site have no headline, and the first paragraph begins with the entry's title ("Research parse_number() as a SQLite extension: C vs Rust — Four SQLite extensions…"). Cause: the header finder's last resort for a headline is the nearest `h1` above the body, and Readability's own site name isn't checked against it. Measured: skipping an `h1` that is the site's name changes this page only, but alone it makes the page worse (the metadata's title is then read as an unplaced headline in front of a paragraph that starts with the same words, and the site name is taken for the byline because it contains the author's name). A working fix needs three parts; see the chat of 2026-12-03. Held for the owner's choice.
2. The line "Posted 8th November 2026 at 10:26 pm" after the end of the body is read. The header finder looks for a date only between the headline and the body. Held for the batch with the "read at the end where it stands" family (public-28 and public-29's author boxes).

**Held for the batch (owner, public-42):** the site-name headline fix (all three parts) waits. The owner looked at public-74 and brickle-1212 and saw no similar problem on either, so public-42 is the only page known to need it. If a second page with no headline of its own turns up, bring the three parts back with their reach.

## public-47 and public-46 (kottke.org, held for the batch)

Owner's verdicts: 47 keeps the dateline, title, quote and the link card's title and description (the card description is read but the view can't paint it, probably the box-highlight bug). 46 has similar problems, with slightly different sidebar and after-post elements read.

Cause (read from the code and Readability's output, not yet confirmed by switching the step off): Readability picks the sidebar (`#extras-container`, 70 words) as the article on both pages, not the post. The page script's continued-body step then reads the later `div.grid-item` (the post column) wholesale, including Fave, Comments, Related Posts and the member-login prompt. Reach so far: 2 pages, one site. A rule for "the article Readability chose is a sidebar" waits for the batch; measure which of the 129 captures Readability gave a sidebar, footer or nav-like block before proposing one.

## public-70 (blog.google, held for the batch)

Close to right. Two differences from the owner's verdict:
1. The byline "Koray Kavukcuoglu" shows on the page right after the standfirst and is not read as the byline (the metadata names him; the finder found the line but didn't take it). The owner reads it where it stands, with the affiliation line under it, "SVP, Google DeepMind and Chief AI Architect, Google". Same family as public-16's "Jon Brodkin" (rule B), now with an affiliation line.
2. "Listen to article" (the label of an audio control, stream 3294) is read and the owner drops it. A control label, like the share rule's targets; no rule yet.

## The decision-5 pages (brickle-1286, 4332, 4437; held for the batch)

Owner (2026-12-03): on brickle-1286 the byline "(c) Copyright skillsyouneed.com 2011-2026" and on 4437 the date "April 11, 2018" come from the metadata only and are not read, as decision 5 says; the saved verdicts of 11-19 still tick them, to be unticked and re-saved. On brickle-4332 the metadata-only byline "Kuroshima, Hika" is not read either, but the page's own author list under the headline is, "Saho Takagi, Atsuko Saito, ... Kazuo Fujita & Hika Kuroshima" (without the affiliation numbers).

Cause on 4332 (traced with a temporary log, since removed): the author list is a `ul.c-article-author-list` laid out inline, so its line's block is the `<header>` around it, whose name and parent's name say nothing of authors. The byline test looks only at the line's block, its parent and `[rel=author]` / `[itemprop=author]`, so the line scores 0, and the metadata's byline stays unplaced. The line is 152 characters (the limit is 160), and it carries affiliation numbers ("Saho Takagi1,2,3"). Candidate for rule B: a line's text inside an element named as an author, not only the line's block. Reach not yet measured.

## public-68 (ModDB, held for the batch)

Owner's verdict against the harness: drops the byline "GloomGenetics" (Readability took it from the first comment's line, "GloomGenetics - Nov 12 2026 - 3 comments"; decision 5 drops it anyway) and adds two page headings Readability left out: "openQ4" (the mod's name, an h2 at the top of the page, stream 510-516) and "openq4 0.14.1 windows x64" (the file's heading, a span.heading, stream 1266-1291). The verdict still ticks the unplaced metadata headline "openq4 0.14.1 windows x64 file", so it would be read twice; asked the owner whether to untick it. The finder didn't take the page's own heading as the headline because the metadata title adds " file".

## public-64 (Apple developer, held for the batch)

Owner: mostly right; drops the 10 video-card titles the harness reads. They are `a.resource-grid-item` links in a related-videos grid (a thumbnail with a play button, then an h4 title); Readability kept 10 of the grid's 12 cards. The owner calls them image captions. Tension to bring to the batch: on public-47 the owner kept a link card's title and description inside the post, so a "link card" rule would need to tell a card that is the post's content from a grid of related links. Reach not measured. The byline flag ("Apple Inc.", from a copyright footer line) is a false alarm under the metadata rule.

## public-24 and public-25 (held for nothing)

Both saved as right: headline and standfirst on the page, byline and date metadata-only and so not read.

## public-68 (follow-up)

The owner unticked the metadata headline, and then made the metadata rule blanket: a headline, byline, author or date that is only in the metadata is never read (saved as a memory). The view now starts every metadata-only item unticked. 13 pages read a headline from the title because the page doesn't show one; they will read without one once the rule is ported. That also removes part 3 of public-42's three-part site-name fix.

## public-16, 41, 17, 75, 27, 72 (held for the batch; all saved)

All six are the author-on-the-page family (rule B): the metadata names an author that the page shows and the finder doesn't read.
- public-16 (Ars Technica): drop "Too slow"; read the byline line "Jon Brodkin –" and, at the end, the author box "Jon Brodkin Senior IT Reporter".
- public-17 (Ars Technica): same shape: byline "Scharon Harding –" and, at the end, "Scharon Harding Senior Technology Reporter" with the bio paragraph.
- public-41 (jvns.ca): the line the metadata matches is the site title, not a byline; the harness already doesn't read it. No difference from the verdict.
- public-75 (Nature): read the author list line, "Kaare Lund Rasmussen ORCID: orcid.org/... 1, Johannes van der Plicht ... Jesper Lier Boldsen" (stream 2064-2170, ORCID text included in the verdict). Same layout family as brickle-4332.
- public-27 (Quanta): read the two people with their roles after the headline: "Steven Strogatz, Podcast Host" and "Janna Levin, Contributing Columnist". The harness reads the label "Authors" as a byline, and the verdict keeps it.
- public-72 (Cornell): the harness reads "By Caitlin Hayes, Cornell Chronicle" whole as the byline. Matches the verdict; the view can't paint it (the box-highlight bug is the likely reason).

## public-30 and public-31 (Nautilus, held for the batch; both saved)

Same differences on both: the byline "By Jake Currie" / "By David Nield" is on the page and is read (rule B family), and two lines after the article are dropped: "Enjoying Nautilus? Subscribe to our free newsletter." and an image credit ("Lead Image: Sushitsky Sergey / Shutterstock", "Lead Image: MBARI"). public-30 also reads its subtitle "Don't worry, it's good", which the harness doesn't. The harness reads a headshot's initials ("JC", "DN") as a byline, and the verdicts keep them.

The owner unticked the headshot initials ("JC", "DN") on public-30 and public-31: they are read as a byline and shouldn't be. The harness takes the initials in a headshot as the byline (cause not yet traced); a rule to find the real "By ..." line instead belongs to the author-on-the-page family. public-67: saved as right, nothing to change.

## public-32 (Smithsonian, held for the batch; saved)

The push-notification prompt (a fixed `push-sdk-prompt-shell`, 1152x720 in the replay) is the first text in the page and is read: "We would like to send you notifications. Be the first to see new content from Smithsonian Magazine." as body, then "Notifications can be turned off anytime from your browser's settings." as the standfirst. The owner drops both; nothing else differs. Two other pages read text inside a fixed box too (public-69: 20 words; public-20: 35). "Skip to main content" and "Report Ad" are read as body here and the owner kept them.

Harness fault, fixed in the review view (not a page-script rule): the Piano paywall's `tp-modal` layer was hidden with `visibility`, but its offer iframe set its own `visibility: visible` and caught every click, and the site's `.tp-modal-open { overflow: hidden }` beat the view's scroll unlock. Hidden layers are now `display: none`, a layer holding read text lets clicks through to its children too, and the unlock raises its specificity. Checked on public-32: the page's centre now answers to the body, and it scrolls.

public-32 (view fault, fixed): one read piece, the lone "4" of the video ad's countdown (fixed box), made WebKit tint the sticky menu, the banner, the push prompt and the article-link blocks below it as if read, while hover correctly said "not read". The view no longer paints read text inside a fixed box; the owner confirmed the tints are gone. The "4" is still read by the harness; a rule skipping text in a fixed non-article box (push prompt, ad player) is for the batch, with public-69 and public-20.

public-69 (view fault, fixed): the page fades its text in from a script (97 `.reveal` elements at opacity 0, nothing to run them in the capture), so the review page looked empty although the harness read 2,290 words. The view now lifts the opacity of the elements around read text. In real Safari the script reveals each block as it scrolls into view, and the page script reads a block's text whatever its opacity, so nothing to change there; to check in the live page when its turn comes.

public-69 (owner, 2026-12-03): not to be remedied. It is an extended chart with scattered text, not an article with charts in it, and however Lector reads it is fine. So its sticky ladder card (19 words) does not need protecting from a fixed/sticky-box rule, and no verdict is needed. public-20: the owner drops "How to Do It" (a section label) and the Slate Plus sign-up pop-up's two paragraphs (35 words, a sticky Piano `slate-roadblock` in the article); a rule for pop-ups has to cover sticky as well as fixed boxes (public-32's push prompt and ad player are fixed).

## public-36, 37, 74, 59, 58, 45 (2026-12-03)

- public-36 and public-37 (Washington Post): the "165 / 156 words read inside a fixed box" flag is a false alarm. The fixed box is the page's own `<body>`, locked in place while the subscriber sign-in pop-up is open; the pop-up's text isn't read. The owner sees nothing wrong behind it. public-36's verdict agrees with the harness; public-37 has none saved.
- public-74 (no headline of its own), public-59 and public-58 (Paul Graham essays whose headline is an image): nothing to read as a headline; with the metadata rule these now read without one, as the owner wants.
- public-45 (OurCal landing page): the owner marks "Shared calendar. Meet messenger." (an `h2.hd-heading` in two `span.hd-line`s, read as body) as the headline; the page's `h1.lede` is read as the standfirst. Held for the batch: a headline in an h2 when the page's h1 is a standfirst.

## The batch's rules, built in the copy (2026-12-04)

The owner chose all three (R1 to R3) and had the gaps recorded in the roadmap. Measured on all 129 pages against the saved verdicts: 5 pages closer to their verdict, 3 further (brickle-4253, public-27, public-68), 69 unchanged.

- R1, the author on the page: a line in the header zone that holds a name from the metadata's byline, isn't sentence-like (at most a quarter lower-case words, no closing full stop), and isn't in a footer, aside, nav, form, comment or the site's logo or title. Needed alongside it: initials (two or three capitals) and a bare "Authors" label are never a byline; a second author's name line is read too; the header zone runs to the last piece Readability's first four kept when none of them is prose. Gains: brickle-4332, public-30, 31, 70, 75; public-27 reads both names, with their job titles. The eight lines a plain "contains the name" rule would have read wrongly (public-40, 41, 64, 68, brickle-2339, 3278, 9594, 3469) are unchanged.
- R2, pop-ups: text inside a fixed or sticky box, below the element holding the body, is skipped as "pop-up". Gains: public-20, public-32. Costs: public-68's sticky downloads list (7 words the owner kept) and public-69's ladder (waived).
- R3, section label: a line right above the headline of at most five words and 40 characters, no closing stop, no date, not a menu, is a label whether or not it is in a link or a kicker class. Gains: public-16, public-20. Cost: brickle-4253's "Fake Friends".
