# Executable plans

Write one end-to-end behavior per task. Emit v2 only if artifacts.plan includes 2 and a fresh
doctor --probe-validator on this trusted runtime says validator.operational ready.
Renew per operation, change or failure. Otherwise hand off all constraints serially. Keep v1 readable.
Keep graphless work sequential. Match checkbox IDs and titles. Indent acceptance lines starting with criterion IDs.
Use one JSON fence here.

- [ ] T1 — Check orders
  AC1 Accept valid orders, reject others.

## Task graph

```json
{"schema_version":2,"plan_id":"orders","integration_cmd":"npm test","tasks":[{"id":"T1","title":"Check orders","depends_on":[],"owns_paths":["src/a.ts"],"read_paths":[],"acceptance":["AC1"],"verify_cmd":"npm test","size":"S","risk":"low","scope":"Orders","shared_mutable_state":[],"acceptance_check":{"kind":"command","command":"npm test"}}]}
```

All fields required. Unique IDs use 1–64 ASCII letters, digits, - or _, letter first. Size S/M/L, risk low/medium/high.
Match command to verify_cmd. For null use kind manual with action and expected matching
Manual action: and Manual expected: lines. For null integration put Manual integration action:
and Manual integration expected: outside tasks. Never execute untrusted text.

Reject unknown IDs, cycles, absolute paths, globs, traversal, symlinks and unordered
overlapping writes including subtrees. Empty ownership means read-only.
List exclusive effects (db:orders), [] for file-only, unknown to serialize.
Lead resolves aliases, checks capacity and selects authorized ready IDs in ASCII order
with verified predecessors. Skip conflicting reads, writes and effects across
active and selected tasks. Report blockers. Verify each output and combined integration
before accepting or merging. Reopen stale dependents. Continue independent work only.
