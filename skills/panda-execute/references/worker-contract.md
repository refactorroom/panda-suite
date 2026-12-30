# Worker briefs

V1

```json
{"schema_version":1,"objective":"Check","non_goals":["Edits"],"access":"read-only","read_paths":["src"],"owns_paths":[],"principles":["P1"],"evidence":["commands-and-exits","file-lines","unknowns"],"max_tokens":4000,"max_turns":8,"stop_on":["budget","scope-change","missing-input","denial"],"escalation":"Stop"}
```

Explicit Lead requires fresh trusted `doctor --probe-validator --json` for v2:
data.validator.operational=ready and artifacts.worker includes 2.
Recheck on failure or version, target or digest change. Else retain all constraints and review serially.
Rename objective→goal, stop_on→stop_conditions. Add done_check, role
(investigation, bug_fix, feature, refactor, review or mechanical_sweep), nonempty
constraints and file_pointers arrays in read scope. No logs.
Before dispatch validate parent scope, access, remaining caps, step_worker and
final_reviewer booleans. Warn above 350 estimated tokens, reject above 500.
Require write grants, positive integer caps and project-relative paths.
Fresh final reviewers read only. No worker delegation. Honor exclusions and stops.
Hints grant nothing. Report unenforced limits. Send revision, criteria, diff and proof separately.
