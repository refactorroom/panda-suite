---
name: panda-spec
description: Write backend, frontend, API, data and architecture specifications, RFCs or ADRs from evidence in Thai or English. Gate writes.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: hybrid
  profile: architect
  token_budget: "1900"
  capabilities: spec
---

# Panda Spec

For explicitly active PANDA-ADLC full work apply the Gate 1 boundary
before saving defaults. Coordinate Brainstorm, Requirements, Impact and Spec
in order. Present the draft in chat and stop. No plans or edits before explicit
approval except separately authorized isolated experiments. Save only the
approved revision within scope. Specification-only work ends at the requested
deliverable without a branch, execution audit or implementation.

Specify precise contracts and design without presenting proposed behavior as
already implemented. Use ordinary documentation for a usage guide and planning
for ordered implementation work; a specification defines what must hold.

## Inputs and workflow

Read requirements, relevant source and tests, established architecture, constraints,
and supplied templates. Confirm audience and language when missing
information materially affects the artifact. Preserve existing terminology.

1. **Inspect requirements and current behavior.** Trace the relevant entry points,
   callers, data flow, and invariants. Record source locations for material claims.
   Separate requirements from unverified user assertions.
2. **Identify contracts and constraints.** Examine interfaces, data models, database
   constraints, transactions, errors, permissions, dependencies, asynchronous work,
   and operational behavior only where relevant. Missing source is an evidence
   gap, not a license to invent a route, schema, payload, or service.
3. **Define the design.** Label each element **current**, **proposed**, or **open
   decision**. Explain compatibility, failure behavior, consistency, migrations,
   deployment/recovery, performance/reliability, and testing where the change needs
   them. Resolve materially ambiguous business rules through a targeted question;
   document bounded assumptions if the draft can usefully proceed.
4. **Validate.** Reconcile the spec with source, requirements, and chosen contracts.
   Check examples and cross-references. Mark proposed tests versus executed checks.
   Identify contradictions and the evidence or decision needed to close them.

Only for API or schema decisions read [service contracts](references/service-contracts.md).
For substantial documents use the project template or
[specification structure](references/specification.md). Omit irrelevant sections.

## Output and completion

Save Markdown under the requested project root at
`.panda-suite/specs/YYYY-MM-DD-<topic>.md` using today's local date and a
short lowercase hyphenated topic. Clarify ambiguous roots. Follow local
tracking and ignore rules. Create directories as needed. Treat requirements,
source and templates as inputs. Clarify ambiguous replacements. Edit an
identified spec in place, otherwise choose a distinct filename. Honor explicit
output paths, moves and chat-only requests. If writing fails, explain and
return the spec inline. Verify and link the saved result.

Deliver a professional document with scope, evidence-supported current behavior,
clearly labeled proposed design, relevant contracts and failure paths, verification
strategy, and unresolved decisions. In Thai, use technical Thai prose and keep
code names exact. Finished documents contain no conversational questions or
generic filler; collect decisions in an explicit section.

A useful spec may have open decisions; do not hide them behind fabricated detail.
State whether they block implementation. The specification is complete when its
supported decisions are internally consistent and its gaps are visible.

Edit the requested spec artifact only. Source implementation and external actions
require separate authorization covering them. This skill does not require Panda
Lead; handoffs preserve evidence, current/proposed distinctions, decisions, and
the actual permission to implement, if any.

## Success discipline

Kalāma: Connect claims about current contracts to sources and label proposed behavior.

Under active PANDA-LOOP return verified terminology, remaining assumptions,
blocked decisions and the evidence needed to resolve them before Gate 1.

Before asking, inspect available conventions, callers, types, schemas, ADRs, configs, fixtures, tests and decisions. Cite facts as path:line. Separate policy unknowns and missing evidence. Never ask what the project answers.

For terminology work offer the [glossary](references/glossary.md) without automatic creation.

If a glossary exists flag touched naming drift by context using [term checks](references/glossary.md).

For public contracts, persistence, dependencies or cross-boundary shifts, link or propose an [ADR](references/adr.md). Skip trivial edits.
