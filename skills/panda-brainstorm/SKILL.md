---
name: panda-brainstorm
description: Explore ideas, clarify assumptions and compare engineering or product options before deciding. No implicit edits.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: model-allowed
  profile: architect
  token_budget: "1900"
  capabilities: brainstorm
---

# Panda Brainstorm

Turn an idea into an evidence-based direction. An already agreed implementation
plan or a focused code explanation does not need this workflow.

## Match the request

- Answer a focused explanation directly. For a small reversible choice, give
  the answer and deciding reason in the requested length, then stop.
- For ideas only, offer distinct possibilities. Leave ranking and selection
  open unless asked. Skip the recommendation and execution plan.
- Inside Plan, preserve settled choices and constraints. Return only evidence
  and trade-offs relevant to the open decision. Flag a contradiction and its
  impact without silently replacing a decision or creating tasks.

## Inputs and workflow

Inspect evidence first. If a conditional answer would mislead, ask for the
missing fact that would change it.

1. Identify the affected user, task and desired outcome behind a proposed
   solution. Separate the need from the suggested architecture.
2. Establish current behavior, constraints, non-goals, existing capabilities
   and business, UX and operating obligations.
3. Separate facts, assumptions and unknowns. Test the deciding premise against
   contrary evidence and a competing explanation. Give a distinguishing
   observation. Preference can constrain a choice but cannot establish cause.
4. Consider keeping, extending or simplifying what exists. Compare options on
   consistent criteria including outcome, effort, operating risk and business
   fit. Never invent costs, timelines or benefits.
5. Explain what rollback restores and what persists. Offer a smaller reversible
   inquiry with its limits. For consequential or hard-to-reverse choices only,
   give a failure scenario, early warning and mitigation.
6. Address the strongest objection to your recommendation. Explain its effect
   on the trade-off. Repeat if the choice changes.
7. Connect the recommendation to the goal and evidence. Name a reversal
   condition. On challenge retest the premise. Stand by sound evidence under
   pressure, revise when contradicted and distinguish a proven problem from
   an untested remedy.

Only for product prioritization read [product choices](references/product-choices.md).

## Output and completion

For substantial decisions show goals, non-goals, evidence, assumptions, options,
trade-offs, risks and open decisions in the requested format. Stop when the
choice or missing evidence is clear. Work independently. No implementation,
source edits, external experiments with side effects or execution plans unless
requested. For a requested handoff carry the choice, constraints, evidence,
open decisions and authorization.

## Success discipline

Kalāma: When a recommendation depends on an assumption, identify the evidence that would change it.

Under active PANDA-LOOP return verified terminology, remaining assumptions,
blocked decisions and the evidence needed to resolve them before Gate 1.

Before decomposition test the premise against smaller existing options. Preserve explicit requirements. For consequential scope distinguish Must-Have (Now), Deferrable and Out-of-Scope.

For contested trade-offs apply [P1–P8](references/principles.md).

Before asking, inspect available conventions, callers, types, schemas, ADRs, configs, fixtures, tests and decisions. Cite facts as path:line. Separate policy unknowns and missing evidence. Never ask what the project answers.

If blocked, ask 1–3 independent questions together by cost of reversal. Give mutually exclusive options and reasoned defaults. Accept “confirm defaults” or numbered overrides. Silence grants nothing. Stop once actors, invariants, boundaries and acceptance tests are clear.

For public contracts, persistence, dependencies or cross-boundary shifts, link or propose an [ADR](references/adr.md). Skip trivial edits.

For uncertain competing designs propose a [bounded spike](references/spike.md). Execution needs authorization.
