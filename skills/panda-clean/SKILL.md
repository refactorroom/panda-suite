---
name: panda-clean
description: Explicit invocation only. Preview and clear development tool caches or explicitly requested generated files. Use for cache cleanup, freeing local build space, or choosing what to clean. Excludes code cleanup, Git history and task archival.
metadata:
  invocation_mode: user-only
  profile: full
  token_budget: "1900"
  capabilities: clean
---

# Panda Clean

## Choose the scope

- For “clean” alone, ask what to clean. Offer project caches, a named tool,
  or a specific generated directory. Wait for the answer.
- For “clean cache” without a tool, inspect the current project read-only
  for relevant tools and cache locations. Offer choices and wait, even if
  there is only one match. If nothing is identifiable, ask which tool or
  project to inspect. Avoid scanning the entire machine.
- When the user names a tool, stay within it. Split distinct caches and
  project versus shared scopes into separate choices. A direct request to
  clear a single unambiguous target already selects it.
- For other cleanup, stay within the explicitly requested generated files.
  Preview, estimate and list requests always end before removal.

## Present the choices

Use manifests, tool settings and read-only inspection to verify each target.
Show a numbered list with tool, cache purpose, resolved path or tool-managed
scope, estimated size if available, and consequence such as rebuilding or
downloading again. Flag shared caches and offline risks. Mark unknown sizes
honestly. Keep unverified targets out of the selectable list.

Ask which numbers to clear, allowing multiple choices or cancel. Select
nothing by default. Silence or an ambiguous reply leaves everything intact.
Bind numbers to the displayed targets. A clear selection authorizes those
items alone for a cleanup request. For a preview-only request, wait for an
explicit instruction to clean.

## Clear and verify

Recheck each selected target and its ownership before removal. Skip changed
paths, symlink escapes, active writes and uncertain contents. A name like
`cache` or an ignore rule alone proves nothing. Protect source, credentials,
installed dependencies, lockfiles, user data and persistent volumes.

Prefer the tool's documented cleanup operation when its effects fit the
selection. If it would also clear another cache, stop and explain the extra
scope. Never substitute a broad prune, elevated privileges or a directory
wildcard. Only remove files directly within a verified, disposable target
when the exact operation is safe.

Inspect again and report cleared, skipped and failed items separately.
Distinguish measured space reclaimed from estimates. Report any rebuild
or download needed next. Never promise that deleted contents can be restored.
