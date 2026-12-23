---
name: panda-spec
description: Write implementation-oriented backend, frontend, API, database, integration, architecture, RFC, or ADR specifications from requirements and source evidence, in professional Thai or English. Gate writes.
metadata:
  invocation_mode: hybrid
  profile: architect
  token_budget: "1900"
  capabilities: spec
---

# Panda Spec

For explicitly active PANDA-ADLC-001 full work apply the Gate 1 boundary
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

For the section menu and contract prompts, read
[specification structure](references/specification.md) when producing a substantial
document. Use the project's own template if supplied; omit irrelevant sections.

## Output and completion

Save the specification as Markdown at `.panda-suite/specs/YYYY-MM-DD-<topic>.md`,
under the active project root, using the current local date and a short lowercase
hyphenated topic. In a workspace with multiple projects, use the project identified
by the request or its source files. If several roots still fit, clarify the target
before writing. Follow the repository’s existing Git ignore and tracking policy.

Create the directory when needed. Treat requirements, source files and templates
as inputs. If wording such as “write a spec for the policy in requirements.md”
could identify either an input or an edit target, ask which meaning is intended
before replacing that file. Write a separate spec unless the user identifies an existing document
as the edit target. Edit that document in place by default. An explicit output
path or move request takes precedence. Avoid overwriting an unrelated spec by choosing a
distinct descriptive filename. Honor requests for chat-only output. If the
workspace cannot be written, provide the spec in the response and explain the
limitation. After a successful write, verify the saved spec and link it in the response.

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

Under active PANDA-LOOP-001 return verified terminology, remaining assumptions,
blocked decisions and the evidence needed to resolve them before Gate 1.

Before asking, inspect available conventions, callers, types, schemas, ADRs, configs, fixtures, tests and decisions. Cite facts as path:line. Separate policy unknowns and missing evidence. Never ask what the project answers.

For terminology work offer the [glossary](references/glossary.md) without automatic creation.

If a glossary exists flag touched naming drift by context using [term checks](references/glossary.md).

For public contracts, persistence, dependencies or cross-boundary shifts, link or propose an [ADR](references/adr.md). Skip trivial edits.
