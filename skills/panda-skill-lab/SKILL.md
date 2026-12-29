---
name: panda-skill-lab
description: Improve Agent Skills, evaluate routing and compare reusable benchmarks, host compatibility and overhead. Gate writes.
tier: discipline
disable-model-invocation: false
metadata:
  invocation_mode: hybrid
  profile: full
  token_budget: "1900"
  capabilities: skill-lab
---

# Panda Skill Lab

Assess whether instructions solve a distinct problem and improve work.
Ordinary features, code explanations and one-off debugging rarely need skill
development. Prefer an existing skill or reference unless a separate trigger
adds demonstrated value.

## Inputs and workflow

Use the target task, current skill if any, repository/host constraints, examples,
and observed failure evidence. Inspect relevant skills and evaluation artifacts
before designing changes. Missing access or model settings must remain visible.

For benchmark design or comparison, use the [benchmark guide](references/benchmark.md)
and reuse the target skill's cases and grading rules. For a focused review or
edit, check the affected behavior without requiring a benchmark. Suggest
`panda-evaris` for requested Evaris experiments and `panda-invaris` for requested
project harness checks. Neither is required for a manual comparison.

1. **Define the problem.** Identify what normal agent behavior gets wrong, why
   it matters, and observable success criteria. Separate a hypothesized failure
   from one actually seen. Check overlap with existing capabilities.
   Inspect current instructions as well as historical failures: a recorded defect
   may already have a correction. Prefer evaluating that correction over adding
   another restatement. Match idea exploration, evaluation, and artifact creation
   to the user's requested outcome.
2. **Define the contract.** Specify name, capability/trigger description,
   non-triggers, inputs, workflow, outputs, permission boundaries, and evaluation
   criteria. Verify current format against the
   [Agent Skills specification](https://agentskills.io/specification) and the
   target host's actual discovery mechanism. Format validity alone proves neither
   host compatibility nor correct behavior.
3. **Design minimally.** Keep instructions concise and independently usable.
   Use skill-local references only for conditional detail. Preserve upstream
   attribution and scope. Avoid repeating global rules, adding a runtime, or
   assuming programmatic skill invocation. Skill creation requests authorize the
   scoped artifact; review/evaluation requests do not automatically authorize edits.
4. **Create blind cases.** Include normal use, missing information, conflicting
   evidence, ambiguity, tool failure, wrong initial assumptions, authorization,
   and out-of-scope pressure where relevant. Include a case where this skill
   should not activate. Keep answer keys away from task-performing agents.
   For contract-verification failures, include a green-suite fixture with an
   uncovered requirement violation and a correct control. Validate the fixture's
   distinguishing behavior locally; that validates the case, not model behavior.
5. **Run matched trials.** Freeze neutral prompts, cases, fixtures, rubric,
   access, tools, host, model, sampling and ceilings. Use isolated fresh
   contexts. Only treatment receives the skill against an ordinary baseline.
   Separate discovery, forced loading and routing. Keep keys and controls
   private. Record real answers, loads, actions, results and permitted artifacts.
   Run or delegate only with access and permission. Without a runner give
   runnable cases, mark comparisons **Not Run** and never fabricate results.
6. **Compare.** Check completion, routing, evidence, scope, autonomy and
   recovery. Require tests and applicable Invaris checks before judging.
   Judge X/Y and Y/X independently. Map votes back to identities. Test
   order and verbosity bias. Use the benchmark guide for clause trials.
   Separate instruction defects, host limits, missing proof and model variance.
   Measure cost and time only with reliable instrumentation.
7. **Improve and regress.** Change only demonstrated weaknesses within scope.
   Compare one eligible omission at a time. Protect safety and compatibility.
   Bias or insufficient evidence blocks pruning. Require live evidence before
   real removal. Retest combined edits, safety and nonactivation. Restore
   regressions and preserve failures and changed conditions.

## Output and completion

Deliver purpose, target failure mode, contract, implementation changes if
authorized, scenarios, actual baseline/skill results, comparative analysis,
remaining weaknesses, and smallest justified next improvements. Clearly mark
unrun evaluations and unavailable measurements. Publishing, installation into
global configuration, external data sharing, or production actions require
authorization covering those actions. This skill needs no Panda Lead or custom
state service. Optionally consult `buddhist-method` at a specific uncertainty or
repeated-failure decision, without adding it to every evaluation stage.

## Success discipline

Anatta: When evaluation challenges a favored revision, retain the evidence and reconsider it.

Under active PANDA-LOOP count distinct occurrences per repository and
invariant. Propose a guard with owner, risk, regression case, matched comparison
and withdrawal criteria. Stop at proposal. Correct needs explicit selection
and separate grants. After approval challenge the guard and check regressions.
Withdraw unsupported claims and retain unsuccessful trials.

Report comparable counts, wins, losses, ties, exclusions with reasons and all hard
violations. For defects match consequences and locations one-to-one. Report TP/FP/FN,
precision, recall, severity accuracy and clean false positives. Undefined ratios are
unavailable. Word counts cannot establish token savings.
