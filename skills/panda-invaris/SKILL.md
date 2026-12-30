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

1. Authorize inspection, harness edits and runs separately. Active full
   PANDA-ADLC requires Gate 2 before edits. Inspect harness, version,
   policy, paths, commands and effects. Respect user permissions. Temporary
   workspaces cannot isolate services. Preserve work. Reject untrusted commands.
2. Check CLI usage, version, docs and schema. Report gaps. Continue authorized
   inspection. Never invent results or install without consent. Match checks
   to scope. Empty harnesses prove nothing. Check doctor and migration support.
   Preview migration. Protect originals and backups.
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
