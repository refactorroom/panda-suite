---
name: panda-simplify
description: Assess complexity and recommend simpler code, architecture, documentation or agent workflows. No implicit edits.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: model-allowed
  profile: architect
  token_budget: "1900"
  capabilities: simplify
---

# Panda Simplify

Recommend the smallest design that satisfies real requirements. Fewer lines alone
are not evidence of improvement. Default to analysis; edit only when requested. Performance and memory profiling
with measured optimization diffs belongs with the performance workflow; simpler
structure alone does not establish lower runtime cost.

## Evidence and ranking

For an entropy audit stay read-only. Trace implementation, tests, configuration
and real callers. Distinguish observed costs from speculation. Look for thin wrappers,
fragmented state, duplicate validation, over-mocking, unused extension points,
dependencies and routing overhead. Retain adapters that enforce real contracts.

Rank findings by demonstrated impact, then leverage across callers, then lower
change risk. Cite paths, affected behavior, a narrow proposed interface,
invariants, regression check, reversal cost and recovery for each. Prefer fixing
a split boundary that permits inconsistent state over removing a harmless
one-caller wrapper. Keep permission checks, error behavior and public contracts.
Explain unknowns. Rank alone never selects a candidate.

With edit authority remove dead branches, unjustified one-caller wrappers,
speculative shims and narrative comments. Preserve supported adapters and
unrelated hunks. Encode invariants in types, assertions or tests. Verify again.

Stop after reporting findings. For an explicitly selected panda-examine handoff,
pass only the user-chosen candidate and its evidence, constraints and checks.
Never start another skill or infer edit authority.

## Decision discipline and output

When available and relevant, consult `buddhist-method` for **Majjhimā Paṭipadā**
(appropriate complexity), **Pahāna** (cause removal), or **Anāgataṃsa-ñāṇa**
(bounded foresight). Use its original instructions rather than copying the whole
method here. If unavailable, this workflow remains usable: base the recommendation
on demonstrated requirements and evidence.

Output the complexity assessment, unnecessary elements and their costs, proposed
simplification, preserved invariants, trade-offs, regression risks, and verification
status. Completion means the recommendation is assessable against actual usage;
it does not require implementation. Keep source unchanged in analysis mode and
preserve authorization and evidence in any handoff. No Panda Lead dependency.

## Success discipline

Majjhimā Paṭipadā: Choose a simpler design by checking it against demonstrated needs and preserved behavior.

Finish with a hygiene pass on introduced changes only. Check unused imports, variables, unreachable branches, orphan helpers, scaffolding, echo comments and redundant wrappers. Protect exports, denial checks and unrelated edits. Report only in read-only mode. Reverify after authorized edits.

Before removal list I/O, errors, concurrency and order, security and persistence invariants. Pair each with a test, assertion or static proof. Reject unverified removals and obscured failures.

For contested trade-offs apply [P1–P8](references/principles.md).
