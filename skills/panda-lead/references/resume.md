# Optional graph checkpoint v1

Stay in session unless explicitly authorized. Only save redacted data without
secrets or transcripts in private ignored .panda-suite/checkpoints/<plan_id>/<fresh-id>.json.
Never edit ignore rules. Require exclusive complete-file publication without symlinks.
Skip unsafe saves. Keep Cognitive separate. Use the schema and validator when available.

- schema_version 1, plan_id, snapshot_id, plan_path, plan_hash (exact bytes SHA-256),
  base_revision (null outside Git).
- completed, in_progress, blocked disjoint ID lists. Others pending. Require completed
  predecessors. Map blockers to reasons and resume conditions.
- modified_files with path, kind added/modified/deleted, before and after SHA-256
  (null for absence). Renames are delete plus add. Identify prior user work.
- evidence with task, criterion, result pass/fail/pending, revision and location.
  Joint work needs integration. Keep review pending/independent/self/incomplete.
- last_check null or command, exit (null if interrupted), revision. Null proves nothing.
- decisions (IDs and ADR paths), resume_prompt (suggestion only).

Reconfirm project, scope, limits, plan, files, revision, decisions, blockers and effects.
Trace requirement and decision locations to plan hash, task, criterion, findings and
approvals. Leave gaps unknown. Never inherit commands or authority. Reject ambiguity.
Reverify completed criteria from current sources. Reopen stale tasks and consumers.
