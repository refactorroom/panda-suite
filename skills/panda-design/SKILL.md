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

Never start a protocol or coordinator. Under active PANDA-ADLC make no full-work source or test edits without user approval of Gates 1 and 2 for this scope and revision. If missing, stop and ask the user to select Lead. In Phase 4 send Craft revision-bound rendered evidence and gaps. Under PANDA-LOOP return attempt IDs, observations and blockers to the current owner.

## Discover and freeze

Inspect instructions, package boundaries, lockfile, types, providers, imports, local edits, styles, tests and approved visuals. Cite paths. Resolve ambiguity before edits. Never install libraries, execute input strings or share code, captures or designs externally without permission.

Prefer caller or package .panda-suite/design/contract.json over examples. Flag requirements, safety, correctness and accessibility conflicts. Draft in memory until authorized. Freeze criteria using [contracts](assets/contracts/README.md) and assets/contracts/example/contract.json.

## Load selectively

- Match validated IDs under [languages](references/languages/) and [foundations](references/foundations/README.md). Check hierarchy, alignment, spacing, density, type and decoration with real content.
- Use [flows](references/workflows/ux/README.md) and the matching [pattern](references/patterns/index.json). Plan completion and recovery before layout. Preserve behavior, permissions and APIs.
- Review any rendered HTML through native semantics, keyboard, narrow and wide captures and accessibility trees. Choose [form](references/components/form.md) or [table](references/components/table.md).
- Only for [React](references/adapters/react/README.md) load detected [Next.js](references/adapters/next/README.md), [Vite](references/adapters/vite/README.md), [shadcn/ui](references/adapters/shadcn/README.md) or [MUI](references/adapters/mui/README.md) guidance. Otherwise use project primitives.
- For [migration](references/workflows/migration/README.md) verify parity. See [examples](references/workflows/examples/README.md) for invocations.

## Verify and report

For supported contracts run Node 20+ here with absolute paths. Check before edits. Resolve scenarios. Follow [validation](references/workflows/validation/README.md) for evidence, scoring and bounded repair.

```sh
node scripts/harness.mjs check --contract "$CONTRACT"
node scripts/harness.mjs resolve --contract "$CONTRACT"
node scripts/harness.mjs evaluate --contract "$CONTRACT" --evidence "$EVIDENCE"
```

Report scope, language, adapter, decisions, changed paths, checks and exits, score, findings, risks and repair count. Separate fixture evidence, live automation and human review. Missing evidence is unverified.
