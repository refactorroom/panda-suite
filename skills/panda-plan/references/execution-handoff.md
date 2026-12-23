# Execution handoff

Use the latest plan revision. Carry forward scope, stable IDs, acceptance
criteria, evidence, exclusions, decisions, mode and actual authorization.
Name the first task that can start and what can finish. For each blocked ID
list all remaining prerequisites and the evidence needed to resume. Distinguish
pending release checks from implementation blockers.

- No remaining work? Report completion evidence or gaps. If nothing can advance,
  identify the missing decision or evidence. Neither case needs a mode menu.
- For review only, chat-only plans or a request to omit execution discussion, respect
  the boundary. Give the requested assessment or plan without a mode menu.
  Honor explicit pauses and changes to scope.
- If execution is already authorized, follow the agreed sequence and mode
  without seeking approval again. Pass only eligible work to execution.
  Never substitute a different mode silently or restart a completed stage.
- For a saved plan awaiting approval with eligible work, end the user-facing
  reply with a review request and the next step. Include it even if the plan
  already contains a handoff. “Do not implement” bars edits. It still allows
  a review request and future mode options unless the user rules those out.
  Keep a chosen mode without another menu. Otherwise explain available modes
  and their costs, then recommend one based on task dependencies and risk.

**Native** uses the current session to implement and a fresh whole-change
reviewer when available and permitted. **Subagent-driven** requires permitted
delegation, fresh implementers and task reviewers, then a separate final
reviewer. This adds context and review overhead per task. Offer it only when supported and allowed.

For this saved-plan handoff, give a usable request naming the plan, eligible scope and recommended mode.
For example, “Use panda-execute in native mode for T4 in the linked plan.”
Do not estimate duration without evidence. Saving a plan or choosing a mode
alone never authorizes implementation. Plan itself makes no source or test
edits and works without Lead.

## Active PANDA-ADLC-001 full lifecycle

These constraints take precedence over ordinary saving and execution defaults.
Before Gate 1 do not plan or write files, except for a separately approved
isolated prototype. Verify user approval of the current specification revision.
A missing mandatory specialist blocks its gate even when a fallback is available.
In full delivery, Gate 1 approval alone permits saving the approved specification,
planning, audit preparation and isolated baseline checks. Do not ask for a
separate implementation grant to begin Phase 2. Gate 1 is complete when the
user approves the exact draft. It never permits code changes. Only an explicit
specification-only request stops at that deliverable. Use vertical journeys with slice_id, objective, requirements,
data_shape, dependencies, files (exact paths), red_check, green_check,
regression_checks, verification_commands, completion_criteria and recovery.
Justify layer splits. For incompatible migrations expand alongside the old
contract, migrate consumers and data, then contract only after dependency
checks. Verify and plan recovery at every stage.

For multi-step implementation prepare .audit/<task-slug>.todo.md with verbatim
plan steps and .audit/<task-slug>.tsv with the tab-separated header below.

    timestamp	slice_id	decision_id	decision	rationale	consumer_impact	maintainer_impact	evidence

Protect prior records, ignore rules and sensitive data. Never auto-commit.
After Gate 2 only, record progress and decisions. Preserve skipped wording
with a separate reason. Skips cannot satisfy mandatory conditions.

Require panda-git isolation, passing mandatory baseline and resolved blockers.
Present the ordered plan and evidence. Stop for explicit user confirmation of
Gate 2 even with prior implementation intent. No source or test edits until then.

For active PANDA-LOOP-001 select only slices with satisfied hard dependencies.
Advance an independent eligible slice or state the blocker. Preserve expand,
migrate and contract stages, proving consumer migration and rollback before
removal. Retain inapplicable steps verbatim with the reason and evidence.
