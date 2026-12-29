# Pre-commit inspection

Review the final scoped diff, intended untracked files and existing staging.
Preserve unrelated hunks. Read-only review never stages or writes objects.
Only stage authorized paths or hunks. Avoid blind `git add .`.

Check paths, ignore rules, sizes and contents. For unignored generated,
local, cache, build, data or environment files explain why and require
file-specific confirmation before inclusion, even if tracked or staged.
Never stage or force-add pending files.
Above 10 MiB report path and size and require explicit user confirmation
naming the file. Smaller files still need inspection.

Never stage or commit secrets or credentials. Report only path and type.
Pause on uncertain sensitive files and ask for explicit path-specific
confirmation. Permission cannot make secrets safe. Redact findings, remote
URLs and configuration. Disclose scan limits.

Before an authorized commit inspect the entire staged patch against scope.

```sh
git diff --cached --binary --full-index --no-color --no-ext-diff --no-textconv --no-renames --no-relative --ignore-submodules=none HEAD --
```

Include modes and deletions. Test staged bytes in isolation when staging is partial.
An unstaged fix proves nothing about the index. Pin HEAD, patch and staged
tree (`git write-tree`). Immediately before commit recompare all three.
For existing HEAD, optional `scripts/inspect_index.py` compares those pins.
For unborn branches inspect all staged entries against the empty tree.
Stop on drift, missing proof or conflicts. Reinspect and reverify.
Keep hooks enabled. Diagnose failures before bounded retry. Verify the
committed parent, patch and tree afterward.
