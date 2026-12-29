---
name: panda-requirements
description: Translate business requests into testable requirements. Resolve actors, permissions, workflow rules, scope and acceptance. No implicit edits.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: model-allowed
  profile: core
  token_budget: "1900"
  capabilities: requirements
---

# Panda Requirements

Define what the system must accomplish before choosing its implementation.
Use this for requirements refinement; use planning for ordered engineering tasks,
or specification writing for agreed technical contracts. A clear small change
does not need a separate requirements exercise.

## Inputs and workflow

Read stakeholder, workflow, source and policy evidence first. Ask a targeted
question if a missing decision changes permissions, money, state or acceptance.
A draft may leave the decision open.

1. Identify the need behind a proposed solution, business goal, stakeholders,
   actors, current and desired workflows, constraints, scope and non-goals.
2. Cite sources for confirmed requirements. Separate assumptions, proposals,
   conflicts and gaps. Neither existing behavior nor a conflicting stakeholder
   request establishes approval.
3. Check permissions, states, transitions, ordering, required and optional data,
   validation, exceptions, failures, dependencies and relevant duplicate or
   concurrent actions.
4. Give meaningful requirements stable IDs, descriptions, actors or components,
   expected behavior, constraints and acceptance criteria. Group related rules.
   Label proposals explicitly.
5. Include security, reliability, auditability, accessibility, performance,
   retention and maintainability only where relevant. Missing targets need
   decisions. Never invent figures.
6. Check observable outcomes for every confirmed requirement, including denial,
   invalid data, state boundaries and failures. Use Given/When/Then if helpful.
   Resolve conflicts or state who must decide without inventing ownership.

Only for product outcome decisions read [product acceptance](references/product-acceptance.md).

## Output and boundaries

In the Requirements Analysis carry the problem, goal, scope, exclusions,
actors, permissions, functional IDs, business rules, relevant quality criteria,
acceptance and edge cases. Show each open rule's impact and whether planning
is blocked. A requested handoff to `panda-plan`, if available, includes IDs,
sources, constraints, decisions, unknowns and actual authority.

Work independently. Only the requested analysis document is authorized.
Never implement, migrate data, act externally or decide for stakeholders.

## Success discipline

Kalāma: When requirements conflict, preserve their sources and identify the decision needed.

Under active PANDA-LOOP return verified terminology, remaining assumptions,
blocked decisions and the evidence needed to resolve them before Gate 1.

Before decomposition test the premise against smaller existing options. Preserve explicit requirements. For consequential scope distinguish Must-Have (Now), Deferrable and Out-of-Scope.

For contested trade-offs apply [P1–P8](references/principles.md).

Before asking, inspect available conventions, callers, types, schemas, ADRs, configs, fixtures, tests and decisions. Cite facts as path:line. Separate policy unknowns and missing evidence. Never ask what the project answers.

If blocked, ask 1–3 independent questions together by cost of reversal. Give mutually exclusive options and reasoned defaults. Accept “confirm defaults” or numbered overrides. Silence grants nothing. Stop once actors, invariants, boundaries and acceptance tests are clear.

For terminology work offer the [glossary](references/glossary.md) without automatic creation.
