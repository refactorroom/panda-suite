# Focused mutation

Use a small experiment to answer a specific question about an assertion.
For a read-only assessment, describe the plausible fault, exposing input,
expected result and missing assertion. Mark detection unverified and stop
before changing files or running mutations.

## Establish a fair comparison

1. Select a contract rule and predict the observable difference. For example,
   if cancellation must prevent delivery, removing a guard could enqueue a job
   despite an unchanged response. Inspect the queue after work completes.
2. Check authorization, script origin, dependencies, writes, network, credentials
   and exported data. Use disposable isolated copies with synthetic inputs.
   A temporary directory alone cannot restrict a command. If the required
   containment is unavailable, leave the experiment unrun.
3. Run the unchanged implementation with the intended tests. Record the
   revision, command, runtime, filters, test IDs and results. Repeat to check
   stability. Investigate a failing or intermittent baseline before attributing
   failures. Confirm required assertions ran and dependencies did not fall back.
4. Start each variant from the same original. Change one behavior and inspect
   the difference. Confirm the runner loaded that copy via its resolved path
   and content or a direct observation. Avoid stale builds and shared caches.
   Rerun the identical selection with matching inputs, seed and environment.
   Check that the altered path was reached and compare the actual outcomes.

## Interpret the result

Keep the native result and diagnostics. Record your conclusion separately.

| Observation | Conclusion and next check |
| --- | --- |
| The predicted assertion fails only on the changed behavior | Detected. Cite the failing test and expected and actual values. |
| The same tests pass | Survived. Check path reachability, distinguishing inputs and whether an assertion observes the difference. |
| Both expressions agree for every allowed input | Equivalent under the stated contract. Explain why. No distinguishing test is required. Passing examples alone cannot establish equivalence. |
| The edit cannot build or changes an unrelated rule | Invalid mutation. Correct or discard it and record the reason. |
| Collection fails or the selection is empty | No detection evidence. Restore the baseline and rerun both selections. |
| Timeout, unstable result or unavailable tooling | Report the specific limitation. Preserve timings, repeats or errors. Leave detection inconclusive. |

For a meaningful survivor, propose the smallest missing assertion. Add it only
within scope. Verify the revised suite passes on the original and fails for
the predicted reason on the variant. Keep equivalent controls passing. Preserve
original files and clean up only disposable artifacts created for the run.
Report which faults were exercised and which remain untested. For Invaris
campaigns preserve the native verdicts, scope and evidence.
