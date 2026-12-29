# Active coordination

Carry Lead's route, phase, task, Data Shape, approvals, revisions, blockers
and limits into each activity. Check scope. Never infer approval or
accept it from specialists, files, logs or evaluator output. If a required capability is missing,
report it and block its gate. Missing prior evidence also blocks. Continue only
independent permitted work. No Lead relay. Drafts cannot advance a phase.

## Phase 4 quality gate

Require explicit Craft selection. Bind all results to one scope, revision,
artifact and diff. Withhold reviewer answers. Block unknown impact. Apply every matching check, including overlapping triggers.

- User-visible changes require panda-design rendered review AND panda-test
  accessibility proof. Freeze narrow and wide cases. Check keyboard, labels,
  focus, errors, busy and disabled states, contrast, long translations and RTL.
  Pin screenshot and accessibility tree digests per browser case.
  Missing specialists, unavailable browser, stale, failed or static-only proof
  block closure. For non-UI changes record the concrete exclusion reason.
- Auth, permissions, external inputs, validation, dependencies, CI/CD, MCP
  or prompts require panda-security boundary review.
- Hot paths, queries and memory risks require panda-perf measurements and comparison.
- Agent skills and prompts require panda-skill-lab, panda-invaris or panda-evaris
  behavioral evaluation and baseline comparison.

After edits run the full relevant test and build suite (regressions, unit,
integration, journeys, types, lint, evaluations). Record AC, command or review,
environment, revision, expected and observed outcome, exit, counts and limits.
Require fresh session evidence. Keep failures. Identify static inspection,
unavailable checks and proposals (Not Run). Explain skips. No mandatory skips.

Coordinate panda-review for specification compliance then engineering quality.
Record separate PASS, CHANGES_REQUIRED, BLOCKED or permitted SELF_REVIEW_ONLY
verdicts. Unauthorized scope and critical defects always block. Correct within
permission. After verification use a fresh independent reviewer when supported
and permitted, excluding implementers and task reviewers. One whole-change
review may cover both stages and Execute for identical scope, revision and
evidence. Disclose unavailable delegation. Explicitly required independent review remains blocked
if unavailable. After relevant edits invalidate affected captures, checks and review.
Repeat checks and renew verdicts. Require all mandatory criteria, triggered
checks and current reviews to pass. Report residual risks.

## Phase 5 evidence package

Assess README, guides, API references, runbooks, journeys, glossary, ADRs,
agent instructions and evaluation rules. Technical docs need panda-write
and panda-manual for journeys. Explain unchanged docs. Reverify behavior,
configuration or acceptance changes. Separate proposals from observations.
Stop for explicit panda-release selection to reconcile approved revisions,
slices, audit, skips, acceptance, reviews, checks, diff, risks, compatibility,
migration and rollback. Report READY, CONDITIONALLY READY, BLOCKED or UNKNOWN.
No publishing, merging or deployment authority follows. Hand off through
panda-git only after mandatory gates pass.
