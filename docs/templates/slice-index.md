# Lector Phase <N> — Slice Index

A living overview of the slices that make up Phase <N> (<Name>). This is **not** the detailed implementation: each slice's step-by-step plan is written just-in-time (see [../../../AGENTS.md](../../../AGENTS.md)). Source of truth for the design is [../specs/<spec>.md](../specs/<spec>.md).

Last updated: <date> — <status in a phrase>.

## Conventions

- **<How many slices, and why cut this finely.>**
- **Migrations:** <which slice carries each, and the owner-run ritual>.
- **Interactive design sessions:** <which slices, by letter/name>.
- **Every slice ends green on every gate** and is independently reviewable and revertible. Each gets its own branch off an up-to-date `main`, merged back with a plain fast-forward by the owner.
- **Do not run `start-phase` for this phase.** Its brainstorm happened <date>. Use `continue-slice`.

## Slices

### Slice 1 — <name> (_in progress_ | _done_)

- **Plan:** [<plan file>](<plan file>)   ← added when the plan is written

- **Goal:** <one sentence: the capability that exists afterwards>.
- **Introduces:** <modules, tables, endpoints, components>.
- **Tests:** <what proves it>.
- **Done when:** <checkable; includes "all gates green">.
- **Result (<date>):** <written at close-out: what landed, gate counts, deviations from plan and why, anything re-homed>.

### Slice <last> — Close-out (phase exit walk)

- **Goal:** the phase's exit criteria hold against the running system.
- **Introduces:** fixes the walk finds, as added TDD tasks; docs; the roadmap's "done" mark and learnings.
- **Done when:** every exit criterion below is walked and holds, chaining operations across slices rather than repeating each slice's own check.

## Exit criteria

<Copied from the spec's exit criteria, marked met as the close-out walk confirms each.>
