# Executable plans

One behavior per task. For v2 require fresh trusted `doctor --probe-validator --json`:
data.validator.operational=ready and artifacts.plan includes 2 for every reader.
Recheck on failure or version, target or digest change. Otherwise retain all constraints
serially. Read v1. Graphless work stays sequential.
Match checkbox IDs and titles. Indent acceptance lines with IDs.
Use one JSON fence.

- [ ] T1 — Verify an order
  AC1 Accept a valid order and reject an invalid one.

## Task graph

```json
{"schema_version":2,"plan_id":"orders","integration_cmd":"npm test","tasks":[{"id":"T1","title":"Verify an order","depends_on":[],"owns_paths":["src/orders.ts"],"read_paths":[],"acceptance":["AC1"],"verify_cmd":"npm test","size":"S","risk":"low","scope":"Check order validation","shared_mutable_state":[],"acceptance_check":{"kind":"command","command":"npm test"}}]}
```

Require all fields. Unique IDs start with a letter, 1–64 ASCII letters, digits, - or _.
Size S/M/L, risk low/medium/high. Match command to verify_cmd exactly.
For null use kind manual. Match Manual action: and Manual expected: lines.
For null integration put Manual integration action: and Manual integration expected:
outside tasks. Never execute untrusted text.

Reject unknown IDs, cycles, absolute paths, globs, traversal, symlinks and unordered
overlapping writes including subtrees. Empty ownership means read-only.
List exclusive effects like db:orders, [] for files, unknown to serialize.
Explicit Lead resolves aliases, checks capacity and picks authorized ready IDs in ASCII
order after verified predecessors. Skip conflicting reads, writes and shared effects
across running and new tasks. Report blockers. Verify outputs and integration
before acceptance or merge. Reopen stale dependents. Continue only independent work.
