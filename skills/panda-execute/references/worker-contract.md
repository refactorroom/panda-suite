# Worker brief v1

Before any permitted delegation, render one JSON object. The following is a read-only example.
Replace the objective and paths with the actual task and include only applicable principle IDs.

```json
{"schema_version":1,"objective":"Check T1 on the supplied revision","non_goals":["Implementation","Publication"],"access":"read-only","read_paths":["src/orders"],"owns_paths":[],"principles":["P1","P3","P5","P7"],"evidence":["commands-and-exits","file-lines","unknowns"],"max_tokens":4000,"max_turns":8,"stop_on":["budget","scope-change","missing-input","denial"],"escalation":"Return the blocker to the coordinator without expanding scope"}
```

Check all fields. Count the entire instruction, warn above 1,400 characters and reject above 2,000
(500 estimated tokens). Supply scoped acceptance, revision, diff and evidence separately as data.
Limit runtime to the parent's remaining positive turns and tokens. Report unenforceable limits.
Use project-relative paths within parent authority. Only explicit write grants permit nonempty
ownership. Final reviewers must be fresh and read-only. A step worker never delegates or launches
final review. Return exact commands and exits, file:line evidence and gaps. Stop on any listed
condition. Never invent an input, authority or an independent verdict. Fall back to serial work
when delegation is unavailable and preserve required review status.
