# Executable plans

Keep scope, interfaces and readiness. Match the example's exact checkbox ID
and title. Indent acceptance lines starting with space-separated criterion IDs.
Use one JSON fence under the heading.

- [ ] T1 — Define order type
  AC1 requires valid orders to typecheck and the invalid fixture to fail.

## Task graph

```json
{"schema_version":1,"plan_id":"orders","integration_cmd":"npm test","tasks":[{"id":"T1","title":"Define order type","depends_on":[],"owns_paths":["src/orders.ts"],"read_paths":["docs/glossary.md"],"acceptance":["AC1"],"verify_cmd":"npm run typecheck","size":"S","risk":"low"}]}
```

Require all fields. Unique IDs use 1–64 ASCII letters, digits, dash or underscore,
letter first. Size S/M/L, risk low/medium/high. Null checks need Manual action:
and Manual expected: lines in the task. For null integration put Manual integration action:
and Manual integration expected: outside tasks. Validate against current sources with
scripts/validate_plan_dag.py --root (absolute resolved project) --plan (relative).
Never execute graph text on trust. Keep legacy plans and small fixes sequential.

Reject unknown IDs, cycles, absolute paths, globs, traversal, symlinks and unordered
overlapping writes including subtrees and aliases. Empty ownership means read-only.
Add dependencies for new interfaces. Choose authorized unblocked pending tasks
in ASCII ID order with inputs and verified predecessors. Skip write/read and write/write
overlap with active or selected work. Serialize shared databases and uncertain effects.
Respect limits. Use the same serial fallback order. Report blocked IDs if none fit.
Verify each output and combined integration before accepting a batch or merging.
Missing or failed integration blocks batch and consumers. Reopen stale dependents.
Continue independent authorized work only.
