# Bounded invariant checks

Define finite states, initial conditions, enabled actions and a safety
invariant. State assumptions, depth limit and distinct state cap up front.
No solver needed.

## Lease example (depth 6, at most 32 states)

Start with no lease, tokens A=B=0 and no write. Each client can acquire once
while free. Grant the next token (1 then 2), clearing this grant's write record. Expiry
frees the lease but leaves client tokens intact. During a lease either
holder can retry. Fence writes at storage. Every accepted write must carry
the latest token.

1. Check the initial state. Search breadth-first in a fixed action order.
   For each unseen state save its first predecessor and action, check the
   invariant and queue it. Count the initial state at depth zero.
2. Reverse the failure path and replay from scratch.
   Check all shorter schedules. With fencing disabled a shortest violation
   is grant A → expire → grant B → write A. Restore fencing and verify
   rejection and a successful write by B.
3. Report states checked, deepest level, limits and any witness. Only an
   exhausted queue with no omitted states supports a bounded pass. A cutoff,
   interruption or missing tooling is incomplete. Limit claims to this model.
   Keep runtime proof on the real surface.
