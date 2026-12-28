---
name: panda-refactor
description: Assess, plan or implement one structural change preserving observable behavior. Check dependencies, boundaries and invariants against a baseline. Respect analysis-only scope. Gate writes.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: hybrid
  profile: architect
  token_budget: "1900"
  capabilities: refactor
---

# Panda Refactor

Assess or change one boundary against a chosen invariant. Work locally.
Never dispatch, load peers or advance to another unit.

## Resolve the requested outcome

Read the target, project instructions, relevant callers/tests/configuration,
existing plans, and working-tree state. Start locally and expand with dependency
and risk evidence. Preserve unrelated user edits. Identify the concrete maintenance
problem and completion condition; adequate existing code may warrant no change.

For the editing limits of a requested mode see [modes](references/modes.md).

Infer the outcome from natural language; mode names are optional. An explicit
implementation request authorizes scoped local work without a second approval of
its internal plan. Analysis and planning alone do not authorize implementation.
External effects, destructive operations, production changes and publication need
authorization covering those actions. A material contract/scope decision is distinct
from routine reversible engineering choices.

## Preservation checks

1. **Discover the problem and contract.** Trace responsibilities, public entry
   points and consumers. Cite concrete complexity costs rather than stylistic
   preferences. Identify observable inputs/outputs, errors, permissions, state and
   side effects. Distinguish current observations, documented requirements,
   interpretations and unknowns. For public API/import moves, state or transaction
   changes, concurrency, or conflicting source/tests/requirements, read
   [compatibility guidance](references/compatibility.md).
2. **Define invariants and resolve contradictions.** Map each material behavior
   to evidence and a check. Include supported imports/call shapes and relevant
   ordering, mutation, failure, retry or event guarantees. If existing behavior
   violates requirements, disclose the pre-existing defect: preserving it during
   a pure refactor and correcting it are different outcomes. Obtain a decision
   only when existing authorization does not cover the behavioral choice. Avoid
   silently fixing the defect or turning it into an intended contract through a
   characterization test. Continue independent useful work while that choice is
   unresolved.
3. **Choose the smallest useful structure.** Respect domain language and existing
   conventions. Compare no change, a minimal improvement, and a larger structural
   alternative only when the decision warrants them. Justify abstractions with
   actual coupling, responsibilities or necessary variation. Explain the concrete
   benefit; fewer lines or architectural elegance alone is insufficient.
4. **Characterize before editing.** Link four observations. First run
   successful and failing inputs on the real surface. Pin revision, artifact,
   fixture digest, preconditions, environment, expectations, output bytes,
   status, order and persisted state. Check assertions and prior failures.
   Add discriminating behavioral coverage when authorized.
5. **Trace and change.** Second, trace the structural problem at runtime
   to its source. Third, bind one minimal authorized diff to that trace
   and new revision. Order substantial work by dependency. Keep business
   rules and meaningful assertions. Explain any test adaptation.
6. **Replay.** Fourth, rebuild equivalent clean state. Repeat identical
   inputs and expectations on the reviewed artifact. Compare both outcomes,
   prove the structural problem gone and capture regressions. Review the
   diff, consumers and invariants. Flag environment drift and rebaseline
   changed premises. Keep original results. Stop on unexplained failures. Inconclusive evidence,
   compilation, lint or mocks alone cannot prove preservation. Report limits
   and stop when the goal is met, including justified no-change findings.

When saving a refactor plan, follow [saved plan rules](references/saved-plan.md).

For advisory alternatives see [specialist routing](references/specialist-routing.md). Refactor can run independently.

## Limits and report

If tools or dependencies are unavailable, identify the exact unrun check and use
feasible static or focused evidence. A baseline failure is not a new regression;
report it separately and avoid unrelated repair. Pause affected changes when a
material compatibility uncertainty cannot be resolved. Bound consumer searches:
no local reference does not establish that a public interface has no consumers.

Scale the report to the work: objective, evidence-backed problem, changes or
recommendation, concrete structural benefit, preserved contracts, actual commands
and results, outstanding decisions and risks. For checks use **PASS**, **FAIL**,
**NOT RUN**, or **BLOCKED** with reasons. Report implementation separately as
implemented, partially implemented or not started. A passing suite does not imply
all acceptance conditions were verified. Claim performance improvements only with
measurements. No additional architecture report is required for a small extraction.

## Git handoff

Preserve unrelated changes and the index. Do not commit or push without permission.

## Success discipline

Compare the requested outcome with delivered work and the invariant/check mapping.
Preserve unfavorable evidence and revise the approach when it contradicts the
preferred structure. Completion requires useful structural change or justified
advice and an honest account of verified behavior, not an expanding rewrite.

Finish with a hygiene pass on introduced changes only. Check unused imports, variables, unreachable branches, orphan helpers, scaffolding, echo comments and redundant wrappers. Protect exports, denial checks and unrelated edits. Report only in read-only mode. Reverify after authorized edits.

Before removal list I/O, errors, concurrency and order, security and persistence invariants. Pair each with a test, assertion or static proof. Reject unverified removals and obscured failures.

For contested trade-offs apply [P1–P8](references/principles.md).
