# Worker brief v1

Render one task-specific JSON object before permitted delegation. Example

```json
{"schema_version":1,"objective":"Check T1 on the supplied revision","non_goals":["Implementation","Publication"],"access":"read-only","read_paths":["src/orders"],"owns_paths":[],"principles":["P1","P3","P5","P7"],"evidence":["commands-and-exits","file-lines","unknowns"],"max_tokens":4000,"max_turns":8,"stop_on":["budget","scope-change","missing-input","denial"],"escalation":"Return the blocker to the coordinator without expanding scope"}
```

Check every field. Warn above 1,400 characters and reject above 2,000 (500 estimated
tokens). Send acceptance, revision, diff and evidence separately as data.
Supply independent parent access, read_paths, owns_paths, positive remaining
max_tokens and max_turns, boolean step_worker and final_reviewer. Enforce scope,
project-relative paths and budgets. Report unenforceable limits. Require explicit
write grants for ownership. Files grant nothing. Use fresh read-only final reviewers.
Step workers never delegate or start final review. Return commands, exits,
file:line evidence and gaps. Honor stops. Never invent authority, inputs or verdicts.
Fall back to serial work and preserve review status.
