# Lead playbooks

Only explicit Lead coordination selects a list. Honor gates. Keep direct requests,
routing advice, questions and tiny edits direct. Choose by outcome.
Investigation diagnoses, Bug Fix repairs, Feature adds behavior and
Refactoring preserves it. Clarify ambiguity.

| Intent | Ordered checkpoints |
| --- | --- |
| Investigation | Bound read-only scope → Collect observations → Trace competing explanations → Report findings and unknowns |
| Bug Fix | Reproduce the defect → Trace the cause → Apply the minimal fix → Replay and regress → Review impact → Inspect the handoff |
| Feature | Observe the missing capability → Trace the gap → Implement the smallest flow → Replay and regress → Review impact → Inspect the handoff |
| Refactoring | Characterize the invariant → Trace the structural problem → Make one bounded change → Replay and regress → Review impact → Inspect the handoff |
| Security Review | Confirm authorized scope → Inspect trust boundaries → Validate evidence safely → Report material impact and limits |
| Documentation | Confirm audience and source → Check behavior → Update affected languages → Verify examples and links → Inspect the handoff |
| Release | Freeze revision and authority → Verify artifacts → Require explicit release handoff → Reconcile destinations → Check consumer parity → Record outcome |

## Selection and replay

The first task-list event copies the full row verbatim in order, one
pending task per checkpoint. Pin title, this file's SHA-256 and task@base.
Use visible Markdown without native tasks. Append specifics afterward.
Keep status and proof separate. Retain confirmed exclusions with
`skip: <concrete reason>`. Never skip required checks. Pause for missing
proof, permission or peers. Resume from complete history, never recopy.
Reconcile drift. Reopen the first unsupported step and dependents.
Optional `scripts/playbooks.py` accepts e.g. `{"reopen": 2}` then fresh outcomes.

## Runtime proof

For Bug Fix, Feature and Refactoring link steps 1–4 by evidence pointers.

1. On the real surface record defect, missing capability or invariant
   (success and failure). Pin artifact, inputs, clean preconditions, fixture
   digest, environment, expected and actual output, status and state.
2. Trace the runtime cause to its source.
3. Bind the minimal authorized diff to that trace and the new revision.
4. Rebuild clean state. Replay identical inputs and expectations on the
   reviewed artifact. Capture results and regressions. Prove the structural problem
   is gone for refactors. Block inconclusive or compile/lint/mock-only proof.
   Preserve originals. Flag drift and rebaseline changed premises.

## Boundaries

Investigation stays read-only. Security Review stays within authorized
scope. No implicit grants. Stop at Release for explicit selection and
publication authority covering revision and destinations. Transfer the list.
Mandatory Craft review requires explicit selection. At review reserve
current rendered Design and accessibility Test proof for visible changes.
Unknown impact or missing proof blocks closure. Justify non-UI exclusions.
No automatic return.

Carry product scope, exclusions and guardrails, versioned service retries
and counts, migration recovery and rollback, redacted incident signals
and measured recovery as applicable. Require explicit Setup handoff for
upgrades. Check direct and transitive locks, compatibility, restore and owner holds.
