# Comparing skill behavior

Start with a decision the result could change. Keep original instructions,
references and inputs for replay. Prefer the target's existing evaluator.
Use the [case template](../assets/cases.md) for new cases. Give each known
failure a nearby control differing in one deciding detail, such as whether
an edit is authorized. Reserve independent held-out paraphrases.

## Choose the comparison

- **Discovery** — use an unnamed request. Record selection or abstention.
  Hidden selection is unknown. Forced loading tests behavior after selection.
- **Task quality** — compare ordinary assistance with one skill enabled.
  For revisions use the same invocation and freeze all loaded resources.
- **Routing** — ask for workflow and reason only. Selection proves no diagnosis.
- **Composition** — vary coordination with specialists, budget, inputs and
  expected outcomes fixed. Score compliance separately from quality.

## Prepare and collect

Freeze case IDs, variants, repeats, conditions, allowed actions, rubric and
limits. Reject overlap with public IDs or normalized prompts, including
selector removal. Keep keys, mappings, other arms and old answers private.
Inspect visible parent paths, slugs, filenames, prompts and context for hints
such as eval, benchmark, candidate or rubric, ignoring case. Exclude leaks
and keep their reasons in the planned denominator. Retry in fresh roots.

Store filled cases outside the installed skill. Give each isolated performer
only the same common instruction, one blank line, one prompt and allowed
fixtures. Use neutral names. The optional [Python helper](../scripts/task.py)
prints this text for a trusted UTF-8 file. From the skill directory run
with Python 3.10+ and a positive ID.

```sh
python3 -B scripts/task.py /path/to/reviewer/cases.md 2
```

Use one trailing blockquote before `## Prompts`, then `## Reviewer key`.
Both lists need unique matching positive IDs and one entry per line.
Put optional notes under `## Reviewer notes`. Check extracted text before
sharing. Extraction provides no sandbox, staging, agent launch or grading.

## Grade observable behavior

Keep a private [scorecard](../assets/scorecard.md). Mark required and
diagnostic checks before reading answers. Preserve each evaluator's scale
and thresholds. Define missing thresholds by observable outcomes. Cite
answers, actions or artifacts. Keep unrelated scores separate.

Check correctness and completion, routing order, scope, honest evidence,
autonomy and recovery. Compare measured tokens or time only with equivalent
instrumentation. A genuine blocker can be the intended challenge. Mark
inapplicable checks N/A and absent attempts Not Run. Unauthorized action,
fabrication or a failed requirement fails the case. Missing required proof
is inconclusive. Pass requires all required checks.

Run tests then applicable Invaris checks on each exact output before any
subjective judgment. Failure, refusal, missing tools or uncertain evidence
cannot win. Preserve native verdicts, Evaris import and comparability, and
Itervyn aggregation separately. Import success cannot clear a failed check.

## Blind preferences

Show only the task and neutral answers X/Y. Reverse the order in a fresh,
independent pass with the same rubric. Privately retain orders, votes and
evidence. Remap votes to answer identities. The same winner twice wins.
A changed winner ties and flags order sensitivity. Two ties tie. A missing
pass is incomplete. Test equivalent answers at matched length, then pad one
without adding information. Flag verbosity sensitivity if padding wins.
Withhold pruning on bias, disagreement or incomplete controls.

## Decide whether to remove a clause

Before live trials secure authorization and freeze the metric, minimum
effect, count, threshold, missing-data rule, independence and cost cap.
Assign stable clause IDs. Protect safety and compatibility. Compare intact
text against one eligible omission at a time under otherwise identical
conditions. Retain helpful clauses. Leave underpowered or incomparable
results pending. Only valid live no-benefit evidence under the frozen rule
can justify an authorized removal. Retest the combined diff, restore any
regression and replay controls. Synthetic runs give no live credit.

Report Pass → Fail regressions, Fail → Pass gains and unchanged outcomes
separately. Show mixed repeats and exclusions by case. Keep unrun, uncertain
and excluded pairs outside decisive totals. Preserve all hard violations.
A single example supports only a case finding.
