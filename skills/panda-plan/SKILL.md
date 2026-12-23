---
name: panda-plan
description: Create engineering implementation plans from requirements and existing source when the user needs ordered tasks, dependencies, acceptance criteria, risks, and verification before execution; review and archive completed or explicitly superseded saved plans when asked to process them. Gate writes.
metadata:
  invocation_mode: hybrid
  profile: core
  token_budget: "1900"
  capabilities: plan
---

# Panda Plan

For active PANDA-ADLC-001 read [gate rules](references/execution-handoff.md)
before planning. For review or archival see [processed plans](references/processed-plans.md).
Answer simple explanations directly. Assess readiness on read-only review without saving or executing.
Archive only verified or explicitly superseded plans.

## Automatic planning support

For new plans and substantive revisions, automatically load and apply
`panda-brainstorm` and `panda-impact`. Add `panda-debugger`
only for defects, regressions or unexplained behavior. Bypass composition
for review or archival alone. Plan coordinates directly. Load Craft only on explicit invocation.

Read each once via host discovery. Respect namespaces and user exclusions.
Disclose unavailable skills and do their checks directly. Scale analysis to
risk and complexity. Reuse active coordination and source-checked evidence.
Plan owns one handoff. No recursion, nested menus, automatic delegation or
source/test edits.

## Inputs and workflow

A spec is optional. Without source, flag unknowns and provisional paths.

For new or revised plans apply all six evidence, dependency and verification steps in [planning](references/planning.md).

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

Before decomposition test the premise against smaller existing options. Preserve explicit requirements. For consequential scope distinguish Must-Have (Now), Deferrable and Out-of-Scope.

For contested trade-offs apply [P1–P8](references/principles.md).

Before asking, inspect available conventions, callers, types, schemas, ADRs, configs, fixtures, tests and decisions. Cite facts as path:line. Separate policy unknowns and missing evidence. Never ask what the project answers.

If a glossary exists flag touched naming drift by context using [term checks](references/glossary.md).

For public contracts, persistence, dependencies or cross-boundary shifts, link or propose an [ADR](references/adr.md). Skip trivial edits.

New executable plans require the [task graph](references/plan-graph.md) alongside checkboxes.

For requested [issue sync](references/issue-sync.md) default to read-only comparison.
