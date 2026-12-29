# Matched trials with a private v2 manifest

Use a separate reviewer store. Keep raw receipts, the case mapping, prompts,
grading criteria and the frozen public copy out of both performers' reach.
The repository examples are synthetic. A directory or digest alone cannot
authenticate evidence or isolate an agent.

1. Call `frozen_coverage(folder, pin)` with the independent T18 manifest
   digest. Preserve the 274 historic cases and 167 public controls in that
   copy. Choose new private case IDs and prompts. The identity and normalized
   text checks cover public prompts both with and without a leading selector.
2. Use `plan_pair` in `scripts/prepare-evaluation.py` with that coverage and
   the exact shared context. Pin the subject digest, mode, ordered test IDs
   and applicable Invaris IDs with the other conditions. An empty Invaris
   list is a predeclared inapplicability decision. Freeze one contrast per
   reviewer manifest. See `parameters` in `tests/test_exposure.py`.
3. Pass those pins and the same inputs to `prepare_pair`. Use two fresh
   opaque absolute paths outside the repository, one isolated session per
   arm and a trusted UTF-8 fixture. Only the task and fixture go to the
   performer. Record `workspace_inputs` at launch. Independently confirm
   the full visible context, load provenance, session and artifact digest.
   Keep `automatic` and `forced` runs separate. Discovery can observe zero
   reads. Even then a revision baseline needs a pinned digest and a visible
   subject, just like treatment. An ordinary baseline has no skill inventory.
   Forced exposure requires actual delivery of the pinned resources.
4. Run authorized tests and applicable native checks on each exact output.
   Call `judging_gate` before collecting scores. Both arms must be ready.
   The offline native adapter accepts a host-confirmed compatible Invaris
   0.5.0 check with ACCEPT and exit zero. Other versions or richer evidence
   such as campaigns need a separately verified adapter. Preserve Evaris
   imports and Itervyn summaries independently.
5. Use one sequence clock across the pair. Record the later judgment and
   digest of its observation in the trusted capture. `score_comparison`
   rechecks admission and order before scoring. Keep every planned pair
   and report exclusions per skill. Retain a contaminated attempt and
   plan a fresh one. The two-argument adapter and v1 manifests remain
   unverified. Synthetic outcomes provide no live quality evidence.

See `fixture` in `tests/test_scoring.py` for the complete record layout.
The legacy single-arm CLI remains a separate forced-loading exercise.
