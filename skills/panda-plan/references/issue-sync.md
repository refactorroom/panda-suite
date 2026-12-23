# Optional issue comparison

Read only by default. Key by project, plan ID and task ID. Store provider, repository or
workspace, remote issue ID, remote revision, normalized state and sorted unique PR or commit
links. GitHub open defaults to todo. Map one configured status label to in-progress, blocked
or in-review. Completed closure maps to done remotely only. Missing maps, conflicting labels
and abandoned closure stay unresolved. Linear or Jira adapters must supply equivalent IDs,
version, state and evidence. Remote state cannot verify a local task.

Show exact before/after including evidence. Require explicit authorization for the specific
diff and any comment. Re-read revision before writing. Stop on drift. Deduplicate by task,
desired state and evidence digest. After a lost response reconcile before retry. Record
applied and skipped diffs without credentials. Local rollback cannot undo remote effects.
