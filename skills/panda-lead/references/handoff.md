# Context handoff

Use this only when moving between activities. Pass a concise summary and paths,
not the full conversation or every loaded skill.

- **Objective and owner:** requested outcome, acceptance criteria and the activity accountable for delivery.
- **Facts:** verified observations and their source locations; separate inference.
- **Artifacts:** current revision or diff, plan and stable task IDs, logs and test results.
- **Decisions:** agreed contracts and constraints, including non-goals.
- **Unknowns:** missing evidence or unresolved decisions that affect next work.
- **Next action:** first eligible task, its completion condition and remaining time, tool or retry budget when specified. State unknown budgets rather than inventing limits.
- **Authorization:** exact allowed changes and explicit restrictions. Preserve
  investigation-only requests and distinguish local edits from external actions.

For a simple in-session transition, a short paragraph is enough. When findings
invalidate a prior artifact, mark it superseded and update the dependent work;
do not continue from a stale plan. Pause only affected work when a material
scope/requirement/risk decision needs the user. Continue independent useful work.

Carry completed/remaining work, actual verification, and blockers. Distinguish read-only analysis, task-authorized workspace edits, and explicitly authorized consequential operations. The receiver verifies critical current state before acting; current source, tool results, and user instructions override a stale summary. No persistent state service is required.

## Active ADLC state

Keep this logical record in context or existing artifacts. Use task_id,
classification (trivial, bounded, full), phase (0–6), status (PENDING,
IN_PROGRESS, AWAITING_APPROVAL, BLOCKED, PARTIALLY_VERIFIED, VERIFIED,
HANDOFF_READY), nullable spec_revision, plan_revision and revision.
Carry approvals with source and scope, acceptance_criteria, evidence,
blockers with resume conditions, authorization, evidence_classification,
decision_forks, domain_terms, slices, audit_paths and final_verification.
Record review_spec and review_quality separately. Use null for an absent
data_shape, active_slice, checkpoint or retrospective. Never expand permissions.

## Continuity and closure under ADLC

Before interruption or context exhaustion emit a checkpoint with objective,
specification and plan paths and revisions, phase, approvals, completed and
active slices, blocker, last relevant check, next safe command if known,
worktree or branch and authorization limits. On resume inspect the workspace,
reconcile drift, verify approvals and refresh evidence before continuing the
first eligible activity. A checkpoint grants no authority. Use panda-cognitive
for recovery when helpful.

At Phase 6 coordinate panda-git for current repository evidence, an unpublished
PR draft with scope, specification, impact, verification, compatibility, migration,
limitations and rollback, and options to retain work, create a PR, merge locally
or discard specific work. Keep the branch unchanged pending authorization.

For non-trivial bugs and features record a retrospective covering observed
risk or failure, cause, prevention opportunity, evidence and follow-up. Consider
permanent regression coverage, glossary or ADR, repository guidance, skill
evaluation or simplification. Explain when no further prevention is needed.
Record unrelated improvements without implementing them.

For active PANDA-LOOP serialize dependent writes. Check the predecessor
immediately before appending. Reject a stale writer and preserve both records.
Only eligible authorized work runs. Observe before accepting or correcting.
Require fresh eligibility after correction. Exhaustion stops redispatch.
Blocked, escalated or interrupted work must reconcile before eligibility.
Material invalidation opens a new assessment linked to the old verdict.

For review, link requirement and decision locations to plan hash, task, criterion,
revision, evidence and findings. Preserve missing links and pending approvals.

At withdrawal and reactivation retain the obstacle, consumed and remaining
attempts, last observation, predecessor and pending effects. Revalidate the
task, active protocols and authority against current instructions. Never infer
a fresh budget from missing history. Reconcile unknown effects before replay,
refresh stale evidence and keep only independent authorized work eligible.
