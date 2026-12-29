---
name: panda-impact
description: Trace consumers, dependencies, compatibility and rollout risks before implementation. Report verification needs. No implicit edits.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: model-allowed
  profile: architect
  token_budget: "1900"
  capabilities: impact
---

# Panda Impact

Assess proposals read-only by default. Keep causal debugging, migration
execution plans and ordinary diff reviews separate.

## Inputs and workflow

Compare current and proposed behavior, affected fields, motivation and
constraints against available contracts. State ambiguous alternatives and
ask only deciding questions. Missing access leaves consumers and data unknown.
For upgrades trace each changed lock entry through transitive importers
to direct callers. Identify compatibility probes and rollback constraints.

1. **Bound the change.** Identify the old/new contract, affected versions and
   environments, expected benefits, and scope. Cite evidence for current behavior;
   label the target as proposed until approved.
2. **Trace dependencies.** Trace callers, peers and downstream consumers
   outside the diff through models, queries, serializers, UI, jobs, events,
   integrations, configuration and tests. Cite paths and relationships.
   Bound negative searches by scope.
3. **Assess boundaries.** Map each client, job and stored format against
   each rollout phase. Trace requests, responses, events, validation, errors,
   constraints, conversions and state transitions. Check old writes after backfill and new
   data on rollback. Distinguish code from observed data and deployments.
   Flag unverified readers before field removal. Include monitoring and recovery.
4. **Classify findings.** Use **Confirmed impact** for a demonstrated dependency
   and incompatible change; **Likely impact** when evidence fits but a key boundary
   is unverified; **Possible risk** for a plausible untested condition; **Unknown**
   when evidence cannot decide. State consequence, triggering condition, evidence,
   missing check, and priority. Correlation or an identifier match alone does not
   prove an affected runtime path.
5. **Recommend mitigation.** Prefer the least complicated compatible approach.
   Describe required tests, consumer coordination, migration considerations,
   rollout checks, observability, and rollback limitations proportionate to risk.
   Lossy conversion can require recovery from backup rather than a reverse script;
   do not promise reversibility without evidence.
6. **Validate coverage.** Reconcile each material impact with a mitigation or
   explicit decision. Identify uninspected repositories, external consumers, data,
   or operational state and the smallest observation needed to resolve them.

## Output and boundaries

Report the proposal, dependencies, behavioral, API, data and operational
risks, compatibility, mitigations, checks and unknowns. Add a small sourced
diagram if helpful. Make the next safe action clear.

Do not edit source, execute migrations, modify data, or trigger deployment or
external effects unless separately authorized. Requested analysis documents are
allowed. A handoff carries evidence, confidence, compatibility constraints, missing
checks, and actual permission. This skill does not require Panda Lead or a custom
dependency graph service.

## Success discipline

Anāgataṃsa-ñāṇa: When a contract changes, inspect immediate consumers and stored-data compatibility.

Under active PANDA-LOOP return verified terminology, remaining assumptions,
blocked decisions and the evidence needed to resolve them before Gate 1.

Before asking, inspect available conventions, callers, types, schemas, ADRs, configs, fixtures, tests and decisions. Cite facts as path:line. Separate policy unknowns and missing evidence. Never ask what the project answers.
