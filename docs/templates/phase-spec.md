# Lector Phase <N> — <Name>

Status: design agreed <date> (brainstormed through `start-phase`); slice index to follow.

Companion documents: [roadmap](../../roadmap.md), earlier phase specs this one builds on (say what each contributes), [AGENTS.md](../../../AGENTS.md).

## 1. Purpose and scope

<What this phase builds end to end, and what it inherits rather than rebuilds. In-scope bullets, each traceable to the roadmap entry or the brainstorm's answers.>

## 2. Guiding principles

<The project principles this phase leans on hardest, plus any phase-specific ones.>

## 3. Context: what shaped the design

<Spikes run and their answers; research done and what was adopted or rejected, and why; real-data findings.>

## 4. Data model and contracts

### 4.1 Tables / types / API shape, and the migration

<Exactly what is added, which parts are stubs for later phases, and which slice introduces each.>

### 4.2 Invariants

<Including ones earlier phases established that this phase could plausibly violate.>

### 4.3 Ownership and the safety boundary

<Who may write what; how destructive operations are contained; how real data is protected.>

## 5. Behaviour, surfaces and interaction with what exists

<Subsections as the phase needs. Mark every look-and-feel question that an interactive design session will settle.>

## 6. Testing

<What gets unit tests, what gets real-data acceptance tests (gated so they skip when data is absent), what gets a headed browser, what gets a scale timing.>

## 7. Explicitly deferred, by name — and decided against

<Each item → the named phase or roadmap thread that owns it. Decided-against items say why.>

## 8. Exit criteria

<Numbered, concrete, checkable against real data and the running system. The phase-close walk runs these one by one.>

## 9. Open questions deferred to their slices

<Implementation-only questions, each naming the slice that will settle it.>
