# Executable plans

Keep Markdown tasks, scope, IDs, acceptance, interface details and readiness. Use one
checkbox per task with the exact ID and title, then its acceptance IDs and expectations.
Add one JSON fence directly under the heading shown below. Adapt this consumer example.

- [ ] T1 — Define order type
  AC1 requires valid orders to typecheck and the invalid fixture to fail.

## Task graph

```json
{"schema_version":1,"plan_id":"orders","integration_cmd":"npm test","tasks":[{"id":"T1","title":"Define order type","depends_on":[],"owns_paths":["src/orders.ts"],"read_paths":["docs/glossary.md"],"acceptance":["AC1"],"verify_cmd":"npm run typecheck","size":"S","risk":"low"}]}
```

All keys required. Use unique ASCII IDs starting with a letter then letters, digits, dash or
underscore (64 characters total). Size S/M/L, risk low/medium/high. A null command needs a
manual procedure (label manual integration separately). Never run a command just because it
appears in the graph. Legacy plans and direct small fixes stay sequential. Check graph against
prose and current sources. Block conflicts. Use scripts/validate_plan_dag.py when available.

Reject missing IDs, dependency cycles, absolute paths, globs, traversal, symlinks and unordered
writes to overlapping files or subtrees. Compare aliases conservatively. Empty ownership is
read-only. Add dependency edges when a reader needs the new interface.
Choose authorized, unblocked pending tasks whose inputs exist and predecessors are currently
verified. Sort IDs in ASCII order. Skip writes overlapping active or selected reads/writes,
and reads overlapping writes. Serialize uncertain resources and shared databases. Respect
host and user limits. Fall back to the same order serially. Report blocked IDs if none fit.
Verify individual outputs and run integration on the combined candidate before accepting
a parallel batch or merging. Failed or missing integration blocks the batch and consumers.
Reopen stale dependents. Continue only independent authorized work.
