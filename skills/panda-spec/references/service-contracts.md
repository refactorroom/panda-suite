# Service contracts

Record alternatives, consequences and recovery for each decision. Example for
one trusted caller creating orders in one currency.

- Keep additive changes on one route. A rename breaks strict readers, so
  POST /v1/orders uses `cents` and /v2/orders uses `amount_minor`. Map both
  to positive integer minor units. Reject invalid bodies with 422.
- A lookup alone races. Enforce unique order IDs and unique Idempotency-Key
  receipts. Commit both together or roll back. Replay the original 201 for
  the same ID and amount after a lost reply. Return 409 on changed payload
  or another key claiming the ID. Define caller scope and retry retention.
  External effects need separate delivery guarantees.
- Prefer a direct rename only with coordinated downtime. Otherwise expand,
  dual write, backfill in restartable batches and compare IDs, counts and
  amounts. Halt on drift. Switch reads while rollback still works. Drop the
  old field only after clients drain and restore is proven. Freeze writes
  across backup and recovery or reconcile later writes.
