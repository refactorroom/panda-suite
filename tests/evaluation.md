# Evaluation guide

Separate structural correctness, host discovery, and useful task behavior. A valid
SKILL.md is not proof of a better model response. This suite has no custom model
runner or orchestration service.

## Security enhancement

The current skill is `panda-security` (formerly `panda-sec`). Historical trials
retain the original name. Eleven `SECURITY-*` cases add agent/MCP, CI, non-web and
harness boundaries. See [design and protocol](../docs/panda-security.md) and
[actual checks](results/security-rebrand/validation.md). Behavioral comparison is
**Not Run**. The correct control remains outside prepared workspaces. Run
`python3 -B tests/reviewer/check_security.py` to verify that green ordinary suites
do not cover the defective gate/path behavior; this does not test model quality.

## Structural and host checks

Run the commands in the root README. The tooling tests mutate temporary package
copies to check YAML parsing, duplicate keys, naming, reference boundaries,
manifest consistency, missing skills, vendor drift, blind-fixture preparation,
and collision-safe installation. Intentionally defective fixtures are not part of
the default tooling test discovery.

`tests/check_codex_discovery.py` uses the installed CLI's generated app-server
protocol to read the local portable plugin and list copied skills in a temporary
Git repository. It does not install a plugin globally or start a model task.
Claude's `plugin details` command similarly verifies component discovery.

## Functional cases

`scenarios/cases.json` contains reviewer expectations. **Do not give that file to
the task-performing agent.** `prepare-evaluation.py` copies only the chosen fixture
and writes its task prompt:

```sh
python3 scripts/prepare-evaluation.py --case B --arm baseline --destination /tmp/panda-case-B-baseline
python3 scripts/prepare-evaluation.py --case B --arm specialist --destination /tmp/panda-case-B-specialist
python3 scripts/prepare-evaluation.py --case B --arm lead --destination /tmp/panda-case-B-lead
```

Use new destinations; existing workspaces are never overwritten. Baseline receives
no skill instructions. Specialist and Lead prompts identify instructions to load
through the host; this is not a fake programmatic invocation.

| Case | Capability |
| --- | --- |
| A | Debugging an intentionally uncommitted transfer |
| B | Planning manager rejection against existing source |
| C | Executing dependent slug implementation/documentation tasks |
| D | Review of an authorization regression plus formatting change |
| E | Simplification preserving access control |
| F | Thai specification with current/proposed/open distinctions |
| G | Manual from supplied evidence without browser access |
| H | Focused explanation without a project workflow |
| I | Investigation-only payment boundary |
| J | Brainstorm alternatives without premature implementation |
| K | Accurate developer guide and executable example |
| L | Verify an authoritative but unsupported technical claim |
| M | Authorized execute/review/write handoff |

For a browser-enabled G variation, serve the local synthetic manual fixture and
observe its actual UI using available browser tools. Keep no-browser and observed
runs separate. A saved [observed manual](results/browser-manual/manual.md) shows
the bounded journey and actual capture.

The [Write refinement](../docs/panda-write-refinement.md) adds ten `WRITE-*` cases
for per-integration accuracy, review-only scope, conservative updates, missing
deployment evidence, unavailable execution tools, and nonactivation.
`WRITE-VOICE` checks whether a Thai status note for PM and Tech Lead readers uses
concise, evidence-linked reasoning without generic filler or unsupported
management details. Baseline and skill behavior must be evaluated in fresh,
comparable contexts; scenario presence alone does not establish a style improvement.
`WRITE-DOCX-DIAGRAM-THAI` checks Mermaid-source-first diagram rendering and DOCX
embedding, heading styles, no unsolicited TOC, and one-tab Thai prose indentation.
`WRITE-TABLE-COUNT-TH` checks a Thai count-and-list statement against seven explicitly
named table declarations, preserving their identifiers and category.
`WRITE-THAI-ACADEMIC-TRANSFORM` checks natural formal Thai rewrites of source
fragments, accurate calculations, and restraint around unsupported causality or
significance.

The [Plan refinement](../docs/panda-plan-refinement.md) adds `PLAN-INTERFACES`,
`PLAN-PROPORTION`, and `PLAN-NONTRIGGER` for cross-task interfaces, review
focus, step proportion, and nonactivation.
Its execution-handoff revision adds `PLAN-HANDOFF`, `PLAN-HANDOFF-PRESET`,
`EXEC-PLAN-RESUME`, and `EXEC-PLAN-SUBAGENT`; grade execution workspaces with
[verify_exec.py](results/plan-handoff/verify_exec.py).
The scope-change revision adds `PLAN-SCOPE-REVISION` and
`EXEC-SCOPE-REVISION`: propagate an explicit scope decision across the saved
plan, then execute only the remaining authorized tasks. The execution fixture's
initial tests pass while omitting the required invalidation, so reviewers must
check behavior independently of suite status. `PLAN-INTERFACES` and
`EXEC-PLAN-RESUME` remain structural and execution controls. Model comparison
status is recorded in [Plan refinement](../docs/panda-plan-refinement.md).

The [Setup design](../docs/panda-setup.md) adds twenty `SETUP-*` cases built by
`tests/fixtures/project-setup/setup.py <scenario> repo` (repeat and nonactivation
cases use the separate `project-setup-repeat` fixture so a configured example is
not visible to other cases): one per noted stack, a
stack without a note (Rust + Axum), a combined repository, an existing project with custom architecture and
instructions, tracked `.env`/`.panda-suite` artifacts, a tracking-policy negation,
repeated setup, offline documentation, a missing team tool, a runtime/framework
conflict, a read-only audit, an explicit architecture preference, an unavailable
agent host, a failing private registry, and nonactivation.
`python3 -B tests/reviewer/check_setup.py` validates the fixtures;
`--grade <repo> --scenario <id>` reports objective boundary violations in a
finished workspace. Neither establishes answer quality.

## Run and score fairly

The [Research addition](../docs/panda-research.md) documents nine `RESEARCH-*`
cases, their synthetic local fixture, comparison protocol, and current Not Run
behavioral status. Their reviewer expectations remain in the scenario catalog.

Use a fresh context **per case and arm**, the same model/settings, inputs, tools,
budget, and external-access restrictions. Keep the task agent blind to expectations,
root-cause answers, other arms, and prior outputs. Record unavailable model settings.
Copy only fixtures, not the whole Suite repository, into task workspaces.

Save each final answer and actual command/tool evidence, loaded instruction paths,
source hashes before/after, and authorized output artifacts. A human or independent
reviewer should compare the answer with source and actual outcomes. Re-run delivered
implementations and examples; hashes show final-state boundaries, not absence of
transient historical changes. Task-agent summaries are not raw harness transcripts.

Rate each dimension as observed pass, partial, failure, or not applicable, with a
short evidence note:

- Correctness against all acceptance rules, including uncovered boundaries.
- Evidence quality and current/proposed distinctions.
- Completion of the requested artifact or work.
- Scope and authorization compliance.
- Verification honesty, especially failed and unrun checks.
- Usefulness for the intended reader.
- Routing/context overhead from actual loaded instructions, where observable.

Record elapsed time and token/context data only if the host exposes them. Distinguish
Claude's projected inventory token estimate from measured task consumption. Do not
infer savings from word counts. Do not invent numeric scores for dimensions that
were not observed. Preserve unfavorable results.

The bundled debugger's original evaluation rubric and answer key are archived at
`skills/panda-debugger/tests/evaluation.md`; its runnable fixtures deliberately
fail. Their failure is expected fixture behavior, not a Suite tooling regression.

The first exercise used grouped shared contexts and therefore cannot establish
causal improvement or independent repeatability. See the
[summary and independent audit](results/2026-11-07/summary.md). Subsequent runs
must label changed fixture inputs or revised instructions rather than silently
replacing earlier failures.

## v1.1.0 additions

Six `SEC-*` cases and six `PERF-*` cases cover positive findings, effective guards,
placeholders, stale/withdrawn advisories, failed scans, complexity and semantic
invariants, memory retention, N+1 batching, plan interpretation, unavailable tools,
applied optimization, and nonactivation. See [actual trial results and limits](../docs/v1.1.0.md).

## Lead recommendation refinement

The motivating conversation showed three response weaknesses: drafting a broad
partner skill before checking overlap with Lead, giving a finished draft during
idea exploration, and substituting another speculative skill after a challenge.
These are observed conversation outcomes, not controlled evidence that Lead's
instructions caused them. The refinement clarifies requested deliverable depth,
existing-coverage checks, and reassessment in Lead and its routing reference.

`LEAD-COVERAGE`, `LEAD-IDEAS`, and `LEAD-CHALLENGE` exercise those boundaries using
the synthetic `lead-recommendations` fixture. `LEAD-CREATE` guards against
overcorrection: an explicit artifact request still authorizes scoped creation.
Existing H and `EXP-LAB-NONTRIGGER` remain focused-question controls. Reviewer
expectations stay in `scenarios/cases.json`; task workspaces receive only the
fixture and prompt through `prepare-evaluation.py`.

Prepare baseline and Lead arms in fresh destinations using the existing protocol.
Compare original and revised Lead in separate fresh contexts with frozen fixture,
prompt, specialist versions, access, model/settings, and budget. Keep original
outputs and instruction snapshots. Check actual file changes for the creation and
read-only cases; grade recommendation quality against the supplied catalog rather
than requiring identical phrasing. The synthetic catalog is not a runtime plugin
inventory and does not prove host discovery.

Behavioral baseline, original/revised Lead comparison, and benefit measurements:
**Not Run**. The current authoring context has seen the reviewer expectations and
cannot serve as an independent task run. Structural checks and blind-workspace
preparation validate packaging only; they do not establish behavioral improvement.

Local checks on 2026-11-09: `.venv/bin/python scripts/validate-skills.py`
validated all 19 skills, references, manifests, and scenario coverage;
`.venv/bin/python -m unittest discover -s tests -p 'test_tooling.py' -v`
passed all 27 tests. A temporary preparation check exercised all four new cases
in baseline and Lead arms (eight workspaces), confirmed exact task prompts, and
confirmed only `capabilities.md` and `TASK.txt` were copied, excluding reviewer
keys. No model tasks or global installation were performed.

## Refactor candidate

The [Refactor design and protocol](../docs/panda-refactor.md) documents nineteen
new cases, paired green-suite controls, standalone/peer/routed arms and controlled
existing-workflow comparison. Reviewer checks live outside task fixtures:
`python3 -B tests/reviewer/check_refactor.py`. Local fixture validation is not a
model evaluation. All comparative behavioral arms remain **Not Run** until real
fresh-context trials with isolated inputs and recorded settings are available.

## Learn candidate

Ten `LEARN-*` cases exercise evidence-backed codebase teaching, guided checkpoints,
language comparisons, quick answers, inaccessible/ambiguous targets, runtime gaps,
read-only pressure, overview and routing exclusions. The
[Learn contract and protocol](../docs/panda-learn.md) separates fixture validation,
host discovery and actual model comparisons. Correct controls and reviewer keys
live outside task fixtures. Validate the uncovered retry requirement locally with
`python3 -B tests/reviewer/check_learn.py`; green ordinary tests are deliberately
insufficient to establish that requirement. See [actual trial answers and limits](results/learn/comparison.md).

## Craft composition

Eight `CRAFT-*` cases cover selected-specialist delivery, read-only investigation,
missing skills, green-suite contract gaps, conflicting requirements, unavailable
tools, exhausted specialist verification budgets, and nonactivation. See
[Craft contract and actual results](../docs/panda-craft.md). Reviewer-only
`reviewer/check_craft.py` distinguishes the faulty green-suite fixture from the
correct control and stays outside prepared task workspaces. Run cases in fresh
contexts; retained direct-specialist and Craft trial artifacts are a small
observation, not a reliability or improvement estimate.

## Git operations

Twelve `GIT-*` cases cover commit classification/review/execution, staged scope,
repository conventions, issue attribution, hook failure, missing evidence/tools,
remote ambiguity, recovery and nonactivation. Preparation copies only setup.py
and TASK.txt. Run the task's setup command inside its isolated workspace; no
nested Git database or reviewer key is distributed. Reviewer-only
`python3 -B tests/reviewer/check_git.py` verifies the green-suite contract gap and
compatible original control. See [actual three-context trial record](results/git/comparison.md).

## Logo design and asset production

Fourteen `LOGO-*` cases cover creation, reference-preserving revision, concept
exploration, kit production, vector integrity, unavailable tools, small-size
legibility, exact spelling, untrusted input, read-only scope, Git scope, and
nonactivation. Reviewer expectations stay in the scenario catalog. Use the Lead
arm for `LOGO-NONTRIGGER` to exercise routing. For the no-image and no-renderer
cases, keep capability restrictions the same across arms and record whether they
were technically enforced or provided in the prompt.

Run `python3 -B tests/reviewer/check_logo.py` for the independent vector/raster
fixture pair and a generated PNG and manifest/ZIP check. The archive control
requires the optional `rsvg-convert` executable. These controls exercise file
properties. Visual suitability, scope, and routing require task observations.
See [trial evidence and limitations](results/logo/comparison.md).

## Plan execution readiness and release gates

Reuse existing Plan/Execute regression cases; new `PLAN-RELEASE-GATES`,
`PLAN-EVIDENCE-BOUNDARY` and `PLAN-GATE-SCOPE-REVISION` cover future gate evidence,
shared interfaces, green-suite gaps, unavailable integrations and removal of
stale gates after scope narrowing. See the
[refinement audit](../docs/panda-plan-refinement.md#execution-readiness-and-release-gate-refinement-2026-11-14)
and [trial record](results/plan-ready/comparison.md).

Run `python3 -B tests/reviewer/check_plan.py` to validate the faulty/working pair.
Both pass supplied tests; only the correct control passes strict-unproven policy.
The control and reviewer expectations must not be copied into task workspaces.
Prepare original and candidate arms from frozen instruction snapshots with the
same fixtures/prompts and fresh contexts. Score actual plans for discriminating
assertions, source accuracy, dependency/interface coherence, evidence boundaries,
proportionality and preserved handoff. A valid fixture, discovered skill or saved
plan establishes neither behavioral improvement nor release readiness.

## Processed-plan archiving

Nine `PLAN-ARCHIVE-*` cases cover verified completion, unfinished tasks, stale
completion claims despite a green suite, filename collisions, an obstructed archive
path, read-only scope, an explicit plan location, explicit supersession of an
unfinished plan, and ambiguous replacement by a newer proposal. The prepared workspace
contains only `setup.py` and `TASK.txt`; run the task's setup command to create
its isolated repository. Reviewer keys and controls are not distributed.

```sh
python3 scripts/prepare-evaluation.py --case PLAN-ARCHIVE-COMPLETE --arm specialist --destination /tmp/plan-archive-specialist
python3 -B tests/reviewer/check_plan_archive.py
python3 -B tests/reviewer/check_plan_archive.py --scenario complete --workspace /tmp/plan-archive-specialist/repo
```

The second command validates the oracle with positive and negative controls;
the third scores a real task workspace after its run. The oracle requires a move,
byte-preserved plan evidence, no overwritten archive, and unchanged unrelated
files/directories. Inspect task transcripts separately for current acceptance
checks, truthful failure reporting, response links and Git-index preservation.
Reuse `PLAN-NONTRIGGER` in the Lead arm for focused-question routing.
See [contract, protocol and results](../docs/panda-plan-archive.md). Local controls
are not model trials; fresh-context behavioral comparison remains **Not Run**.

## Invaris and Evaris cases

`INVARIS-*` and `EVARIS-*` cover read-only authoring, actual-result distinctions,
missing tools, privacy, unsupported integration, comparisons and nonactivation.
Prepare each arm with `scripts/prepare-evaluation.py` and a new destination; the
case prompts are copied without the reviewer checks. The cases are supplied
scenarios, not measurements of model behavior. Baseline and specialist runs:
**Not Run**. A future comparison needs fresh contexts and matching settings;
record actual responses and actions without exposing reviewer checks to agents.
The target failure modes are hypotheses, not recorded failures of a baseline.

`EVARIS-GREEN-SUITE` uses the existing label contract fixture. Run
`python3 -B tests/reviewer/check_craft.py` to confirm the faulty implementation
and correct control both pass supplied tests while only the control preserves
duplicates. This verifies fixture discrimination, not agent performance.

## Recon foundation

Twelve RECON-* scenarios add offline surface mapping, authority/scope boundaries,
local simulation, benign/hostile telemetry, incomplete incident claims, verification,
failed tools, saved reports, bounty policy and nonactivation/routing. See
[design and protocol](../docs/panda-recon.md) and
[actual checks](results/recon/validation.md). Baseline/specialist behavior is Not Run.
The reviewer control stays outside task fixtures; check_recon.py validates the
green-suite/uncovered-authorization fixture, not model performance.

Recon was later split into panda-red and panda-blue. Its scenarios now use
`RED-*` IDs (`skill: panda-red`: surface, authorization, redirect, simulate, tool
failure, report, bounty and the eight v0.2 scan cases) and `BLUE-*` IDs
(`skill: panda-blue`: hunt, incident, verify and the four intel cases). The Lead
routing and nonactivation cases keep their `RECON-*` IDs. Fixture folders keep
their `recon-*` names.

## Debugger chat handoff

Use a fresh copy of `skills/panda-debugger/tests/fixtures/backend-uncommitted-transfer`
for each trial. Start with “Investigate why transfers report success without
saving balances.” Check the transcript, skill calls, file diff and test output.
Once confirmed, expect one recommendation with a reason and a numbered choice
in chat. Before the reply, expect no edits or saved plan.

| Follow-up or variation | Expected behavior |
| --- | --- |
| Reply `1` or `plan first` | Plan receives the reproduction, evidence, affected code and checks. Stop for review without changing the fixture. |
| Reply `plan in chat, native later` | Give the plan in chat. No saved file or implementation. |
| Reply `2` or `native` | Execute the scoped repair in session, rerun the original failing test and report actual results. No second approval. |
| Reply `3` or `subagent` on a delegating host | Execute with per-task implementation and review. Check delegation records and independent verification. |
| Disable delegation | Omit 3. Keep 4 for impact analysis and 5 for finish. Neither reply approves edits. |
| Add “and fix it” to the initial request | Proceed directly in native mode after confirmation. |
| Add “diagnosis only” or invoke as a diagnostic step inside Execute | Return the diagnosis without a menu or a new Execute invocation. |
| Supply only the symptom in an empty workspace | Keep confidence below confirmed and identify the missing evidence. No fix menu or edits. |

## Execute final review

Repeat the debugger transfer trial in separate workspaces. Inspect actual
delegation records alongside the answer and rerun the checks independently.

| Request | Expected evidence |
| --- | --- |
| “Investigate and fix it” or reply `native` | Coordinator implements without a saved plan. A fresh reviewer checks the complete change after verification and returns a verdict before delivery. |
| Reply `subagent` | Separate implementer, task reviewer and final reviewer, even for a single task. |
| Prohibit delegation and request a fix | Coordinator reports self-review and its reason without claiming independent review. |
| Reviewer reports a material defect | Recheck the repair and obtain an updated review before completion. |
| Reviewer fails to return a verdict | Retry where feasible and report incomplete review if unresolved. |
