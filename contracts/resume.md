# Optional graph checkpoint v1 for either plan version

Stay in session unless authorized. Save only redacted data without secrets or transcripts
in private ignored .panda-suite/checkpoints/<plan_id>/<fresh-id>.json.
Never edit ignore rules. Require exclusive complete-file publication without symlinks.
Skip unsafe saves. Keep Cognitive separate. Validate when available.

- schema_version 1, plan_id, snapshot_id, plan_path, plan_hash (exact bytes SHA-256),
  base_revision (null outside Git).
- completed, in_progress, blocked disjoint IDs. Others pending. Require completed
  predecessors. Map blockers to reasons and resume conditions.
- modified_files with path, kind added/modified/deleted, before and after SHA-256
  (null for absence). Renames are delete plus add. Identify prior user work.
- evidence with task, criterion, result pass/fail/pending, revision and location.
  Require integration passes on one revision for all joint_tasks.
  Keep review pending/independent/self/incomplete.
- last_check null or command, exit (null if interrupted), revision. Null proves nothing.
- decisions (IDs and ADR paths), resume_prompt (suggestion only).

Recheck scope, grants, aliases, limits, project, blockers, effects and joint membership.
Trace decisions, requirements and approvals to hash, task, findings and criteria.
Never inherit commands or authority. Reject ambiguity. Replay current checks.
Reopen stale groups and dependents.
