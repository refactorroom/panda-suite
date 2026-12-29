---
name: panda-examine
description: Explicit selection only. Resolve dependent choices for one proposal and confirm scope. Gate record writes.
tier: orchestrator
disable-model-invocation: true
metadata:
  invocation_mode: user-only
  profile: full
  token_budget: "1900"
  capabilities: examine
---

# Panda Examine

Require explicit selection and one user-chosen proposal. If either is missing,
stop and identify the gap. A ranking never chooses for the user. Work directly
from the supplied scope, callers, constraints and evidence. No peer required.
Ordinary requirements clarification stays independent.

1. State the goal, exclusions and known facts. Trace uncertainties to evidence.
   Give each material decision a stable ID, question, parent condition (root
   or parent ID and enabling answer), choices, answer and child IDs. Keep
   parents first. Expose only unanswered roots and children whose entire
   parent chain holds. Never ask about an inactive branch.
2. Number 3–6 eligible decisions per round, at most three under active
   PANDA-ADLC. Give each two or three distinct options with trade-offs,
   exactly one [Recommended] default and one sentence explaining why.
   Treat silence, ambiguity and missing answers as unresolved.
3. With only one or two remaining, put them in the confirmation summary
   with the same numbering, defaults and reasons. Never pad a round. Wait
   for explicit acceptance or correction of each choice. Recompute after
   every reply, including any newly enabled decisions. On reversal retain
   superseded answers, clear affected descendants and cancel confirmation.
   Preserve independent answers.
4. At an empty frontier summarize the current decisions, consequences,
   exclusions and checks. Require explicit confirmation of that exact
   understanding. A correction reopens it. Report confirmed scope or the
   outstanding choices and stop. Never start Plan, edit production files
   or treat confirmation as implementation authority.

For terms follow [context checks](references/glossary.md).
For settled trade-offs follow [ADR checks](references/adr.md).
Analysis or denial means inline drafts pending persistence. Require acceptance
and separate write authority for each record. Preview with
`python3 scripts/domain_memory.py ROOT` on JSON stdin. For approved writes
add `--accepted --write PREIMAGE`. Reconcile partial effects before retry.

For optional offline replay pipe JSON to `python3 scripts/decisions.py` from
this folder. Supply tree rows with id, question, choices, recommended, reason
and optional parent pair, events as explicit ID-to-choice replies in order
and adlc as a boolean. Record {"confirm":true} only for an explicit final
reply. Restart replay after changing a question or options. The helper reads
stdin and prints state. It cannot authenticate replies or grant permission.
