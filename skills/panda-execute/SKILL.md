---
name: panda-execute
description: Implement an approved engineering plan or explicitly requested scoped changes, preserving task dependencies, existing conventions, acceptance criteria, and honest verification status.
---

# Panda Execute

Under active PANDA-ADLC-001 read [execution gates](references/failure-recovery.md)
before acting. Coordinate final review with panda-craft in full delivery.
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

## Execution loop

1. Recheck the next unblocked task and source. For each acceptance rule,
   identify the trigger, expected observable effect and a check that would
   expose a plausible violation. Derive expectations from the contract.
   Reuse plan entries or keep a small change inline.
2. Make the smallest coherent change. Preserve conventions, compatibility,
   validation, errors and business rules. Keep protected tests intact.
   Add discriminating regression tests where useful. Verify an already
   correct implementation without needless rewrites.
3. Run repository checks. Record revision or working diff, commands, selected
   tests, exit status and observations. Inspect assertions, skips, mocks and
   fallbacks. Empty selections and bypassed paths prove no acceptance rule.
   Exercise uncovered boundaries safely. For concurrent deduplication,
   overlap requests and check both returned values and side-effect counts.
4. Record each required check as passed, failed or unverified with evidence.
   Recover as below and continue tasks whose dependencies are satisfied.
5. After the last edit and verification, review the full change as required below.

## Failure recovery

For failed, incomplete or stale evidence, consult [failure recovery](references/failure-recovery.md).
Even without it, establish what ran and where it first diverged. Compare a
focused reproduction with a safe baseline. Distinguish product defects, faulty
tests, unavailable dependencies and pre-existing failures. Keep uncertain
causes explicit. Use `panda-debugger` if helpful and available.

Inspect partial effects and establish replay safety and authorization before
retrying. Never weaken guards, discard failures or retry until green. Correct
in-scope defects. After any relevant edit, including review fixes, invalidate
affected results and approval. Rerun the original failure and affected checks
on the delivered state, then obtain a current whole-change verdict. Use an
authorized equivalent check if needed. State what narrower evidence leaves
open and the smallest next check or decision needed to unblock it.

If evidence contradicts the plan, stop affected work and explain the contradiction
and revised approach. Obtain a decision when the revision materially changes
scope, requirements, or risk; continue already authorized independent work.
An explicit user decision that changes scope is that decision: update the saved
plan before proceeding. Propagate it through the goal, task list and dependencies,
file map, review focus, acceptance criteria, commands, deployment checks, and
handoff. Remove descoped work and checks or mark it clearly excluded; do not
leave stale acceptance items or execute them. Record the decision briefly, then
continue with remaining authorized tasks. If the user's wording does not settle
the scope, pause only the affected work and ask.
Destructive actions, production changes, deployment, publishing, and external side
effects require authorization covering those actions. Local implementation alone
does not authorize them.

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
