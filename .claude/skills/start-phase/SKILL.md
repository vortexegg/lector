---
name: start-phase
description: >-
  Initiate a new phase of this project — the once-per-phase work that turns the
  roadmap's intent into a design spec, a slice index, and a first slice ready
  to build. Use when the user says "start phase 2", "let's begin the next
  phase", "kick off the <name> phase", or types "/start-phase". Runs the
  phase's pinned design spikes, brainstorms the design, writes and commits the
  spec and slice index, then hands off to `continue-slice` for slice 1. Use
  `continue-slice` instead for any work *within* an already-initiated phase,
  and `start-project` if the project has no roadmap yet.
---

# Start Phase

The project is built in **phases**, each phase in small **slices**, each slice
as a review-gated collaboration where the agent implements through the owner's
per-file approval, with a hand-typing opt-in (see AGENTS.md). This skill covers
the boundary between phases: the work that happens exactly once per phase,
before any slice exists.

**A phase is not decomposed into slices ahead of time.** `docs/roadmap.md`
carries a phase's *intent*; this skill turns that intent into an agreed design
and an ordered set of slices. Skipping it produces a slice planned against no
data model and no exit criteria, which is how a phase ends up half-built in a
shape nobody agreed to.

Work through the steps in order.

## Step 0 — Check the model and confirm the boundary

- **This is the heaviest reasoning in the project**: a phase's data model, its
  interaction with everything already built, and its decomposition. Confirm
  the **planning model** (AGENTS.md's model roles) is active. If a lighter
  model is loaded, ask the owner to switch via the harness's model picker
  before starting.
- **Confirm the previous phase is actually closed**, from evidence rather than
  assumption: its slice index shows every slice `_done_` with exit criteria
  marked met, `git status` is clean, `git log --oneline -10` shows the
  close-out on `main`, and the gates listed in AGENTS.md are green. If the
  previous phase is *not* closed, stop: that is `continue-slice`'s job. (For
  the project's first phase there is no previous phase; confirm instead that
  `start-project` left a committed README, roadmap and filled-in AGENTS.md.)
- **State in one or two sentences** which phase is starting and what the
  roadmap says it covers, so the owner can redirect before any design work.

## Step 1 — Rebuild context from the pinned artifacts

Read these. They are the source of truth; recollection of prior sessions is not.

1. `AGENTS.md`: the working conventions. **Re-read every time.**
2. `docs/roadmap.md`: the incoming phase's entry in full (goals, the work,
   dependency rationale, pinned open questions, pinned **design spikes**).
   That entry is the *input* to this skill's brainstorm, not a summary of its
   output. Also read "Cross-cutting notes / things learned" for decisions
   that constrain the new work.
3. **Every earlier phase's design spec** (`docs/superpowers/specs/*.md`), the
   first phase's above all when it's the source of truth for the data model
   that later phases extend and whose invariants they must honor.
4. The previous phase's slice index (`docs/superpowers/plans/*-slices.md`) for
   its Result notes: what actually happened versus what was planned.
5. `docs/design_notes.md`: the owner's raw notes, where they exist for this
   phase. Raw input only; the roadmap is the resolved intent and wins where
   they disagree.

## Step 2 — Run the design spikes that shape the phase

The roadmap pins design spikes to phases. **Sort them before running any:**

- A spike whose answer **changes the data model or a public contract** (a
  schema, an API shape, a file format) must be settled *now*, before the spec
  commits to it. The spec can't be written honestly around an open schema
  question.
- A spike that **cuts across slices or phases without touching the schema**
  must also be settled *now*, in the spec: an architectural convention every
  later view or module must honor, or a library chosen against the *next*
  phase's needs too. Nothing else will settle it, and the first slice to need
  an answer will decide it implicitly by whatever is convenient.
- A spike that only shapes **one slice's implementation** can wait for that
  slice's planning, and the spec should say so explicitly rather than
  pretending it's decided.

Say which kind each spike is and get the owner's agreement before proceeding;
don't silently decide that a schema or cross-slice question is an
implementation detail.

Run the shape-defining ones as actual spikes: a focused question, the smallest
investigation that answers it (against real data where possible), and a
recommendation. Anything built to answer one is throwaway and labeled as such.
For any spike choosing a mechanism or library, do AGENTS.md's research pass
first.

## Step 3 — Brainstorm the phase

Use `superpowers:brainstorming` on the **architectural path**: clarifying
questions one at a time, 2–3 approaches with trade-offs and a recommendation,
then the design presented in sections with approval after each.

The owner expects a **genuine critical pass**: gaps, inconsistencies, and
challenges to decisions, including ones already in the roadmap. Agreeing with
the roadmap because it is the roadmap defeats the point of this step; this is
the moment its assumptions get tested against a real design.

## Step 4 — Write the phase design spec

Write to `docs/superpowers/specs/YYYY-MM-DD-<project>-phase-<N>-<name>-design.md`,
following [docs/templates/phase-spec.md](../../../docs/templates/phase-spec.md)
and the previous phase's spec where one exists. It must cover:

- **The data model or contracts this phase adds**, and which parts are stubs
  for later phases versus populated now.
- **The invariants it must honor**, including those earlier phases established
  that this phase could plausibly violate.
- **How it interacts with what already exists.**
- **Ownership and any safety boundary**, wherever the phase introduces
  destructive operations or touches real data.
- **Exit criteria**: a concrete, checkable statement of "this phase is done"
  (something like "the real 15k-row input imports idempotently through the
  UI; re-import and deletion invariants hold"). Vague exit criteria are the
  most common way a phase fails to end.
- **What is explicitly deferred, and to which phase**, by *name*, not number.
  Every deferral names its home.

Then run the spec self-review from `superpowers:brainstorming`: placeholders,
internal contradictions, requirements that could be read two ways. Fix inline.
Ask the owner to review the written spec before continuing.

## Step 5 — Write the phase's slice index

Write to `docs/superpowers/plans/YYYY-MM-DD-<project>-phase<N>-slices.md`,
following [docs/templates/slice-index.md](../../../docs/templates/slice-index.md).
Each slice gets a goal, what it introduces, its tests, and its **"done when"**
criteria, but **no per-slice implementation detail**, which stays just-in-time.

- **Order by dependency**, and cut slices where the work changes character
  (pure functions before the shell that calls them; backend before the UI that
  consumes it; one screen per slice rather than a whole UI).
- **Prefer more, smaller slices.** A slice that grows past three to five tasks
  gets split mid-phase anyway, and a split mid-slice costs drift. Cut small
  now; small slices also make a pivot cheap.
- **Schema grows just-in-time:** note which slice introduces which tables or
  contracts, so each migration lands in the slice that first needs it.
- **Flag interactive design sessions** on every slice whose subject is look
  and feel.
- **Plan for the phase-close walk to find bugs.** The last slice is a
  close-out whose walk deliberately chains operations from different slices
  (per-slice checks can't cover cross-slice sequences), and its plan says up
  front that fixes land in it.
- **State the phase's exit criteria** at the end, matching the spec's.

## Step 6 — Commit the phase artifacts to `main`

Commit the spec and slice index **directly to `main`**, before any slice branch
exists. They are phase-level artifacts the agent owns (AGENTS.md's commit
split), and they must not live on the first slice's branch: every later slice
needs them, and a slice branch can be abandoned. Run `git status` immediately
before committing.

In the same pass, update `docs/roadmap.md`: mark the phase in progress, link
its spec and slice index, and record anything the brainstorm changed about
later phases.

## Step 7 — Hand off to the first slice

Switch to `continue-slice` and take its "start the next slice" branch for slice
1: create the branch off an up-to-date `main` (`phase<N>-slice1-<short-name>`),
write the just-in-time plan, present it for sign-off, then give the slice
kickoff.

Do **not** carry on into implementation from this skill. `continue-slice` owns
the execution loop, including the switch to the implementation model, the
per-task re-reading of the plan file, and the approval flow.

## What good looks like

By the end of a `start-phase` session, `main` carries a committed phase design
spec with real exit criteria and a slice index of small, dependency-ordered
slices; every shape-defining spike has an answered question behind it; the
roadmap says the phase is in progress; and the first slice is underway or
planned and awaiting sign-off, with nothing implemented behind the owner's back.
