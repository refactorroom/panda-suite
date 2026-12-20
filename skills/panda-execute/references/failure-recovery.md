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
