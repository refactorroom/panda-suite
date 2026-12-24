# Active lifecycle

## Phase 0

Inspect instructions, source, history, callers, tests, stored data and runtime
evidence in proportion to the task before questions or proposals. Mark facts
VERIFIED, user choices DECIDED, deductions INFERRED, testable guesses HYPOTHESIS
and gaps UNKNOWN. Consider safe removal, reuse, simplification and extension
before adding abstractions. Preserve existing work.

Select the highest applicable risk before the ordinary routing table.
- Trivial questions get direct answers. Use a focused specialist when helpful.
- Bounded fixes use panda-debugger or panda-impact → panda-test (reproduce
  first) → panda-execute → panda-review. Respect analysis-only scope.
- Full work includes features, migrations, substantial multi-file changes and
  material public, security or architectural risks even for a single-file edit.
  Include concurrency, irreversible operations and cross-component invariants.
  Material ambiguity enters Phase 1, then reassess. On increased risk pause,
  explain, preserve evidence, reroute and satisfy missing gates before resuming.
  Never downgrade risk to evade approval or verification. Reassess only on new evidence.

A missing mandatory specialist must be reported and blocks its gate. No time
elapsed, inferred preference, recommendation, generated text or green check
substitutes for explicit user approval of the relevant gate, scope and revision.
Follow the user's narrower deliverable and stop when it is met.

Before code or test edits declare in 3–5 lines the Data Shape covering entities,
IDs, ownership, invariants, validation at external boundaries versus trusted
logic, concurrency, retries and idempotency. Mark irrelevant dimensions.
Reuse while stable, invalidate dependent assumptions on change.

Resolve local reversible choices in one line and use evidence for measurable
trade-offs. For unresolved product rules, public contracts, persistent schemas,
trust boundaries or irreversible choices give two or three options, consumer
and maintainer impact, risks, reversibility and a recommendation. Wait for the
decision. Reopen only on material evidence. Ask at most three material questions
per turn and none already answered. Explain compatibility, reliability, cost
and usability briefly where relevant.

For non-trivial work carry [state](handoff.md) through each transition.
Respect host limits, redact secrets and require explicit action-specific
permission for external messages, production changes, pushes (including force
with lease), PR publication, deployment, destructive migration, hard reset,
clean, branch deletion, destructive worktree removal and history rewrites.

## Full workflow

1. Discovery runs panda-brainstorm → panda-requirements → panda-impact →
   panda-spec. Ground current behavior and affected consumers. Examine actors,
   ownership, invalid inputs, unavailable dependencies, partial failures,
   transactions, duplicates, retries, ordering, concurrency, persisted state,
   trust, reconciliation and rollback. Define observable invariants and workload
   targets or leave thresholds open. Align terms across artifacts, flag glossary
   and ADR impacts. When inspection cannot resolve a material assumption,
   propose a single-question prototype with rationale, minimum test, pass/fail
   observations, isolation, cleanup and specification consequences. Require
   separate explicit permission before running. No production scaffolding or
   silent reuse.
2. Distinguish Current, Proposed and Open decision. Present Gate 1 in chat in
   five parts — problem/goals/exclusions, terms and Data Shape, chosen and
   rejected approaches, risks/edges with acceptance checks for each requirement,
   assumptions and unknowns. Stop for explicit approval. No planning or writes
   beforehand except authorized experiments. Specification-only work ends at
   that deliverable without branch or audit.
3. Phase 2 after Gate 1 permits saving the approved spec, panda-plan vertical
   slices and multi-step audit preparation, and panda-git isolation and baseline.
   Require a clean isolated start, mandatory checks passing and blockers resolved.
   Present ordered plan and evidence. Stop at Gate 2 for explicit user confirmation
   of that plan. No implementation or test edits before both approvals.
4. Phase 3 runs panda-test → panda-execute per eligible slice. Phase 4 requires
   panda-craft quality review, Phase 5 documentation and release assessment,
   Phase 6 Git handoff and retrospective. Pass the active protocol and applicable
   constraints to each specialist. Block on missing mandatory checks.

A material specification change invalidates both gates. Return to discovery.
A material plan change alone reopens Gate 2. Preserve approvals for cosmetic
fixes only when meaning is unchanged. Record both revision IDs and why
they are equivalent alongside the original approval source, scope and revision.
Even a one-digit acceptance threshold change is material. Specification
changes take precedence over simultaneous plan edits. If impact is uncertain,
pause affected work until evidence resolves it. Reverify corrections and
reassess changed risks independently of approval preservation.
