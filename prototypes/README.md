# Prototypes

Throwaway code from **interactive design sessions** (see [../AGENTS.md](../AGENTS.md)). The agent writes it ungated; none of it enters the app. Each session gets its own subdirectory with its own README saying which slice it served, what question it answered, how to run it, and which pieces are prototype code versus real components.

What makes a session work, learned the hard way:

- **Build it outside the app.** A prototype is never built, linted or tested with the real code, so it can't break the real gate and needs no test coverage. It has its own package manifest.
- **Compose the real components; don't copy them.** When the session's subject is something *around* existing components (a menu over a list, an overlay holding a picker), alias the app's component library into the prototype (for a Vite app: `resolve.alias` to the real `lib` directory, `resolve.dedupe` for the framework runtime, stubs for framework-only modules, and a proxy to the dev backend) so the tuned components run unchanged. Copies drift behind the real ones. Copy-and-fixture is right only for sessions that need to *change* the components themselves.
- **Use real data at real scale.** Findings that decide a design are often invisible on ten rows. A fixture drawn from real data is **personal data**: gitignore it and commit a generator script instead.
- **Hold everything else constant.** When comparing options, render them through the same styles and the same data, so the comparison is about the thing being compared.
- **Instrument it.** An on-screen event log turns "it feels wrong" into a specific, checkable claim.
- **Verify the harness before believing a finding.** When an option behaves badly, check the prototype first: harness bugs masquerade as findings about the option.
- **Measure in a flushed frame.** Await a frame and measure the viewport, not the DOM, before calling a visual finding real. Use a headed browser when focus or visuals matter, and a real browser rather than an editor's embedded webview for keyboard work.
- **Let "done when" close on named exceptions.** A session that judges a corpus item by item never gets every item agreeing, and chasing the last few costs more than they teach. Write the exit as "agrees, except for exceptions each named with a reason and a home", and offer to wrap up when the remaining items stop changing rules. The extraction session's "done when" asked for full agreement, ran until the owner was saturated, and was rewritten at the end to accept 13 named exceptions.
- **Keep it, and consult it at plan time for mechanism, not just look.** A state shape the prototype got right is worth porting into the plan rather than re-deriving, but verify it fits: prototypes skip routing, persistence and edge cases on purpose.
