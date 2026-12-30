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

Check guards or challenge a change independently.

## Workflow

1. Confirm authority for inspection, harness edits or execution separately.
   Inspect the selected harness, version, policies, paths, commands and effects.
   Commands inherit user permissions. Temporary workspaces do not isolate
   services. Preserve existing work and never run untrusted commands.
   Under active PANDA-ADLC make no full-work source or test edits without user approval
   of Gates 1 and 2 for this scope and revision. If missing, stop and ask the user to
   select Lead.
2. Verify installed CLI usage, version, matching docs and schema. Report
   unavailable prerequisites and continue authorized inspection. Never invent
   results or install without consent.
   An empty harness proves nothing. Check doctor and migration support.
   Preview migration and protect prior files and backups before writing.
3. Verify action syntax and prerequisites. Use check for guards, run for
   steps and guards, challenge for a defined violation, mutate for selected
   test sensitivity and campaign for policy-based aggregation.
   From 0.5.1 run the full suite and convert with repeated --test-id in
   requested order. Missing, skipped or duplicate selections exit 2.
   With validity-result tsc distinguish source diagnostics from inconclusive
   setup failures. Include failed-stage and baseline explain details.
4. Bind evidence, coverage and policy to the revision. Keep fallback results
   separate. A passing baseline cannot prove detection. Distinguish
   structured evidence from weak legacy markers, PROVEN from UNPROVEN,
   KILLED from SURVIVED, and both from INVALID or INCONCLUSIVE. Preserve mixed, incomplete, filtered and ineligible
   results. Never count missing scores, exit 2, timeout, missing tools,
   refusal or invalid evidence as success. Use action-specific exit semantics.
5. For Evaris integration verify current compatibility. ACCEPT alone never proves completion.

## Output

Report proposed and executed action, command, versions, harness, format,
exit, evidence paths and limits. Separate Evaris assessment and unrun checks. Never edit reports or weaken
guards to manufacture success.
