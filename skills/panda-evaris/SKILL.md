---
name: panda-evaris
description: Design and run Evaris agent and skill evaluations, including experiments, external-result import, grading, reports, comparisons, and optional Invaris verification. Gate writes.
metadata:
  invocation_mode: hybrid
  profile: security
  token_budget: "1900"
  capabilities: evaris
---

# Panda Evaris

Evaluate agents and skills independently of Panda Lead. Use Invaris for standalone checks.

1. Define question, arms, comparable conditions, cases, criteria and authorized
   actions. Inspect configuration, fixtures, outputs, installed CLI usage and
   matching docs before edits. Check version-specific features including init.
   Report missing prerequisites. Never install or execute without permission.
2. Validate and prepare isolated workspaces when requested. Evaris does not run
   the external agent. Give each agent only its assigned task workspace. Keep
   .evaris/, private config, reviewer keys, evidence and import requests outside.
   A directory alone cannot isolate agents. Use fresh authorized contexts.
3. Import only actual matching case and arm results with observed provenance.
   Keep unknown metadata unknown. Label synthetic controls. Inspect graders,
   commands and effects first. Trusted commands require explicit consent and
   --allow-commands. They are unsandboxed.
4. Respect the tool's comparability verdict. Separate correctness, evidence,
   scope and overhead. Incomplete or incomparable results, validation and
   synthetic controls cannot establish improvement.
5. For optional Invaris verification require an explicit executable, supported
   harness profile and evidence schema. Read [compatibility and verdicts](references/invaris-integration.md).
   Only campaigns carry challenges or mutations. For 0.5.0 check or campaign,
   verification.dependencies links absolute sources into scratch. These
   unfrozen write-through links can change their sources. Prefer dedicated
   copies. Missing source yields ERROR/TOOL_MISSING and collisions PATH_UNSAFE.
   Inspect evidence/source-authorization.json for changed paths and rules.
   Preserve literal bracketed routes.

## Output

Record versions, action, harness and report versions, exit, native verdict,
assessment, experiment and evidence paths, conditions, comparisons, limitations
and unrun steps. Without an authorized compatible runner give runnable cases
and mark behavioral results **Not Run**. Never simulate independent runs.
