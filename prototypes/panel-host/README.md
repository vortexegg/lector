# Prototype: where an on-page panel can live

Throwaway code for the on-page controls phase's panel-placement question, run at its first `start-phase` (2026-12-11), before the menu bar phase was moved ahead of it. None of it is app code.

**Question:** the popover needs one element of Lector's own in the page (amending the first phase's invariant 7). Do pages keep an element added after they load, under `<html>` or under `<body>`, and does page CSS reach it?

## Run it (the agent, in Playwright's WebKit)

```bash
uv run python -I prototypes/panel-host/probe.py
```

On 26 live public pages it adds a `<lector-ui>` host under `<html>` and another under `<body>`, each with an open shadow root holding a fixed panel at the top right (`:host { all: initial; position: fixed; z-index: 2147483647 }`), scrolls for 15 s, and checks each host is still in the page, laid out as set, and on top at its panel's centre. It writes `hostprobe.json` beside itself.

## What it showed (2026-12-11)

- Every page kept both hosts, React and Next.js sites (The Verge, Vox, WIRED, Medium, the Substack blogs, ipo.anthropic.com) and the New Yorker's scroll-time rebuild included.
- Page styles didn't reach either: each stayed fixed, full size and opaque.
- Only nature.com covered it, with its cookie `<dialog>`: a page's modal dialog sits above the panel and makes it unclickable, the trap research predicted.

**Recommendation for that phase, with the research behind it:** one `<lector-ui>` element appended last to `<html>`, an open shadow root (closing it hides nothing from scripts in the page's own world, where Lector's runs), page styles reset on `:host`, fixed position at the top z-index rather than the Popover API's top layer (which brings Safari bugs and the same modal trap). To check in real Safari in that phase's popover session: a page modal over the panel. The roadmap's on-page controls entry holds this.
