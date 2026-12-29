# Local operations

Author only requested files. Preview infrastructure changes offline.
No live apply, publication or deployment.

- Container — pin the base, minimize the build context, exclude secrets,
  run as non-root and bound resources. Check readiness on the built artifact.
- Infrastructure — separate environments and state. Limit ingress, mounts
  and writer identities. Validate a local plan and its rollback.
- CI — pin tools, isolate untrusted input and default to read-only access.
  Reject leaked secrets or excess grants before running. Cap attempts and
  timeouts. Retry only safe transient failures. Require known health and
  a tested rollback before promotion.
- Approved upgrade — save manifest, lock and working build. Use trusted
  local packages offline with scripts disabled. Compare resolved direct and
  transitive changes, notices and runtime compatibility. Rebuild and test
  consumers. On failure restore the saved inputs, rebuild and replay.
