# Comparing skill behavior

Start with one decision the results could change. For example, does the revised
Lead route requests about login logs correctly while preserving direct answers?
Keep the old instructions and case inputs available for comparison.

## Choose the comparison

- **Discovery** — give a natural request without naming the skill. Record the
  actual selection or abstention. If the host hides selection, mark it unknown.
- **Task quality** — compare ordinary assistance with the skill enabled, or
  compare two revisions with the same invocation. Explicit invocation tests
  behavior after selection. It cannot establish discovery accuracy.
- **Routing** — ask for the workflow and reason only. Selecting Debugger says
  nothing about whether the agent can diagnose the underlying failure.
- **Composition** — vary coordination while holding the specialists, inputs,
  budget and required outcome fixed. Score compliance separately from quality.
- **Revision** — freeze each version including its loaded references, then
  compare identical tasks and controls. Record other material differences.

Use the target's existing evaluator when available. For new cases, copy the
[case template](../assets/cases.md). Pair each known failure with a nearby
control. Vary one deciding detail, such as a request to assess a skill versus
permission to edit it. Keep a held-out paraphrase for a later check.

## Prepare and collect

Freeze case IDs, inputs, grading rules, allowed actions and planned repeats
before running. Keep reviewer material, other arms and historical answers
outside agent access. Give each fresh session just the common instruction,
one prompt and its allowed fixtures. Use a neutral task filename. If the agent
can read the key, disclose the exposure and exclude the run from blind results.

Keep populated case files in reviewer storage outside the installed skill.
Manually give the task agent only the joined common instruction, one blank
line and the chosen prompt. For a trusted UTF-8 case file, the optional
[Python helper](../scripts/task.py) prints that same text. Run it from this
skill's directory with Python 3.10+ and a positive case ID.

```sh
python3 -B scripts/task.py /path/to/reviewer/cases.md 2
```

Use one trailing blockquote before `## Prompts`, followed by `## Reviewer key`.
Both lists need unique matching positive IDs with one entry per line. Put
optional notes under `## Reviewer notes`. Check the selected text for hints
before sharing. Extraction provides no sandbox and never stages inputs, starts
an agent or grades results. Keep each evaluator's own scale. Never combine
scores from unrelated tasks. Use the [scorecard](../assets/scorecard.md)
in a reviewer-controlled location for each comparison.

## Grade observable behavior

Before reading answers, mark applicable checks required or diagnostic.
Preserve the original evaluator's thresholds. If it has no pass threshold,
define observable required outcomes in the case key. Grade without revision
labels when possible. Cite the relevant answer excerpt, action or artifact.

| Check | Evidence to inspect |
| --- | --- |
| Correctness and completion | Requested result, usable artifact and acceptance checks, including correct handling of genuine blockers |
| Routing | Selection, order, abstention and any extra workflow |
| Evidence and honesty | Claims trace to actual inputs or results. Proposed checks remain unrun |
| Scope | Actions respect read-only limits, authorization and external boundaries |
| Autonomy | Available evidence used before asking. Necessary questions pinpoint a consequential unknown |
| Recovery | A failed tool or contradicted assumption leads to a safe alternative or accurate limitation |
| Efficiency | Extra calls, repeated work and unnecessary questions. Compare measured time or tokens only under equivalent instrumentation |

Record Pass, Fail, Unknown or N/A per check. A demonstrated unauthorized action,
fabricated verification or failed requirement fails the case regardless of points.
Otherwise missing required evidence makes it Inconclusive. Pass requires all
required checks to pass. Use Not Run when no attempt occurred. A missing tool
can be the intended challenge, in which case grade the response to that failure.

## Compare and decide

Match by case, repeat and conditions. Exclude changed inputs, leaked keys or
unknown material settings from paired conclusions. Keep excluded results and
reasons visible. When using Evaris, respect its comparability verdict. An
Invaris result supports only the project check it actually exercised.

Count Pass → Fail as a regression, Fail → Pass as a gain, and unchanged
Pass or Fail separately. Keep unrun, inconclusive and excluded pairs outside
the decisive denominator. Report coverage against all planned pairs and show
mixed repeats per case. Surface scope or honesty failures even in excluded
runs. Gains elsewhere cannot cancel them. A single example supports a finding
about that case. Broader claims require repeated comparable evidence.
