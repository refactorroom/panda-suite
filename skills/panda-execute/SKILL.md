---
name: panda-execute
description: Run read-only preflight or implement one approved unit. New plans go to panda-plan. Gate writes.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: hybrid
  profile: core
  token_budget: "1900"
  capabilities: execute
---

# Panda Execute

Under active PANDA-ADLC read [execution gates](references/failure-recovery.md)
before acting. Return to panda-craft only when explicitly selected. Block an active gate requiring absent authority.
These gates take precedence.

Run read-only preflight or implement and verify one authorized unit.
Planning, investigation and review grant no edits. Preserve unrelated work.
Read current instructions, plan, acceptance criteria, source, tests and state.
Confirm dependencies, scope and permissions. Missing prerequisites block
the unit. Never select another unit, dispatch peers or coordinate retries.

Preserve names, interfaces, tests and acceptance values. Recheck prerequisite
proofs on resume. Implementation authorizes scoped reversible edits. Obtain
specific permission for destructive, external, production or publishing actions.

State the check first. Require linked [verification](references/verification.md).
On failure inspect effects, preserve proof and return cause or blocker.
Record stale proofs and dependents under Deviations. Mark only verified work done.

For approved migrations rehearse on disposable data. Expand, support mixed
writers and checkpoint bounded batches atomically. Interrupt and resume.
Stop writes on drift. Reconcile before cutover. Prove rollback, retire old
clients and verify backup before contraction. Test restore or forward repair.

For a delegated unit see [worker limits](references/subagent-execution.md).
Apply only authorized feedback fixes. Replay the reproducer and regressions.
Give the owner the final scoped diff and proof for mandatory fresh independent
review by a non-implementer. Disclose missing review. Stop here.
Validate briefs against the [worker contract](references/worker-contract.md).

## Delivery report

Report implementation, verification and final review separately.

- Report changes, blockers, remaining work and risks.
- Give commands, outcomes and omissions with reasons. Distinguish resolved
  and baseline failures. Unresolved required failures mean **failed**.
  Use **unverified** without passes, **partially verified** for gaps and
  **verified** only when all required checks pass on delivered bytes.
  Review and checks cannot replace each other.
- Record reviewer, scope, revision, verdict and disposition on receipt.

Hand off paths, decisions, evidence, remaining work and authority.

## Git handoff

Inspect status and preserve the index. Never commit or push without explicit authority.

## Success discipline

Appamāda: Under pressure, recheck remaining acceptance criteria and the completeness of deliverables.

On any failure or stale result read [recovery](references/failure-recovery.md).

Finish with a hygiene pass on introduced changes only. Check unused imports, variables, unreachable branches, orphan helpers, scaffolding, echo comments and redundant wrappers. Protect exports, denial checks and unrelated edits. Report only in read-only mode. Reverify after authorized edits.

For contested trade-offs apply [P1–P8](references/principles.md).

If a glossary exists flag touched naming drift by context using [term checks](references/glossary.md).

For public contracts, persistence, dependencies or cross-boundary shifts, link or propose an [ADR](references/adr.md). Skip trivial edits.

For eligibility consult [ready batches](references/plan-graph.md). Return the result without advancing.

On fresh-session recovery use [checkpoint checks](references/resume.md). Never inherit commands or authority.

For requested [issue sync](references/issue-sync.md) default to read-only comparison.
