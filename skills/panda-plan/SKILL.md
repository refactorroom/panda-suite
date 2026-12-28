---
name: panda-plan
description: Create plans with ordered tasks, dependencies and verification gates. Review or archive plans on request. Implementation belongs to panda-execute. Gate writes.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: hybrid
  profile: core
  token_budget: "1900"
  capabilities: plan
---

# Panda Plan

For active PANDA-ADLC read [gate rules](references/execution-handoff.md)
before planning. For review or archival see [processed plans](references/processed-plans.md).
Answer simple explanations directly. Assess readiness on read-only review without saving or executing.
Archive only verified or explicitly superseded plans.

## Local checks

Compare alternatives and assumptions. Trace affected consumers, rollout and
compatibility. For defects reproduce the symptom and trace its cause or mark
it unresolved. State missing evidence. No peer loads, dispatch or delegation.
For explicitly selected Craft return the plan to that owner once.

## Inputs and workflow

Spec optional. Without source flag unknowns and provisional paths.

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

Revise in place when authorized. Preserve settled choices, IDs, exclusions and unaffected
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
Otherwise omit release gates. Optional owners include panda-release for
requested evidence assessment, panda-execute for implementation and checks,
and panda-test for separate test work.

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

Return one [execution handoff](references/execution-handoff.md). Stop at the plan.
Before decomposition test the premise against smaller existing options. Preserve explicit requirements. For consequential scope distinguish Must-Have (Now), Deferrable and Out-of-Scope.

For contested trade-offs apply [P1–P8](references/principles.md).

Before asking check conventions, callers, types, schemas, ADRs, configs, fixtures, tests and decisions. Cite path:line. Separate policy gaps from missing evidence. Ask only unresolved questions.

For terms follow [context checks](references/glossary.md).
For settled trade-offs follow [ADR checks](references/adr.md).
Analysis or denial means inline drafts pending persistence. Require acceptance
and separate write authority for each record. Preview with
`python3 scripts/domain_memory.py ROOT` on JSON stdin. For approved writes
add `--accepted --write PREIMAGE`. Reconcile partial effects before retry.

New executable plans require the [task graph](references/plan-graph.md) alongside checkboxes.

For requested [issue sync](references/issue-sync.md) default to read-only comparison.
