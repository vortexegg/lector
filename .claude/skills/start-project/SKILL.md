---
name: start-project
description: >-
  Turn a new project idea into the pinned artifacts the phased, sliced workflow
  runs on: a README that says what the project is and why, a phased roadmap of
  intent with pinned design spikes, and a filled-in AGENTS.md and permission
  config. Use once, right after bootstrapping the workflow kit into a new
  directory, when the user says "start the project", "let's kick this off",
  "set up the roadmap", or types "/start-project". Also use it once after
  `bootstrap.sh --replace` has installed the workflow into a project already
  underway, to adopt that project into it. Hands off to `start-phase` or
  `continue-slice`.
---

# Start Project

The workflow runs on a chain of documents: **README** (what and why) →
**roadmap** (each phase's intent) → **phase spec** + **slice index**
(`start-phase`) → **slice plan** (`continue-slice`) → code, through the owner's
per-file approval. This skill writes the first two links and fills in the
conventions every later session reads. It runs exactly once per project.

It writes **no application code**. Scaffolding the code (tooling, test
harness, the gates going green for the first time) is the first phase's first
slice, built through the approval gate like any other.

## Step 0 — Check the model and the starting state

- This is design-and-author work with no verification loop: the **planning
  model**'s role. If a lighter model is loaded, ask the owner to switch.
- Confirm the kit was bootstrapped: `AGENTS.md` exists and still carries
  `<!-- FILL` markers. If it doesn't, the project is already set up: stop and
  use `start-phase` or `continue-slice`.
- **Decide which path this is, and say so:** a **new project** (no application
  code: follow Steps 1–7 as written) or **adopting a project already underway**
  (application code, commits or earlier planning docs exist: follow Steps 1–7
  with the adjustments in *Adopting a project already underway* below).
- If the directory isn't a git repository yet, ask before running `git init`.

## Step 1 — Understand the idea

Use `superpowers:brainstorming`, one question at a time. Cover:

- **What it is**, in one sentence, and the faces it has (a backend? a UI? an
  API for something downstream?).
- **Origin:** the habit, pain or workflow it grows out of. The best design
  signal usually lives here.
- **Why not an existing tool:** name two or three and what each gets wrong.
  This becomes the README's argument and, often, a design principle.
- **Guiding principles:** statements a design choice can be checked against
  ("the tool proposes; the user disposes"). Aim for three to six.
- **Real data:** what real artifacts exist to ground the design (an export, a
  corpus, logs)? Ask the owner to put them in `data/` (gitignored). Inspect them
  now; let evidence shape the model rather than assumptions. Record what's
  sensitive.
- **The owner's goals beyond the product**: which languages or frameworks
  they want fluency in (this fills AGENTS.md's fluency goal, or removes it).

Critique as you go: the owner expects challenges, not agreement.

## Step 2 — Choose the stack, with research

Propose 2–3 stack options with a recommendation. Do a research pass first
(context7, the web, current release notes): default to the **latest stable**
versions and check that the pieces fit together today, not as of training data.
Weigh the options against the *whole* idea, including phases far off, not just
the first. Record rejected options and why; they go in the roadmap's
cross-cutting notes.

## Step 3 — Draft the roadmap

Fill `docs/roadmap.md` (the template shows the shape). Each phase entry carries
**intent, not plans**: goals, the work in outline, why it comes where it does,
pinned open questions, and explicitly **pinned design spikes** (questions to
settle during that phase's `start-phase`, not now).

- **Phase 1 is a thin, real, end-to-end core**: the smallest thing that
  touches real data and proves the model, plus a minimal way to see the result.
- **Order by dependency and risk.** Build a read path before the write path
  that depends on it; put risky or foundational decisions early enough to be
  validated by the next phase rather than designed simultaneously with it.
- **Name phases for what they deliver** ("Browsing at scale", "Curation I"),
  and refer to them by name in prose so a renumbering doesn't rot references.
- **Cross-cutting threads** (security review, settings, packaging) get their
  own entries with a note on which phases feed them.
- Record decisions made during Steps 1–2 under "Cross-cutting notes / things
  learned".

Present the roadmap section by section for approval.

## Step 4 — Write the README

Fill the README's *About* (what it is, origin, why not an existing tool,
guiding principle, stack, a link to the roadmap). Leave *Development* as the
template's placeholder; the first slice fills it once there is something to
run.

## Step 5 — Fill in the conventions and the gate

Resolve every `<!-- FILL: … -->` marker in `AGENTS.md`:

- **Project at a glance:** what it is, stack, fluency goal, the **gate
  commands**, the **gated paths**, and the **owner-only operations**.
- **Model mapping** for each harness the owner uses.
- **Design principles** from Step 1. Delete the UI-only principle for a
  project with no UI.

Then make the two permission files match the gated paths and gates:

- `.claude/settings.json`: an `Edit(<path>/**)` or `Edit(<file>)` rule under
  `ask` for every gated path; `Bash(<gate command> *)` under `allow` for each
  gate. Leave `deny` (`git push`, `git merge`) and the doc `allow` rules as
  they are. `Edit` rules cover every file-editing tool, so no `Write(...)`
  rules are needed (Claude Code accepts them but never checks them).
- `opencode.json`: the same paths under `permission.edit` as `"ask"`, the
  gates under `permission.bash` as `"allow"`. **The last matching rule wins**
  in OpenCode, so catch-alls (`"*"`) come first and specific rules after.
- Replace the placeholder model in `opencode.json`, or remove the key.
- Add the owner-only operations to both files' `deny` lists where they're a
  recognizable command (for example `alembic upgrade *`).

Validate both files as JSON (`python3 -m json.tool < file`) and confirm no
placeholder remains: `grep -rn -e '{{' -e '<!-- FILL' --exclude-dir=.git --exclude-dir=templates .`
should print nothing. Then delete AGENTS.md's explanatory header comment.

## Step 6 — Commit to `main`

Split per AGENTS.md's commit ownership. The docs (README, roadmap, AGENTS.md,
skills, templates) are the agent's: run `git status`, then commit them on
`main` with a one-line message. The two permission files are config that gates
the agent itself: their edits already went through the approval prompt, and the
owner commits them, with a proposed one-line message.

## Step 7 — Hand off to the first phase

Invoke `start-phase` for the first phase. Its first slice should be the
**skeleton**: project tooling, the test harness, one trivial test per gate,
the README's *Development* section, and the gates green, built through the
approval gate so the owner reviews the foundation like everything after it.

## Adopting a project already underway

The same steps, but the evidence comes from the repo before the interview, and
the result describes where the project actually stands. `bootstrap.sh --replace`
has already swapped in the workflow files; git holds everything it replaced.

- **Before Step 1, read what exists:** the kept README, roadmap and design
  notes; any earlier plans or specs, wherever they live; the previous
  `AGENTS.md` and skills from git (`git show HEAD:AGENTS.md`, and
  `git diff HEAD --stat` for what the bootstrap replaced); `git log`; the
  package manifests and test setup; and the code's shape. Earlier workflow
  files are *evidence of intent*, not rules to carry over. The owner has
  chosen to replace them, so don't merge their text back in.
- **Step 1** confirms and fills gaps rather than interviewing from zero: state
  what the repo says the project is, and ask only what it can't answer.
- **Step 2** records the stack in use. Challenge it only where the owner asks
  or a concrete problem shows up (an outdated major version, say); don't
  reopen settled choices for their own sake.
- **Step 3** writes the roadmap with the work already done as **completed or
  in-progress phases**, described from git history and existing docs, then
  the future phases as intent. If an existing roadmap was kept, rework it into
  the template's shape rather than starting over.
- **Earlier planning docs** move under `docs/superpowers/specs/` and
  `docs/superpowers/plans/` if they're worth keeping as the record of past
  phases (use `git mv`, so history follows). Anything not worth keeping is
  deleted with the owner's agreement. Report stale skills that
  `bootstrap.sh` listed as not coming from the kit, and delete them once the
  owner confirms.
- **Step 5** reads the gate commands from what the project actually runs (its
  test and lint setup), and the gated paths from its real layout. Run the
  gates once, so AGENTS.md records commands that work, and note the current
  pass count.
- **Step 7** hands off according to where the project stands. For work in the
  middle of a phase that has no spec, write a short retroactive spec and slice
  index through `start-phase` (describing what exists and what's left, with
  exit criteria) before any new slice is planned. `continue-slice` never plans
  against a phase with no spec. If the current phase has just finished, go
  straight to `start-phase` for the next one. **No skeleton slice**: the
  project already runs.

## What good looks like

`main` holds a README that says what the project is and why, a roadmap whose
first phase is a thin real core and whose later phases carry pinned spikes
rather than premature decisions, an AGENTS.md with no `FILL` left, and
permission files that gate exactly the paths AGENTS.md names. No application
code exists yet (for a new project), or the existing code is untouched and
the documents now describe where it actually stands (for an adopted one).
