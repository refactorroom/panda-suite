# Worker briefs

V1 example

```json
{"schema_version":1,"objective":"Check T1","non_goals":["Edits"],"access":"read-only","read_paths":["src/orders"],"owns_paths":[],"principles":["P1"],"evidence":["commands-and-exits","file-lines","unknowns"],"max_tokens":4000,"max_turns":8,"stop_on":["budget","scope-change","missing-input","denial"],"escalation":"Report blockers"}
```

Explicit Lead emits schema_version 2 only if doctor data.validator.artifacts.worker includes 2.
Rename objective to goal and stop_on to stop_conditions. Add done_check, role
(investigation, bug_fix, feature, refactor, review or mechanical_sweep), nonempty
arrays constraints and file_pointers within read scope. Summarize without logs.
Validate before dispatch against independent parent paths, access, remaining caps,
boolean step_worker and final_reviewer. Warn above 350 estimated tokens, reject above 500.
Require explicit write grants. Fresh final reviewers read only. No worker delegation.
Use positive integer limits and project-relative paths. Honor exclusions. Hints grant nothing. Report unenforceable limits. Send revision, criteria, diff and proof
separately. Honor stops. Without support keep full scope and review status serially.
