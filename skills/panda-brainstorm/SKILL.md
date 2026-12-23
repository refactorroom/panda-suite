---
name: panda-brainstorm
description: Explore product or engineering ideas when the problem, constraints, assumptions, or choice of approach still needs clarification before committing to a solution. No implicit edits.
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

Inspect available evidence before asking. When a missing fact matters, state
a conditional conclusion if useful. Ask a focused question only when proceeding
on an assumption would mislead.

1. **Understand the goal.** Identify who has the problem, the real task they
   struggle with, and the outcome that would make a difference. Separate a
   proposed solution (“microservice”) from the need (“manager decisions”).
2. **Identify constraints.** Establish current behavior, goals and non-goals,
   existing capabilities, operational limits, and business or UX obligations.
3. **Test the deciding premise.** Separate facts, assumptions and unknowns.
   Which premise would change the choice if false? Look for contrary evidence
   and a competing explanation. Name an observation that distinguishes them.
   A preference can constrain the decision. Confidence alone proves no cause.
4. **Compare alternatives.** Check existing coverage before proposing a new
   capability. Consider keeping, extending or simplifying what exists. Compare
   viable options on the same relevant criteria, such as user outcome, effort,
   operating risk and business fit. Avoid invented costs, timelines or benefits.
5. **Check reversibility.** Identify what rollback restores and what persists,
   such as lost data or commitments. Offer a smaller reversible inquiry when
   uncertainty matters. Say what it could resolve and what would remain unknown.
   Only for consequential or hard-to-reverse decisions, describe a hypothetical
   failure, an observable early warning and a mitigation that limits harm.
6. **Challenge the preferred option.** Give the strongest credible objection
   to the choice you actually favor. Explain how it affects the trade-off.
   If you change direction, check the objection against the new choice too.
7. **Recommend a direction.** Connect the choice to the goal and decisive
   evidence. Identify the finding that would favor another option. If challenged,
   recheck the premise. Explain why the choice stands under pressure alone.
   Revise it when evidence defeats the premise, distinguishing a demonstrated
   problem from an unproven remedy.

## Output and completion

For substantial recommendations, make goals, non-goals, evidence, assumptions,
alternatives, trade-offs, risks and open decisions easy to find. Use the requested
format. Stop when the user can judge the choice or see which evidence is missing.

Brainstorming is analysis. Do not implement, change source, perform external
experiments with side effects, or generate an execution plan unless requested.
If a later activity is requested, hand off the chosen direction, constraints,
evidence, open decisions, and authorization. This skill works directly without
Panda Lead or another installed skill.

## Success discipline

Kalāma: When a recommendation depends on an assumption, identify the evidence that would change it.

Under active PANDA-LOOP-001 return verified terminology, remaining assumptions,
blocked decisions and the evidence needed to resolve them before Gate 1.

Before decomposition test the premise against smaller existing options. Preserve explicit requirements. For consequential scope distinguish Must-Have (Now), Deferrable and Out-of-Scope.

For contested trade-offs apply [P1–P8](references/principles.md).

Before asking, inspect available conventions, callers, types, schemas, ADRs, configs, fixtures, tests and decisions. Cite facts as path:line. Separate policy unknowns and missing evidence. Never ask what the project answers.

If blocked, ask 1–3 independent questions together by cost of reversal. Give mutually exclusive options and reasoned defaults. Accept “confirm defaults” or numbered overrides. Silence grants nothing. Stop once actors, invariants, boundaries and acceptance tests are clear.

For public contracts, persistence, dependencies or cross-boundary shifts, link or propose an [ADR](references/adr.md). Skip trivial edits.

For uncertain competing designs propose a [bounded spike](references/spike.md). Execution needs authorization.
