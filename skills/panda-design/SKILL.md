---
name: panda-design
description: Design and audit frontend UI, UX flows, React components, shadcn/ui and MUI. Check accessibility. Exclude standalone logos, teaching and generic debugging. Gate writes.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: hybrid
  profile: full
  token_budget: "1900"
  capabilities: design
---

# Panda Design

Identify user, task, scope and evidence via the [mode guide](references/workflows/routing/README.md). Modes grant no authority. Discovery, planning, audit and validation stay read-only.

Never start a protocol or coordinator. Under active, not quoted, PANDA-ADLC or PANDA-LOOP make no feature, migration, public API, substantial multi-file or high-risk edits without user-approved Gates 1 and 2 for this scope and revision. If missing, stop and ask the user to select Lead. In Phase 4 send Craft revision-bound rendered evidence and gaps. Under PANDA-LOOP return attempt IDs, observations and blockers to the owner. Preserve gates and permissions.

## Discover and freeze

Inspect instructions, package boundaries, lockfile, types, providers, imports, local edits, styles, tests and approved visuals. Cite paths. Resolve ambiguity before edits. Never install libraries, execute input strings or share code, captures or designs externally without permission.

Prefer caller or package .panda-suite/design/contract.json over examples. Flag requirements, safety, correctness and accessibility conflicts. Draft in memory until authorized. Freeze criteria using [contracts](assets/contracts/README.md).

## Load selectively

- Match validated IDs under [languages](references/languages/) and [foundations](references/foundations/README.md). Justify style independently of kits. Check hierarchy, alignment, spacing, density, type and decoration with real content.
- Use [flows](references/workflows/ux/README.md) and matching [pattern](references/patterns/index.json). Plan completion and recovery before layout. Preserve behavior, permissions and APIs.
- Review any rendered HTML through native semantics, keyboard, narrow and wide captures and accessibility trees. Choose [form](references/components/form.md) or [table](references/components/table.md).
- Only for [React](references/adapters/react/README.md) load detected [Next.js](references/adapters/next/README.md), [Vite](references/adapters/vite/README.md), [shadcn/ui](references/adapters/shadcn/README.md) or [MUI](references/adapters/mui/README.md) guidance. Else use project primitives.
- For [migration](references/workflows/migration/README.md) verify parity. See [examples](references/workflows/examples/README.md).

## Verify and report

Run Node 20+ here with absolute paths. Check before edits. Follow [validation](references/workflows/validation/README.md) for scoring and bounded repair.

```sh
node scripts/harness.mjs check --contract "$C"
node scripts/harness.mjs resolve --contract "$C"
node scripts/harness.mjs evaluate --contract "$C" --evidence "$E"
```

Report scope, language, adapter, decisions, changed paths, checks and exits, score, findings, risks and repair count. Separate fixtures, live automation and human review. Missing evidence is unverified. Isolated components certify no workflow.
