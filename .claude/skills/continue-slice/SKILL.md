---
name: continue-slice
description: >-
  Resume this project's phased, sliced development in a fresh chat session.
  Use this whenever the user wants to pick up implementation work — phrases
  like "continue the slice", "let's keep going", "start the next slice",
  "where were we", "resume phase 1", or an explicit "/continue-slice". It
  rebuilds context from the pinned design spec, slice index, current slice
  plan and roadmap; determines what's already done from git history and plan
  checkboxes; then resumes the in-progress slice, writes and starts the next
  slice's just-in-time plan, or — at a phase boundary — hands off to
  `start-phase`, always following the review-gated, approve-don't-transcribe
  working style. Prefer this over ad-hoc re-orientation any time work spans
  more than one session.
---

# Continue Slice

The project is built in **phases**, each phase in small **slices**, each slice
as a review-gated collaboration where the agent implements through the owner's
per-file approval, with a hand-typing opt-in (see AGENTS.md). Sessions are
short-lived but the work is long, so this skill exists to reconstitute context
reliably and drop back into exactly the right place.

Work through the steps in order. Don't skip the orientation; guessing state
from memory is how duplicate or contradictory work happens.

## Step 1 — Rebuild context from the pinned artifacts

Read these, in this order. They are the source of truth; your memory of prior
sessions is not.

1. `AGENTS.md`: the working conventions. **Re-read every time.** Everything
   below assumes its rules, its gates and its gated paths.
2. The design specs (`docs/superpowers/specs/*.md`, one per phase): the
   current phase's, plus earlier ones where they define the data model and
   invariants this phase builds on.
3. The slice index (`docs/superpowers/plans/*-slices.md`, one per phase): the
   ordered slices with goals and "done when" criteria. **A phase with no slice
   index hasn't been initiated.** That is the signal for Step 3b, not an error.
4. The current slice's detailed plan (`docs/superpowers/plans/*slice*.md`).
5. `docs/roadmap.md`: check "things learned" for constraints on current work.

Paths carry dated filenames; discover them by globbing rather than assuming.

## Step 2 — Determine what's actually done

Establish ground truth from evidence:

- **Git:** `git log --oneline -20`, `git status`, current branch. Commit
  messages map to plan tasks; uncommitted changes signal work mid-flight.
- **Plan checkboxes:** checked steps (`- [x]`) are done; the first unchecked
  step is where to resume.
- **The slice index status:** which slice is in progress versus done. If every
  slice is `_done_` and the exit criteria are met, you're at a **phase
  boundary**.
- **Run the gates** listed in AGENTS.md to confirm the tree is as green as the
  checkboxes imply. If reality and the checkboxes disagree, trust the code and
  reconcile the plan.
- **If the owner executed a plan solo** (commits landed that you didn't
  present): diff every touched file against the plan's code or the planning
  scratch copy, run the gates once, do the steps the plan marks "(agent)"
  (spec amendments, checkboxes, the index Result note), and leave the merge
  to the owner.

Then state in one or two sentences where things stand and what you're about to
do, so the owner can correct you before any work happens.

## Step 3 — Resume, start the next slice, or initiate the next phase

Check in this order; the outermost condition wins.

**If the whole phase is complete**: hand off to `start-phase` (Step 3b).

**If the current slice is incomplete**: resume at the first unchecked step and
continue per Step 4.

**If the current slice is complete**:

- **Check the model.** Brainstorming and writing a slice plan is the
  **planning model**'s work (AGENTS.md's model roles). If a lighter model is
  active, ask the owner to switch before starting.
- Mark the slice done in the index with a Result note; update the roadmap if
  the slice taught something that affects later phases.
- Identify the next slice from the index.
- **Create a branch** off an up-to-date `main`:
  `git checkout main && git pull && git checkout -b phase<N>-slice<M>-<short-name>`,
  before writing the plan, so the plan and all its work land on the branch.
- **If the slice introduces a new mechanism or library**, do AGENTS.md's
  research pass first and record it in the plan. **If a relevant prototype
  exists under `prototypes/`**, read its actual implementation as a candidate
  for the plan's mechanism, not just its look. Treat it as an input, not
  truth: prototypes are deliberately incomplete.
- **Write the detailed, just-in-time plan** to
  `docs/superpowers/plans/YYYY-MM-DD-<project>-phase<N>-slice<M>-<name>.md`,
  following [docs/templates/slice-plan.md](../../../docs/templates/slice-plan.md)
  and `superpowers:writing-plans` conventions (bite-sized TDD steps, exact
  paths, complete code, per-task commits). Plan **only this one slice**.
  - **Test before implementation in every task** that adds code, not just the
    first.
  - **Every task that edits an existing file runs the gates right after the
    edit**, so staleness (a dead import) is caught at the task that caused it.
  - **Verify the plan in scratch before presenting it** (AGENTS.md's *Verify
    before proposing*): apply every task to a disposable copy of the repo, run
    it, and put the *observed* figures in each `Expected:` line. Record what
    was checked in the plan's "What was verified" section.
  - **Build failure scenarios from what the real code does**, not from what a
    test stubs. Read the route or function for that exact input before
    writing a "force a failure" step.
  - **Irreversible or owner-only steps** (a migration against real data, a
    deploy) are written out as an explicit owner-run ritual: back up →
    rehearse on dev → dry-run on a copy → run for real → verify by count, not
    size. Never hand over a chained command with an unsubstituted
    `<placeholder>`; capture real filenames from the previous step's output.
  - The close-out merge is `git checkout main && git merge <branch>`, a plain
    fast-forward, run by the owner.
- Present the plan and get the owner's sign-off before executing.
- Once approved, give a **brief slice kickoff** before Task 1: what the slice
  accomplishes and why, the task list (names and goals only), and **which mode
  it runs in** (normal, or interactive design session; see 3c).

## Step 3b — Initiate a new phase

**This is `start-phase`'s job.** Invoke it and follow it. Don't reconstruct its
process from memory, and never write a slice plan for a phase with no spec.

## Step 3c — Interactive design sessions (look-and-feel slices)

Prototype code here is agent-written and ungated: `prototypes/` sits outside
the approval flow by design. Full rules are in AGENTS.md and
[prototypes/README.md](../../../prototypes/README.md).

**Turning the mode on, in this order:**

1. **The slice index says so.** A slice flagged there runs in this mode by
   default.
2. **The owner says so**, in any form: `/continue-slice interactive`, "let's
   do this one interactively", "prototype this first". The owner can turn it
   *off* the same way.

State the mode in the kickoff. If the slice is UX-shaped and neither signal is
present, ask: the mode decides whether code lands ungated in `prototypes/` or
through the gate into the app.

The shape: the agent writes a first pass and shows it running → the owner
drives it → iterate until it's right → the prototype is kept under
`prototypes/` → **the slice then proceeds normally**, with the prototype as the
plan's reference, not a shortcut past review.

**When the owner reports that an option behaves badly, check the harness
first.** Prototype bugs masquerade as findings about the thing being evaluated.

## Step 4 — Execute through the approval gate

- **Check the model.** Task execution is the **implementation model**'s work.
  If the planning model is still active, ask the owner to switch before
  Task 1's pre-verification. This applies to resumed slices too.
- **The approval mode can stay on auto.** Gated paths are explicit `ask`
  rules, which prompt in every mode. **If an edit to a gated file ever lands
  without a prompt, stop and tell the owner before the next one**: a path is
  missing from the `ask` list. Review the edit that slipped through from
  `git diff`, and extend both permission files.
- **Re-read the plan file's own section before presenting each task.**
  Summarization can preserve *that* a task was planned without its literal
  text. Trust the file on disk over recollection of having written it.
- **Lead each task with a sentence or two** on what it accomplishes and why,
  every task, not just the first. **If a hands-on check in this task depends
  on something a later task builds, say so up front**, so a known gap doesn't
  read as a bug.
- **Approve, don't transcribe** (AGENTS.md is the full rulebook): pre-verify
  the whole task against a disposable copy, then apply file by file, one edit
  call per file, in plan order, never a multi-file batch. Each edit gets the
  orientation preamble (what the change accomplishes, what to review closely,
  any deviation from the plan and why) and pauses for approval. **Never
  dispatch subagents to write functional code**; the per-file gate is the
  point. Either party may declare the typing opt-in for a task.
- **Commands:** the gates run agent-side with output in chat, tied to the
  plan's `Run:`/`Expected:` lines. Everything else goes through per-command
  approval. `git push`, `git merge` and the owner-only operations are never
  the agent's. The owner commits each task; propose the one-line message.
- **Test counts come from the scratch run: observed, never recalled or
  derived.** If the real-tree run disagrees with scratch, surface it as a
  finding (a gitignored artifact the copy lacked, say); don't paper over it.
- **When a post-approval test fails, diff what was applied against the plan
  first.** If it matches, rerun once. A matching diff plus a failing rerun is
  the point to reach for `systematic-debugging`.
- **After an approval, go straight to the next file.** The approval prompt is
  the owner's checkpoint, so don't end a turn with "say next" or wait for a
  go-ahead before the following edit in the plan. Stop only when the owner
  rejects or comments on a hunk, when a step needs the owner (a commit, a
  command that takes over their screen or Safari), or at the task's end.
- **A defect only a person can see (paint, focus, layout in a real browser):**
  switch to the planning model for the diagnosis if the owner agrees, treat
  the owner as the witness, and run one variable at a time. Announce each
  step in the chat (a window title or console line the owner can't see
  doesn't help), ask before anything takes focus, and never capture the
  screen: see AGENTS.md's stack note on probing what Safari paints.
- **When guessing about a runtime or layout bug isn't converging, measure.**
  Get concrete values from a live browser (Playwright, headed when focus or
  visuals matter), read the library's own source for library-internal
  behaviour, or build a one-variable-at-a-time test page. Don't trust a fix
  verified only against your own narrow synthetic reproduction over the
  owner's real report.
- **A walk or listening run the owner performs: put every step in the chat turn itself**, numbered, each with what they should see or hear, and the judgements they're asked to make marked. Never "see Run 1 in the plan": the owner is at a terminal and a browser, not reading the plan file, and a run started on a pointer has to be redone.
- **An error seen once and not reproducible**, with evidence pointing away from
  the change under test, gets recorded with exactly what to capture next time
  (the message text, the state at that moment, the log line), not chased.
- **Split independently motivated fixes into separate changesets by default**,
  but don't insist when the split needs a fragile `git add -p` inside one small
  file; small, closely related same-session changes can share a commit.
- **Don't run speculative cleanup** (`rm`, resets, reformatting other files)
  outside the task's scope. Check `git status` first.
- **The owner batches feedback.** If they say they're accumulating notes, hold
  until they signal they're done.

## Step 5 — Close out the slice: review, then prompt to commit

When the **last task** lands (steps done, gates green, committed):

1. **Review the slice's work** across all its tasks (diffs, not just
   checkboxes) for correctness, consistency with the spec, and anything the
   per-task cycle missed end to end. If the slice absorbed, swapped with or was
   folded into another, pull that slice's *original* scope from git history
   and walk it line by line against what landed. Sweep the spec's deferred
   list, the plan's self-review and any prototype README for "deferred" or
   "not decided here" with no destination. Re-home every remainder.
2. **Resolve anything the review turns up** through the approval flow.
3. **Offer the `auditing-names-and-comments` pass** when the slice introduced
   new vocabulary.
4. **Write the slice index's Result note** (what landed, gate counts, any
   deviation from plan and why) and remind the owner to commit anything still
   uncommitted, with a proposed one-line message. The merge to `main` is
   theirs.

**When the slice is the last in its phase**, its plan carries the phase-level
close-out: walk the spec's exit criteria one by one against the running
system, deliberately chaining operations from different slices; fix what the
walk finds as added tasks (TDD like any other); then mark the phase done in the
index and the roadmap and record what it taught later phases.

## Step 6 — Keep the pinned artifacts current

Update plan checkboxes as steps complete; update the slice index when a slice
starts or finishes; record design refinements in the spec and cross-cutting
learnings in the roadmap as they arise; refer to future phases by name, not
number.

## Step 7 — Reflect: capture instruction and memory updates

The last thing before ending a slice session, once the owner has committed:
review the whole session for anything that should outlive it.

- **Process corrections or confirmations from the owner.** Codify durable
  rules in this skill or `AGENTS.md`, since a rule on disk survives harness
  switches and fresh sessions and a memory alone doesn't.
- **Project-level learnings** (design decisions, real-data gotchas,
  constraints for a future slice) go in `docs/roadmap.md`, not here.
- **Mistakes that caused rework** earn a guardrail in this skill or
  `AGENTS.md`, so they don't recur.
- **Worth porting back?** If a change here is about the workflow rather than
  this project, note it for the upstream kit (see the kit's `README.md`,
  "Porting improvements back").

Do this once per slice, not after every task.

## What good looks like

By the end of a `continue-slice` session, the owner has reviewed, approved and
committed tested code that advances exactly one slice (or completed one and
cleanly teed up the next), the pinned artifacts reflect reality, and nothing
was applied outside the approval gate.
