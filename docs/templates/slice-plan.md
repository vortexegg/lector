# Lector Phase <N> · Slice <M> — <Name>: Implementation Plan

<Two or three sentences: what this slice builds, and what it deliberately doesn't (naming the slice that does).>

Source of truth for the design is [the spec](../specs/<spec>.md) §<x>; the slice's scope is the Slice <M> entry in [the index](<index>.md).

Branch: `phase<N>-slice<M>-<short-name>`, off `main` at `<sha>`.

## Global constraints

- **Files touched, and only these:** <list>.
- **Every task ends green on every gate** (<gate commands>) and is its own commit, the owner's to make.
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in plan order.

## Decisions made before planning

1. **<Decision>** (owner, <date>): <what, and why; note any deviation from the spec's letter and which task amends the spec>.

## What was verified before this plan was written

Every line of code below was applied to a disposable copy of the repo at `<sha>` and run there. Each task's **Expected:** line was observed in that copy. <Note any difference between scratch and the real tree, such as gitignored artifacts that change skip counts, and the translation.>

Specifically checked, rather than assumed:

- **<Claim>**: <how it was checked, and the result>.

---

## Task 1: <name>

<A sentence or two: what this task accomplishes and why.>

- [ ] **Step 1: Write the failing test** in `<path>`

```<lang>
<complete code>
```

- [ ] **Step 2: Run it and watch it fail**

Run: `<command>`
Expected: FAIL, `<the exact reason>`

- [ ] **Step 3: Implement** in `<path>`

```<lang>
<complete code>
```

- [ ] **Step 4: Run the gates**

Run: `<gate commands>`
Expected: `<observed counts>`

- [ ] **Step 5: Commit (owner)** — `<one-line message>`

## Task <last>: Close out the slice

- [ ] Review the slice's diffs end to end (agent)
- [ ] Amend the spec where the plan deviated from its letter (agent)
- [ ] Write the slice index's Result note and tick this plan's boxes (agent)
- [ ] Merge (owner): `git checkout main && git merge phase<N>-slice<M>-<short-name>`

## Done when

<The index's done-when, restated with concrete counts.>

## Self-review

<Written after the plan: spec coverage, placeholder scan, type/name consistency across tasks, anything knowingly deferred and where it's homed.>
