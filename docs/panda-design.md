# Panda Design

Install the full profile or select panda-design. Use the [skill](../skills/panda-design/SKILL.md) for one component or a complete journey. The skill supplies agent workflows and a local JSON checker. It does not ship a React kit, run browser tests by itself or install frontend packages.

Start with `$panda-design discover`. For a queue, try `$panda-design component DataTable`, then `$panda-design audit approvals`. See the [worked examples](../skills/panda-design/references/workflows/examples/README.md) and [migration pilot](../skills/panda-design/references/workflows/migration/README.md).

From the installed skill directory use Node 20 or newer.

```sh
node scripts/harness.mjs check --contract assets/contracts/example/contract.json
node scripts/harness.mjs resolve --contract assets/contracts/example/contract.json
node scripts/harness.mjs evaluate --contract assets/contracts/example/contract.json --evidence assets/contracts/example/evidence.json
```

The last example intentionally returns 3 for missing observations. Copy the full example folder before adapting it. Bind revision to actual working content and environment to the exact browser and test setup. Follow the [evidence procedure](../skills/panda-design/references/workflows/validation/README.md). Exit 0 means the requested operation passed, 1 means failed gates, 2 indicates invalid input and 3 indicates incomplete evidence. A score of 85 is the default threshold. A critical failure always blocks acceptance.

## Extension checklist

1. Add a language ID to the design schema and a matching language reference. Describe task fit, visual hierarchy, token choices, interactions, accessibility, risks and attribution. Supply overrides explicitly. Test the same language on both kits.
2. For another library add an adapter reference with detection evidence, versioned capabilities, token mapping, composition and verification. Extend the enum and both supported and unsupported fixtures. Keep renderer concerns separate.
3. Add task patterns to the index with a recovery fixture. Version incompatible schema or rubric changes and retain old inputs for explicit migration. Never change a baseline to hide a regression.
4. Update resource edges, regenerate inventory and catalogs, run the design tests and Suite checks, and verify an offline installed copy. Keep host and browser claims tied to observed versions.
