# Branches, history and recovery

Follow local branch policy. Check upstream, detached/unborn state, base SHA
and worktree occupancy. Preserve edits before switching. For an authorized
parallel or modifying worker use a fresh branch and worktree from that SHA.
Reject collisions or drift. Remove only approved, owned, finished, clean
worktrees merged into verified history. Retain live or uncertain work.

Before rewriting or cleanup inspect status, graph, reflog, publication and
range. Record original revisions. If loss is possible, preserve a backup
ref plus index, edits and untracked content. Never stash, reset, clean
or discard automatically. Prefer revert for shared history. Require explicit
permission for amend, published rewrites, ref deletion and destructive cleanup.
Keep unknown publication uncertain. Use reflog to identify lost commits and
recover separately before resetting.

For an authorized push, confirm remote identity, branch, target and current state.
Use explicit refs. Force-push requires explicit rewrite permission; prefer a lease
against a verified expected remote revision, and stop on a lease rejection to
inspect concurrent work. Never escalate a rejected push to unconditional force.
After a timeout or error, inspect the actual remote ref before retrying.

Tagging and publishing a release are separate actions from committing. When both
are authorized, verify version sources, checks, release notes, tag target and tag
availability first. Do not move an existing release tag silently. Publish only
the intended ref/assets and verify the remote tag and resulting release URL.
