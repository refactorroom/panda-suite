# Failure recovery

Use this when a check fails, a run is incomplete or earlier evidence may be stale.

## Establish the first divergence

Keep the failing command, selection, environment, expected and observed
results with the revision or working diff. Redact secrets. Check discovery,
filters, skipped assertions, loaded code and the dependency actually used.
Compare the smallest exposing input with a nearby control. When safe, run
the same check on an isolated prior revision under matching conditions.

| Observation | Next check |
| --- | --- |
| A reachable outcome violates the contract | Isolate the product change and add a regression check within scope. |
| An assertion disagrees with the contract | Verify the requirement independently. Correct a faulty test only with authority and retain the original failure. |
| Setup failed or a fallback ran | Restore the real prerequisite within scope or report the blocked path. A mock proves only its own behavior. |
| The baseline fails too | Compare causes and impact. Report unrelated failures separately. An existing failure of a required check still counts. |
| Results vary | Preserve each attempt and investigate timing, shared state and ordering. A later pass alone cannot resolve a failure. |

If the prediction fails, revise the explanation. Avoid speculative changes.

## Decide whether replay is safe

A timeout can follow a successful commit. Check durable records, checkpoints,
pending work and external effects through authorized reads. Determine what
completed, what is still running and whether retries reuse a protected identity.
Confirm that protection covers every effect. If state or authority is uncertain,
stop the write, name the missing evidence and continue independent work.
Obtain a decision before destructive repair or a material change of risk.

## Restore evidence

Keep old results as history. Mark affected plan tasks and downstream checks
open until revalidated. Rerun the original failure, neighboring control and
affected suites on the corrected state. Compare actual results with the
contract, including the number of side effects. A narrower substitute leaves
the untested portion open. Record unresolved failures even when other checks
pass. After fixes, submit the complete current change and evidence for the
mandatory review. Keep the prior verdict tied to its original revision.

## Active PANDA-ADLC-001 execution gates

For full delivery verify both scoped approvals through Gate 2 and an unblocked
slice before editing. Before any test or code edits require a current Data Shape
in 3–5 lines covering entities and IDs, ownership, invariants, boundary validation,
trusted logic, concurrency, retries and idempotency. Mark irrelevant dimensions.
Revisit dependent assumptions if it changes.

For bounded fixes and full behavior changes require panda-test RED evidence
before correcting. Run the smallest authorized fix to GREEN by rerunning the
same test and relevant regressions. Verify invariants and record actual results.
Setup failures never count. Never weaken tests. For behavior-preserving work
justify characterization coverage. Use panda-simplify or panda-refactor only
when useful, then reverify. Update multi-step audits before the next slice.

Unexpected failure requires panda-debugger. Reproduce, compare hypotheses
with observed evidence and establish the cause before correction. Check partial
effects before retry. Route ambiguous rules to panda-requirements, architectural
unknowns to panda-brainstorm, new dependencies to panda-impact and invalid plans
to panda-plan. A specification conflict stops affected implementation. Record
the contradiction and return to Phase 1 for a revised contract, renewed Gate 1,
reconciled plan and renewed Gate 2. Material plan changes alone reopen Gate 2.

Carry retry history and remaining limits per underlying obstacle through
handoffs and resumes. Honor the strictest applicable limit. Stop identical
deterministic attempts. If the same finding recurs, compare the failed
prediction with the new observation before another correction. When no
safe distinguishing check or budget remains, report the blocker, evidence
and resume condition. Do not replay an uncertain effect.

## Active PANDA-LOOP-001

Declare or revalidate Data Shape before edits. Capture expected and actual
behavior and a discriminating RED. Classify before retry. Debugger must trace
a product defect to a supported cause before the smallest authorized fix.
Verify GREEN and preserved invariants. A broken test needs independent
contract evidence and permission to repair it. Resolve environment and
dependency failures separately. Return a specification conflict to discovery,
a plan defect to planning and material architecture uncertainty to the owner.
Stop on missing authority or exhausted budget. Reconcile conflicting state,
gather missing evidence, repeat affected review after findings and limit
unknown causes to bounded investigation. Count relevant baseline failures.
