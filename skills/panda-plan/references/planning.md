1. **Requirements.** Capture intended behavior, non-goals, compatibility and
   mandatory acceptance conditions. Preserve requirement IDs or assign short IDs.
   Cite confirmed facts and label proposals, assumptions and open decisions.
   Resolve ambiguities that materially affect correctness or scope.
   Use Brainstorm to test whether the proposal solves the need and compare
   simpler options, including reuse.
   Preserve settled choices. For each material assumption name the first
   dependent task and a check that could overturn it.
2. **Current system.** Inspect relevant source, callers, assertions, config and
   project instructions. Cite paths. Reuse existing capabilities and prefer the
   smallest design that meets the need.
   For defects use Debugger before prescribing a repair. Trace expected versus
   actual behavior and attempt a safe reproduction when feasible. Cite causal
   evidence for CONFIRMED findings and derive a regression check. For LIKELY or
   UNKNOWN causes, try the smallest safe distinguishing check. If unresolved,
   plan a bounded investigation with expected observations, mark dependent
   repairs blocked and continue independent work.
3. **Contracts.** Identify affected interfaces, source of truth, ownership,
   invariants, dependencies and failure recovery. For public changes, specify
   compatibility checks, error semantics, versions and migrations. Include
   rollback and observability where warranted. Split independent subsystem plans
   while naming shared contracts and prerequisites.
   Use Impact to trace the proposed change through actual producers, consumers
   and stored data where relevant. Distinguish demonstrated effects from risks
   and uninspected boundaries. Map each material impact to a task and check
   or an explicit decision. Reconsider the approach if compatibility fails.
4. **Tasks.** Order by actual dependencies. Each task has an ID, action title,
   outcome, requirement IDs, files/components, prerequisites, acceptance and checks.
   State changed/preserved behavior and relevant exclusions. Specify each consumed
   and produced interface with exact names, signatures, required values and
   compatibility rules. Match existing interfaces to source. Label new ones as
   proposed. Group setup, tests and docs with the behavior they support.
5. **Verification.** For each critical behavior, name a plausible wrong
   implementation and the assertion that detects it. Give test level, inputs,
   expected outcomes, fixtures, dependencies and relevant regressions. Inspect
   existing assertions for gaps. Confirm commands from repo tooling and label
   proposed commands or unavailable environments. Use test-first sequencing when
   helpful. Checks stay planned until run.
6. **Reconcile.** Trace each requirement through task, acceptance, check and
   expected evidence or explicit gap. Use a matrix only for complex work.
   Distinguish omitted, null, empty and invalid inputs when outcomes differ.
   Verify each promised error is possible at its boundary. Map risks to checks,
   mitigations or decisions. Reconcile coverage directly or with explicitly selected Craft.
   Revisit affected checks for new evidence. Report skills used and limits.
