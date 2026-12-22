---
name: panda-plan
description: Create engineering implementation plans from requirements and existing source when the user needs ordered tasks, dependencies, acceptance criteria, risks, and verification before execution; review and archive completed or explicitly superseded saved plans when asked to process them.
---

# Panda Plan

For active PANDA-ADLC-001 read [gate rules](references/execution-handoff.md)
before planning. For review or archival see [processed plans](references/processed-plans.md).
Answer simple explanations directly. Assess readiness on read-only review without saving or executing.
Archive only verified or explicitly superseded plans.

## Automatic planning support

For new plans and substantive revisions, automatically load and apply
`panda-craft`, `panda-brainstorm` and `panda-impact`. Add `panda-debugger`
only for defects, regressions or unexplained behavior. Bypass composition
for review or archival alone. Plan selects these specialists for Craft to coordinate.

Read each once via host discovery. Respect namespaces and user exclusions.
Disclose unavailable skills and do their checks directly. Scale analysis to
risk and complexity. Reuse active coordination and source-checked evidence.
Plan owns one handoff. No recursion, nested menus, automatic delegation or
source/test edits.

## Inputs and workflow

A spec is optional. Without source, flag unknowns and provisional paths.

1. **Requirements.** Capture intended behavior, non-goals, compatibility and
   mandatory acceptance conditions. Preserve requirement IDs or assign short IDs.
   Cite confirmed facts and label proposals, assumptions and open decisions.
   Resolve ambiguities that materially affect correctness or scope.
   Use Brainstorm to test whether the proposal solves the need and compare
   simpler options, including reuse.
   Preserve settled choices. For each material assumption name the first
   dependent task and a check that could overturn it.
2. **Current system.** Inspect relevant source, callers, assertions, config and
   project instructions. Cite paths. Reuse existing capabilities and prefer the
   smallest design that meets the need.
   For defects use Debugger before prescribing a repair. Trace expected versus
   actual behavior and attempt a safe reproduction when feasible. Cite causal
   evidence for CONFIRMED findings and derive a regression check. For LIKELY or
   UNKNOWN causes, try the smallest safe distinguishing check. If unresolved,
   plan a bounded investigation with expected observations, mark dependent
   repairs blocked and continue independent work.
3. **Contracts.** Identify affected interfaces, source of truth, ownership,
   invariants, dependencies and failure recovery. For public changes, specify
   compatibility checks, error semantics, versions and migrations. Include
   rollback and observability where warranted. Split independent subsystem plans
   while naming shared contracts and prerequisites.
   Use Impact to trace the proposed change through actual producers, consumers
   and stored data where relevant. Distinguish demonstrated effects from risks
   and uninspected boundaries. Map each material impact to a task and check
   or an explicit decision. Reconsider the approach if compatibility fails.
4. **Tasks.** Order by actual dependencies. Each task has an ID, action title,
   outcome, requirement IDs, files/components, prerequisites, acceptance and checks.
   State changed/preserved behavior and relevant exclusions. Specify each consumed
   and produced interface with exact names, signatures, required values and
   compatibility rules. Match existing interfaces to source. Label new ones as
   proposed. Group setup, tests and docs with the behavior they support.
5. **Verification.** For each critical behavior, name a plausible wrong
   implementation and the assertion that detects it. Give test level, inputs,
   expected outcomes, fixtures, dependencies and relevant regressions. Inspect
   existing assertions for gaps. Confirm commands from repo tooling and label
   proposed commands or unavailable environments. Use test-first sequencing when
   helpful. Checks stay planned until run.
6. **Reconcile.** Trace each requirement through task, acceptance, check and
   expected evidence or explicit gap. Use a matrix only for complex work.
   Distinguish omitted, null, empty and invalid inputs when outcomes differ.
   Verify each promised error is possible at its boundary. Map risks to checks,
   mitigations or decisions. Have Craft check coverage during composition.
   Revisit affected checks for new evidence. Report skills used and limits.

## Dependency checks

For branches, contradictions or revisions use [dependency checks](references/dependencies.md).
If unavailable, apply these rules inline. Separate hard prerequisites from
preferences. Match producer to consumer by type, version, units, nullability,
errors, authority and proof. Check shared writes before parallel work.
Flag duplicate IDs, absent producers, incompatible contracts and hard cycles.
Walk from available inputs. Simulate feasible outputs without checking boxes.
Propagate every remaining blocker to affected consumers. Clearing one leaves
others intact. Continue independent branches.

For authorized revisions update in place. Preserve settled choices, IDs, exclusions and unaffected
completion. Reopen only invalidated proof and dependent work. Retain results as
history under **Deviations**. Mark removed work excluded. Reconcile both ends,
checks, gates and handoff. On read-only review describe changes only.

## Output and completion

Save new Markdown plans at `.panda-suite/plans/YYYY-MM-DD-<topic>.md` with local
date and short lowercase hyphenated topic. Create directories as needed. Honor
explicit destinations. Never overwrite unrelated plans. For chat-only requests
or unavailable writes, respond in chat and explain any limitation.

When saving under `.panda-suite` in Git, follow [saving plans](references/saving-plans.md) to verify ignore coverage and preserve tracked files and the index.

Start with title, goal, scope, source/specification and constraints, carrying
project-wide constraints with exact required values. Map files and responsibilities, then ordered
tasks with Markdown checkboxes.
For substantial changes add a review focus: up to five likely implied but untested
inputs/failures, expected behavior, and the owning task's check; say when none
remain. Keep local changes to one short task with inline checks when practical.
Write decisions and expected evidence, not implementation transcripts.

For a defined release, deployment, migration or compatibility boundary, read
[release gate planning](references/release-gates.md) and define proportional gates.
Otherwise omit release gates. Planning defines what must be verified;
`panda-release`, when requested and available, assesses the actual revision and
its evidence. `panda-execute` owns implementation and check execution; `panda-test`
owns separately requested test work. These skills are optional, not dependencies.

Assess remaining in-scope work after step 6. If none remains, report completion
evidence or gaps and stop.

- **EXECUTION-READY** — all remaining work and required checks have a feasible
  sequence. Waiting on planned outputs is normal.
- **PARTIALLY READY** — some work can advance but a hard blocker prevents
  starting or accepting at least one task. Coding may start without access to
  a required integration check, but mocks cannot replace required evidence.
- **BLOCKED** — no remaining task can advance.

Name the first startable task, what can finish, blocked IDs and exact resume
conditions. Keep release-only checks pending separately. Readiness grants no
permission or release verdict. Check off tasks only with current acceptance
evidence. Link the saved plan. No commit is required.

Follow [execution handoff](references/execution-handoff.md). No mode menu when
blocked, chat-only, reviewing or told to skip execution. Honor pauses and existing authorization without
asking again. Planning alone permits no implementation.
