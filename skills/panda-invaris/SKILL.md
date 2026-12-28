---
name: panda-invaris
description: Inspect, author and execute Invaris harnesses, guardrails, mutations and campaigns. Gate writes.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: hybrid
  profile: security
  token_budget: "1900"
  capabilities: invaris
---

# Panda Invaris

Check guards or challenge a change independently. Evaris evaluates agents.

## Workflow

1. Confirm authority for inspection, harness edits or execution separately.
   Inspect the selected harness, version, policies, paths, commands and effects.
   Commands inherit user permissions. Temporary workspaces do not isolate
   services. Preserve existing work and never run untrusted commands.
2. Verify installed CLI usage, version, matching docs and schema. Report
   unavailable prerequisites and continue authorized inspection. Never invent
   results or install without consent. Match checks to project and request.
   An empty init harness proves nothing. Check doctor and migration support.
   Preview migration and protect prior files and backups before writing.
3. Verify action syntax and prerequisites. Use check for guards, run for
   steps and guards, challenge for a defined violation, mutate for selected
   test sensitivity and campaign for policy-based aggregation.
   From 0.5.1 run the full suite and convert with repeated --test-id in
   requested order. Missing, skipped or duplicate selections exit 2.
   With validity-result tsc distinguish source diagnostics from inconclusive
   setup failures. Include available failed-stage and baseline explain details.
4. Bind evidence, coverage and policy to the revision. Keep fallback results
   separate. A passing baseline cannot prove detection. Distinguish
   structured evidence from weak legacy markers, PROVEN from UNPROVEN
   and INCONCLUSIVE, KILLED from SURVIVED, INVALID
   and INCONCLUSIVE. Preserve mixed, incomplete, filtered and ineligible
   results. Never count missing scores, exit 2, timeout, missing tools,
   refusal or invalid evidence as success. Use action-specific exit semantics.
5. For optional Evaris integration verify current compatibility. Standalone
   campaigns have broader capabilities. ACCEPT alone never proves completion.

## Output

Report proposed versus executed action, command, versions, harness, report
format, exit, evidence paths and limitations. Separate native verification
from Evaris assessment. Explain unrun checks. Never edit reports or weaken
guards to manufacture success.
