---
name: auditing-names-and-comments
description: Use when a slice or feature is finished and its vocabulary has drifted — result types named after the function that returned them, comments that no longer match the code, or words naming a process rather than the thing itself. Also use when asked for a naming pass, a comment cleanup, or a "de-claudizing" of code.
---

# Auditing Names and Comments

Names written inside a task read fine from inside that task. The test is whether they read to someone who never saw the plan.

**Core principle: a name should say what the thing IS — not what happened to it, which function returned it, or how it got there.**

## Stay in scope

This is a vocabulary audit, not a code review. Unguided reviews of the same code drift into bug-hunting and rank by crashiness, burying every naming finding. **Rank by how badly the name or comment misleads.** Unrelated bugs go in a short list at the end; never let one lead.

## Naming: four questions

| Ask | Smell | Move |
|---|---|---|
| What *is* it? | `FetchResult` — verb-as-noun, named for the call | Name its contents: `StoredArchive` |
| A process property? | "accretion" — that writes are additive, not what the values are | Name the values |
| The mechanism? | `UpsertResult` — how the row landed | Name the outcome |
| Generic or domain? | "tree" is a structure; "album" is the domain thing that nests | Domain word for the domain thing |

Two checks that testing showed get skipped every time:

- **Look one layer down for a word the codebase already has.** A pure function often already returns this exact shape (`describe_folder -> Descriptor`). Adopt it **upward** — removing a vocabulary layer instead of adding one. Don't rename the good name away; unaided reviewers reliably attack it instead.
- **Check provenance.** "It's established project vocabulary" is circular when you wrote the docs it's established in.

**Stop over-reach:** change the word where it names a **code identifier**; keep it where it's **plain English describing behavior**. That's how "accreting, never a mirror" and a real `FolderTree` survive a purge of those words as entity names. Never blanket find/replace.

## Comments: contradictions first

1. **Contradicts its own line** — says "copied", the line aliases.
2. **Contradicts elsewhere in the file** — reviewers miss this one. For every comment claiming how the code is used or extended, go find that mechanism and check. "Tests replace a stage in place" is false once a `stages=` parameter exists to pass one instead — and it recommends the pattern that parameter replaced.
3. **Unreadable without the plan** — `(see plan §4.2)`, "Phase 1 writes…".
4. **Missing on a load-bearing decision** — record what was *rejected* and why, so the obvious cleanup can't reintroduce the bug.

## A mismatched comment is a bug report — finish the job

Don't stop at rewording. The comment is evidence someone reasoned about this line; that the reasoning no longer fits is cause to suspect the **code**.

**Run the comparison; don't reason about it.** For a suspect line inside a loop or branch, the experiment is fixed:

1. Trigger the condition the comment claims to handle (the crash, the empty input, the repeat call) with the effect at **index 0** — the first iteration.
2. Trigger the same condition at a **later index**.
3. Diff the two outcomes.

Different outcomes mean the placement is the bug. Run this before proposing any wording.

**Red flags — you tested the wrong dimension, go back to step 1:**

- "It's an alias, not a copy" — that's the *mechanism*, not the finding. The finding is whether the placement changes behavior.
- "No live bug today."
- "Harmless because every stage currently uses `.extend()`."
- "Could a future change break this?" — asks about hypothetical code instead of the asymmetry already present.

**This is in scope.** "That's a simplification question, not a naming one" is the rationalization to refuse. A bug found through a mismatched comment is this audit's highest-value output. Once measured: fix it, then add a regression test parametrized over the dimension that was wrong.

## Working order

Through the approval gate per [AGENTS.md](../../../AGENTS.md) — one theme at a time: audit → report findings and let the owner choose → apply the chosen renames file by file with a preamble each (or as find/replace pairs under the typing opt-in) → gates green → owner commits code → sync spec, slice index, current slice plan, roadmap. Leave closed slice plans alone, noting where a sample now disagrees with git history.
