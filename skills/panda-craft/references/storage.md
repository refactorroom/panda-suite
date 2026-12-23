# Storage reminders

On each Craft task with permitted local access, check existing project
`.panda-suite/` and home `~/.panda-suite/` sizes and free space on their
volumes. Use read-only metadata, avoid following links or counting shared
paths twice, and keep private names out of reports. Check again before
large writes and after substantial growth. Respect user limits. If a
measurement is unavailable, say which one is unknown.

Warn the user promptly when either directory reaches 1 GiB, a containing
volume reaches 90% usage, or planned writes risk exhausting available space.
Use user-defined thresholds when supplied. Report sizes separately, free
space and the largest contributors. Combine unchanged warnings within a task.
These are reminders, not automatic cleanup or execution gates.

Offer a cleanup preview for completed tasks in either location. Verify
completion and check dependencies, manifests, retention and holds first.
List only confirmed disposable caches or reproducible scratch data with
estimated savings. Treat backups, registers, approvals, evidence, recovery
material and active or uncertain data as protected. If nothing qualifies,
say so. Require explicit approval of the exact cleanup scope before removal.
Recheck targets before acting and verify remaining evidence and disk usage
afterward. A storage warning alone never authorizes deletion.
