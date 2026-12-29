## Execution loop

Check source and scope. Map each acceptance rule to an observable effect
and a test that would expose a plausible violation. Derive expectations
from the contract. Preserve compatibility, validation and protected tests.

For fixes, features and refactors link four observations by evidence pointers.

1. On the real surface show the defect, missing capability or invariant
   (success and failure). Record revision, artifact, inputs, preconditions,
   fixture digest, environment, expected and actual output, status and state.
2. Trace the cause, gap or structural cost to source with runtime evidence.
3. Tie the smallest authorized diff to the trace and identify the new build.
4. Rebuild equivalent clean state. Replay identical inputs and expectations
   on that revision and artifact. Capture results and regressions. For
   refactors prove the structural cost gone with behavior preserved.

Inspect discovery, skips, assertions, fallbacks and dependencies. Compile,
lint or mocks alone cannot pass. Overlap concurrent retries and check
responses and side-effect counts. Record commands and results. Return each
result (pass, fail or unverified) and the full change for independent review.

## Failure recovery

Follow [recovery](failure-recovery.md) for failed, incomplete or stale checks.
Preserve original results. Locate the first divergence against a safe
control. Separate defects, bad tests, setup and prior failures. Flag
environment differences and rebaseline changed premises. Inconclusive
proof blocks completion. Check partial effects, replay safety and permissions.
Return gaps and blockers. Edits invalidate affected checks and review.
No automatic retry, delegation or resumption.
