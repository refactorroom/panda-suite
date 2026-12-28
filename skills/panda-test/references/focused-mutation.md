# Focused mutation

For read-only work give the fault, exposing input, expected result and
assertion gap. Stop with detection unverified.

1. Predict one contract violation. If cancellation must prevent delivery,
   a missing guard could enqueue work despite an unchanged response.
   Inspect the queue after completion.
2. Check permission, script origin, dependencies, writes, network, credentials
   and exports. Isolate synthetic copies. A temporary folder alone provides
   no containment. Stop if isolation fails.
3. Repeat the baseline. Record revision, runtime, command, filters,
   test IDs and results. Require stable passes, real dependencies and executed
   assertions. Investigate failures first.
4. Start each variant fresh. Verify one change, loaded path and content,
   and reachability. Avoid shared caches and stale builds.
   Match tests, inputs, seed and environment.

Separate verdicts from native results and logs.

- Detected only if the predicted assertion fails on the variant alone.
  Cite test, expected and actual values.
- For survivors check reachability, inputs and assertions. Prove equivalence
  for all allowed inputs before excluding it. Passing examples cannot prove it.
- Explain and fix or discard broken builds and unrelated changes.
- After empty runs or collection errors restore and rerun both.
- Timeouts, flakes and missing tools are inconclusive. Preserve timing and errors.

Propose the smallest missing assertion. Only with approval add it and retest
both versions. Equivalent controls must pass. Keep originals, remove only
your fixtures, report tested and remaining faults and preserve Invaris scope,
verdicts and evidence.
