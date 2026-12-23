---
name: panda-execute
description: Implement an approved engineering plan or explicitly requested scoped changes, preserving task dependencies, existing conventions, acceptance criteria, and honest verification status. Gate writes.
metadata:
  invocation_mode: hybrid
  profile: core
  token_budget: "1900"
  capabilities: execute
---

# Panda Execute

Under active PANDA-ADLC-001 read [execution gates](references/failure-recovery.md)
before acting. Use panda-craft only if explicitly selected. Block an active gate requiring absent authority.
These gates constrain the authorization and recovery defaults below.

Implement authorized changes and verify their behavior. Planning, investigation
and review alone grant no edit authority. Mandatory final review applies even
to a one-line Debugger handoff without a plan.

## Before changing files

Read the plan, acceptance criteria, project instructions, current source, tests,
and working-tree state. Preserve existing user edits. A clear request to implement
or fix counts as authorization for relevant reversible changes; do not ask again.
For a clear small change without a plan file, state a compact task sequence and
proceed. Ask when missing requirements materially change correctness or scope.

## Executing a saved plan

Follow the plan in dependency order, preserving its files, names, signatures,
tests and values. Check off tasks in the plan only after all required checks
pass. On resume or contract change, rerun completed tasks' required checks
against the current contract. Reopen failures, unsupported completions and
affected dependents. Preserve prior results and record deviations with reasons
under "Deviations". Revalidate the producer and its consumers before relying
on them. Continue independent authorized work without pausing for permission.

## Execution mode for all changes

Honor the chosen mode. Default to native. Offer delegation only when available.

- **Native:** implement each task in this session. Delegate the final review
  when available, even for a single change.
- **Subagent-driven:** when delegation and instructions are available, follow
  [subagent execution](references/subagent-execution.md). Otherwise disclose the
  limitation and use native unless the user requires delegation.

For each task follow the verification loop and failure rules in [verification](references/verification.md).

## Mandatory final review

The agent handling the full fix request owns final review, even when called by
another agent or via Debugger. In native mode you both implement and coordinate
the fix. Spawn the reviewer yourself before returning to the caller. Only a
worker explicitly assigned a single implementation or review step by an Execute
coordinator returns that step's results without starting another review.

1. When the host supports and permits delegation, **spawn a fresh, read-only
   reviewer** after the last edit and verification. Use a different agent from
   every implementer and per-task reviewer. Give it the requested behavior,
   constraints, acceptance criteria, full scoped diff (or before/after files),
   and test evidence. Ask it to check correctness, regressions, missing tests
   and scope. Ask how checks could pass despite a violated rule.
   Wait for its verdict. Passing tests, self-review and task reviews
   cannot replace this step.
2. Resolve material findings in scope, rerun affected checks and have the
   independent reviewer reassess the entire updated change. Disclose unresolved blockers.
   If delegation fails, retry when feasible. If a required verdict is still
   missing, mark final review **incomplete** and do not claim completion.
3. If delegation is unavailable or prohibited, review the entire change yourself
   and report **self-review only** with the specific reason. Honor any explicit
   requirement for independent review by marking it blocked.

## Delivery report

Report implementation, verification and final review separately.

- Identify changes, reasons, blocked or unstarted tasks and material risks.
- List acceptance results, commands, failures, unrun checks and reasons.
  Any unresolved required failure means **failed**. Otherwise use
  **unverified** for no demonstrated pass, **partially verified** for mixed
  passes and gaps, and **verified** only when all required checks passed
  on the delivered state. Separate resolved failures and unrelated baseline issues.
- Record reviewer identity, scope, revision, verdict and disposition. Claim
  independent review only on receipt. Passing checks cannot supply a missing
  verdict and approval cannot replace missing checks.

Carry paths, decisions, evidence, remaining work and authorization into
requested handoffs.

## Git handoff

When authorized work reaches commit messages or Git operations, load available
`panda-git` guidance for classification and repository safety. Instruction loading
is not a separate-agent invocation. If unavailable, report that limit and apply
repository conventions and ordinary Git safety directly; no mandatory dependency
is introduced. Preserve existing authorization: implementation alone does not
authorize commits, pushes, or published-history rewrites.

## Success discipline

Appamāda: Under pressure, recheck remaining acceptance criteria and the completeness of deliverables.

On any failure or stale result read [recovery](references/failure-recovery.md).

Finish with a hygiene pass on introduced changes only. Check unused imports, variables, unreachable branches, orphan helpers, scaffolding, echo comments and redundant wrappers. Protect exports, denial checks and unrelated edits. Report only in read-only mode. Reverify after authorized edits.

Before permitted delegation validate the [worker brief](references/worker-contract.md). Never expand authority or delegate recursively.

For contested trade-offs apply [P1–P8](references/principles.md).

If a glossary exists flag touched naming drift by context using [term checks](references/glossary.md).

For public contracts, persistence, dependencies or cross-boundary shifts, link or propose an [ADR](references/adr.md). Skip trivial edits.

For graph work follow [ready batches](references/plan-graph.md). Never merge before shared verification.

On fresh-session recovery use [checkpoint checks](references/resume.md). Never inherit commands or authority.

For requested [issue sync](references/issue-sync.md) default to read-only comparison.
