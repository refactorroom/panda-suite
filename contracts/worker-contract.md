# Worker briefs

```json
{"schema_version":1,"objective":"Check","non_goals":["Edits"],"access":"read-only","read_paths":["src"],"owns_paths":[],"principles":["P1"],"evidence":["commands-and-exits","file-lines","unknowns"],"max_tokens":4000,"max_turns":8,"stop_on":["budget","scope-change","missing-input","denial"],"escalation":"Tell parent"}
```

Explicit Lead emits v2 only if a fresh doctor --probe-validator on this trusted runtime
says validator.operational ready and artifacts.worker includes 2.
Renew per operation, change or failure.
Rename objective to goal, stop_on to stop_conditions. Add done_check, role
(investigation, bug_fix, feature, refactor, review, mechanical_sweep), nonempty
constraints and file_pointers in read scope. No logs.
Before dispatch check independent parent paths, access, remaining caps,
boolean step_worker and final_reviewer. Warn >350 estimated tokens, reject >500.
Require write grants. Fresh final reviewers read only. No worker delegation.
Use positive integer limits, project-relative paths. Honor exclusions and stops. Hints grant nothing. Report unenforced limits. Send revision, criteria, diff, proof separately. Without ready v2 keep full scope and review status serially.
