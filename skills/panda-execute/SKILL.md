---
name: panda-execute
description: Implement an approved engineering plan or explicitly requested scoped changes, preserving task dependencies, existing conventions, acceptance criteria, and honest verification status.
---

# Panda Execute

Deliver authorized changes and evidence of their behavior. Use this for
implementation; planning-only, investigation-only, and review requests do not
authorize it. No master skill is required. Before reporting any implementation
complete, run the mandatory final review below, including for a one-line fix
handed off by `panda-debugger` without a saved plan.

## Before changing files

Read the plan, acceptance criteria, project instructions, current source, tests,
and working-tree state. Preserve existing user edits. A clear request to implement
or fix counts as authorization for relevant reversible changes; do not ask again.
For a clear small change without a plan file, state a compact task sequence and
proceed. Ask when missing requirements materially change correctness or scope.

## Executing a saved plan

A saved plan is the contract. Implement every task in order with the files,
names, signatures, tests, and values it states; do not rename, merge, or redesign
silently. Track progress in the plan file itself: check off a task's boxes only
after its checks pass, so a later session can resume. On resume, re-run the
checks of tasks already marked done, then continue from the first unchecked
task. Record any necessary deviation under a "Deviations" heading in the plan
with its reason, following the contradiction rule below. Keep going until every
task is verified or a precise blocker remains; do not pause between tasks to ask
whether to continue.

## Execution mode for all changes

Honor the chosen mode. Default to native and mention subagent-driven execution
only when available. The mode determines who implements the work.

- **Native:** implement each task in this session. Delegate the final review
  when available, even for a single change.
- **Subagent-driven:** when delegation is available, follow
  [subagent execution](references/subagent-execution.md). Otherwise disclose the
  limitation and use native unless the user requires delegation.

## Execution loop

1. Select the next unblocked task in dependency order. Name its objective and
   acceptance criteria. Re-check current implementation before editing.
2. Make the smallest coherent change following existing conventions. Preserve
   required compatibility, validation, error handling, and business rules. Avoid
   unrelated refactoring. Add or update tests when they meaningfully detect the
   changed behavior or regression.
3. Run the task's relevant checks using the actual repository commands. Inspect
   output and exit status. Check supplied tests against each acceptance rule;
   exercise uncovered input boundaries before calling the task verified.
   Derive expected outcomes from the contract, independently of the implementation
   and test names. If a required behavior is missing from the suite, run a focused
   discriminating check; keep supplied tests intact when their modification is
   outside scope. Report a green suite separately from acceptance completeness.
   On failure, establish what executed, the failing state,
   and its cause before changing code. If helpful and available, use the existing
   `panda-debugger` instructions; its absence does not block ordinary diagnosis.
4. Compare results with acceptance criteria. Record **implemented**, **verified**,
   **partially verified**, **blocked**, or **not started** and continue with work
   whose dependencies are satisfied. Preserve actual commands and failure details.
5. After the last task, run the mandatory final review before delivery.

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
   and scope. Wait for its verdict. Passing tests, self-review and task reviews
   cannot replace this step.
2. Resolve material findings in scope, rerun affected checks and have the
   independent reviewer check the updated change. Disclose unresolved blockers.
   If delegation fails, retry when feasible. If a required verdict is still
   missing, mark final review **incomplete** and do not claim completion.
3. If delegation is unavailable or prohibited, review the entire change yourself
   and report **self-review only** with the specific reason. Honor any explicit
   requirement for independent review by marking it blocked.

## Delivery report

Include the final review status, reviewer role or identifier, scope, verdict and
any follow-up. Claim independent review only after receiving the review result.

State what changed and why, acceptance status, executed checks and actual results,
unrun checks with reasons, incomplete tasks, and material risks. Never call a test
passed before it finishes successfully. Missing tools support a precise limitation,
not an invented result. Pass current paths, decisions, evidence, remaining work,
and authorization into any requested review or documentation activity.

## Git handoff

When authorized work reaches commit messages or Git operations, load available
`panda-git` guidance for classification and repository safety. Instruction loading
is not a separate-agent invocation. If unavailable, report that limit and apply
repository conventions and ordinary Git safety directly; no mandatory dependency
is introduced. Preserve existing authorization: implementation alone does not
authorize commits, pushes, or published-history rewrites.

## Success discipline

Appamāda: Under pressure, recheck remaining acceptance criteria and the completeness of deliverables.
