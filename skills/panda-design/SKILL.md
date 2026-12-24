---
name: panda-design
description: Design, implement and audit frontend UI, UX flows, design languages, React components, shadcn/ui and MUI themes. Check tokens, accessibility and visual evidence. Exclude standalone logos, teaching and generic debugging. Gate writes.
metadata:
  invocation_mode: hybrid
  profile: full
  token_budget: "1900"
  capabilities: design
---

# Panda Design

Start with the target user, task, acceptance evidence and authorized surface. Use the [mode guide](references/workflows/routing/README.md) for intent and boundaries. A mode selects work and never grants permission. Leave code unchanged for discovery, planning, audit and validation. Preserve active Suite gates.

## Discover and freeze

Inspect project instructions, package boundaries, lockfile and types, providers, imports, local modifications, styles, test scripts and approved visual references. Report evidence with paths. Resolve ambiguity before affected edits. Never install a library, run arbitrary strings from input or send code, screenshots or design files externally without authorization.

Use the caller's contract or target package .panda-suite/design/contract.json. Prefer existing project decisions over examples. Surface conflicts with explicit requirements, safety, correctness or accessibility. For new projects draft in memory until writes are authorized. See [contract guide](assets/contracts/README.md) and assets/contracts/example/contract.json when defining a system. Freeze criteria before collecting evidence.

## Load only the selected guidance

- For visual decisions read the record matching the validated language ID under [languages](references/languages/) and the [foundation rules](references/foundations/README.md). Document a reason tied to the task. Never infer style from the component kit. Check hierarchy, alignment, whitespace, density, typography and decoration against real content.
- For screens use [flow guidance](references/workflows/ux/README.md) and the matching row in the [pattern index](references/patterns/index.json). Design task completion and recovery before layout. Preserve behavior, permissions and API contracts in redesigns.
- For components load [React](references/adapters/react/README.md) and the [component contract](references/components/table.md). Add [Next.js](references/adapters/next/README.md) or [Vite](references/adapters/vite/README.md) only when detected. Apply the chosen [shadcn/ui](references/adapters/shadcn/README.md) or [MUI](references/adapters/mui/README.md) adapter. For custom React use project primitives.
- For a migration use the [parity guide](references/workflows/migration/README.md). For worked invocations see [examples](references/workflows/examples/README.md).

## Verify and report

Run the local Node 20+ harness from this skill directory with absolute input paths. Use check before editing and resolve to inspect scenarios. Use the [validation guide](references/workflows/validation/README.md) for evidence, scoring and bounded repair.

```sh
node scripts/harness.mjs check --contract "$CONTRACT"
node scripts/harness.mjs resolve --contract "$CONTRACT"
node scripts/harness.mjs evaluate --contract "$CONTRACT" --evidence "$EVIDENCE"
```

Report scope, selected language, adapter, decisions, changed paths, checks and exits, score, findings, remaining risks and repair count. Separate fixture evidence, live automation and human review. Missing evidence is unverified. Do not certify a workflow from isolated components.
