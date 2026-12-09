# Misbehaving pages: probes

Throwaway probes for the misbehaving-pages slice of the any-article phase. None of it enters the app.

## The dialog probe

**Question:** what Safari's `do JavaScript` does while the page shows a dialog, so the slice can choose how the bridge stops a dialog from freezing the reading's tick. The bridge slice's plan assumed that a call waits for AppleScript's two-minute timeout, but no one had measured it.

**Run it (the owner, in a terminal):**

    uv run python prototypes/misbehaving/dialog_probe.py

It opens one Safari window on `probe.html` and leaves it open, because scripts that closed their own Safari window have closed the owner's other windows. The terminal says when to dismiss each dialog with its button, which in Safari 27.2 is labelled Cancel. The results are printed and saved as `dialog-probe-results.json` beside the script.

**Steps:**

0. The normal time per call, for in-process AppleScript and for a hand-built Apple event, and a check that the page saw every event.
1. AppleScript's `with timeout` of 1 s and of 0.25 s while an alert is up: does it give up on time, does a fraction of a second count, and do the calls that timed out still run in the page once the alert is dismissed?
2. Six Apple events sent with a 0.2 s timeout while an alert is up, as six ticks would send them: the same questions.
3. The same during a "leave this page?" prompt (optional).

**Prototype code versus real components:** `Probe.event` builds Safari's `do JavaScript` event (`sfri`/`dojs`, the tab in `dcnm` as `tab N of window id W`) by hand and sends it with `NSAppleEventDescriptor.sendEventWithOptions_timeout_error_`, which takes its timeout in seconds, fractions included. The AppleScript calls use the bridge's own `run_applescript` and `literal`.

**Findings:**

- **Run 1 (2026-12-07, Safari 27.2), stopped at its step 2.** A plain `do JavaScript` call made while an alert was up waited 46.1 s and then ran in the page and answered. So the call doesn't fail during a dialog: it holds the caller until the dialog goes away. The alert showed the page's text with a single **Cancel** button and no OK, which isn't explained yet. The run's Apple event figures are void: the probe sent its events with options `0`, which doesn't wait for a reply, so each answered nothing in 0 ms. The probe now sends with `NSAppleEventSendDefaultOptions` and checks at step 0 that the page saw every event. Its 0.25 s AppleScript call met a closed window (error -1728), so it says nothing about fractions. The 46.1 s was how long the owner took to find the probe's window, which had opened behind their other windows, as the corpus script's window did (the tabs slice owns that); the probe now brings Safari and its window to the front and waits for the owner before its first step.
- **Run 2 (2026-12-07, Safari 27.2), every step.** Results in `dialog-probe-results.json`.
  - **Normal calls:** AppleScript 3 ms at the median, the hand-built Apple event 1 ms, and the page saw all 10 events.
  - **AppleScript's `with timeout` takes fractions of a second.** While an alert was up, `with timeout of 1 second` gave up with -1712 ("AppleEvent timed out") after 1026 ms, and `with timeout of 0.25 seconds` after 272 ms. So the bridge's own AppleScript can carry a short timeout, and a hand-built Apple event isn't needed for one.
  - **The hand-built event times out as precisely:** six sent with a 0.2 s timeout each gave up after 201 to 203 ms.
  - **A call that timed out still runs in the page once the dialog closes.** Both AppleScript calls and all six events ran, in the order sent, in the same millisecond, when the owner dismissed the alert; the call after it answered in 5 ms. A tick that times out is therefore not lost: its `tick()` runs later and hands its commands to no one.
  - **A "leave this page?" prompt holds calls the same way:** the prompt appeared, and three events timed out after 0.2 s each. The call sent after the owner chose to stay also timed out, so this step doesn't show when calls resume after that prompt.
  - For comparison, the smoke script measured a tick's answer at 3 to 7 ms at the median and 33 ms at most (the bridge and close-out slices).

## Capturing the Guardian's interstitial when it shows

**Question:** where the "support us" ask stands in the Guardian's article ([public-00](http://127.0.0.1:8765/#public-00), the Nvidia story) when it is in the page, and so whether a reading whose sentences are fixed at `init` can leave it out. The roadmap's *An interstitial inside the Guardian's article text* has what is known. The owner hasn't heard it read in the playback since the header slice, so the slice may drop the item if the capture shows nothing to fix.

**Run it (the owner, in a terminal):**

    uv run python prototypes/misbehaving/capture_when_seen.py

It loads the page in a Safari window of its own, brought to the front, waits for the page to settle as `scripts/capture_corpus.py` does, then waits for the owner to press Enter in the terminal once the ask shows inside the article's text (or `n` to capture without it), and keeps the capture as `data/corpus/safari-guardian-seen/`. It calls the corpus script's own `capture_all` with only `settle` swapped for one that waits for the owner, and like that script it never closes its window.

**Findings (2026-12-07, the owner's run, Safari 27.2):** the "support us" ask didn't show. A sign-in gate did, and `uv run lector read` read it in place of the article; the owner captured the page with the gate up as [safari-guardian-seen](http://127.0.0.1:8765/#safari-guardian-seen) (local only).

- **The gate isn't an overlay.** It is a block, `div#sign-in-gate`, placed in the article body after its second paragraph, not a fixed or sticky box (the capture records neither on it). It carries a `<style>` whose rule `.article-body-commercial-selector > * { display: none; }` hides every other block of the body, so the rest of the article is still in the page, hidden with `display`: 26 paragraphs, from "Shares in the chipmaker plunged…" to the end.
- **What a reading reads, replayed in WebKit:** 17 sentences: the headline, standfirst, byline and date, the two paragraphs the page still shows, then the gate's 11 ("The Guardian", "This is not a paywall", "Enter your email to keep reading - for free.", "It takes just 30 seconds", through to "Not signed in before?" and "Create an account"). That is everything the page shows, in order: the page script reads what shows, the pop-up rule doesn't apply (the box isn't fixed or sticky), and no call-to-action pattern matches the gate (its name is a sign-in, not a sign-up, and its text doesn't open like one).
- **For comparison,** the earlier capture [safari-guardian](http://127.0.0.1:8765/#safari-guardian), taken without the gate, reads 45 sentences, the whole article.
- **The owner's ruling (2026-12-09): no special handling.** Closing the gate before starting a reading reads the whole article, and with the gate up a reading reads what the page shows. The roadmap's entry is closed with this.
