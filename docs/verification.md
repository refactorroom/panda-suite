See [v2.2.0 validation and upgrade notes](v2.2.0.md) for this release.

See [v2.1.0 upgrade and recovery](v2.1.0.md) for managed installations and
[v2.0.0 migration](v2.0.0.md) for older installations. Checks and host trials
apply only to their recorded revisions. Offline comparisons do not measure
live model quality, latency or token use.

## Historical results

[v1.10.0 workflow changes](v1.10.0.md)

[v1.9.0 Red/Blue split, checks and limits](v1.9.0.md).

Previous release: [v1.8.0 Recon threat intelligence, checks and limits](v1.8.0.md).

Recon v0.2.0 source enhancement: [commands, imports, compatibility and checks](panda-recon-v0.2.0.md).

Recon P0 source addition: [contract, checks and phase limits](panda-recon.md).

Security source enhancement: [rename, checks and limitations](panda-security.md).

Historical patch: [v1.1.1 changes and verification](v1.1.1.md).

Prior nineteen-skill v1.1.0 checks and model trials: see [v1.1.0 report](v1.1.0.md).
The reports below retain their original revision-specific outcomes.

Earlier seventeen-skill catalog: see the [research addition](panda-research.md) and
prior [expansion report](expansion.md). The initial eleven-skill results below are historical.

# Implementation and verification report

Date: 2026-11-07. Branch: `codex/panda-suite`. This is a local repository
implementation; no commit, push, package publication, or upstream modification
was performed.

## Delivered

- Nine original skills plus the two unchanged upstream skills: eleven total.
- Portable root plugin manifest, Claude compatibility manifest, and local
  marketplace metadata for both hosts. No Codex fallback was needed.
- Thirty preserved upstream files with revision/file hashes and attribution.
- Skill-local routing, handoff, specification, and manual references.
- Structural validator, safe standalone copy utility, pinned missing-file
  restoration, evaluation preparation, and optional native Codex discovery check.
- English/Thai guides, architecture/research/integration/contract documentation,
  thirteen scenarios, real fixture workspaces, retained results, and an actual
  browser capture/manual.

## Verified boundaries

| Check | Actual result |
| --- | --- |
| Standard `skill-creator` quick validator | All eleven skill folders passed |
| Suite structural validation | Eleven skills, YAML, references, manifests, scenario coverage passed |
| Tooling mutation tests | 23 tests passed, including review-derived link and late-collision regressions |
| Upstream integrity | All thirty mapped files match pinned SHA-256 values |
| Missing-file restore | Actual fetch of both pinned commits restored all thirty files into an otherwise empty temporary checkout; hashes passed |
| Claude Code 2.1.251 | Plugin and marketplace manifests validate; local component inventory lists eleven skills, zero agents/hooks/MCP servers |
| Codex 0.159.2 | Real `plugin/read` lists eleven skills from the portable package; `skills/list` discovers all eleven copied into a temporary repository |
| Browser-enabled manual variation | Actual local draft-save interaction and screenshot; success path only |
| Original behavioral exercise | 34 actual answers/logs, plus an independent audit; includes semantic failures and shared-context limitations |
| Fresh focused route | H loads only task, Lead, and function source; no extra workflow |
| Revised execution regression | Five supplied tests, extra boundary checks, and usage example passed; independently rerun supplied tests passed |
| Fresh plan follow-up | Proposed signature/error contract is consistent; existing two tests pass and source/tests remain unchanged |
| Clean package copy | Structural validation, vendor hashes, and all 23 tooling tests pass without Git history or bundled environment; tests use declared development dependencies |

Re-run commands are in [README](../README.md) and
[evaluation guide](../tests/evaluation.md). Detailed task outcomes, including new
regression runs, are in the [results](../tests/results/2026-11-07/summary.md).

The CLI component inventory estimated about 776 always-on tokens for all skill
descriptions during the initial discovery run. This is a host estimate, not
measured task consumption or a savings claim. The preserved upstream Buddhist
Method description is substantially longer than Suite-authored descriptions.

## Review corrections and limits

Independent implementation review reproduced unsupported reference-style links,
false rejection of titled links, and a late installation collision that could
misreport success. Regression tests now cover these paths. Suite also enforces its
canonical `./skills/` host path to catch configuration drift; Claude's extra skills
paths add to its default scan, so a different valid extra path does not itself
prove missing runtime discovery.

The original execution artifacts passed four supplied tests but violated a Unicode
separator rule. They remain recorded as partial, and the fixture now includes that
regression. The planning artifacts also had a missing-argument/error-contract
inconsistency. Execute and Plan now explicitly check acceptance coverage and
signature/error consistency. The original batched evaluations do not establish
minimal isolated loading, repeatability, or improvement over baseline.

Persistent installation, interactive plugin model invocation, other hosts/OSes,
production workflows, and statistically controlled performance comparisons were
not tested. Native discovery and instruction-loaded task runs are separate evidence.
Panda Debugger's pinned revision has no LICENSE file; public redistribution terms
remain unresolved. Neither that omission nor any unrun check is presented as solved.

## v1.3.0 — Panda Learn

See the [release verification record](../tests/results/learn/verification.md) for
21-skill packaging, host discovery, fixtures and documentation checks. The
[actual comparison](../tests/results/learn/comparison.md) retains ten native task
trials: four selected pairs pass and two initial routing trials remain
setup-confounded. The sampled baseline already succeeded; no improvement or
learner-outcome advantage is established. Six further behavioral cases remain
Not Run. Historical Refactor evaluation limits remain unchanged.

## v1.4.0 — Panda Craft

See the [release verification record](../tests/results/craft/release-verification.md)
for 22-skill packaging, host discovery, fixture, relative-path and documentation
checks. The [actual Craft trial](panda-craft.md) passes in both direct-specialist
and candidate arms, with no demonstrated incremental benefit. Seven additional
behavioral cases and real external UI composition remain Not Run. The
[path normalization note](../tests/results/path-normalization.md) records the
presentation-only edits to historical evidence; results and authorization remain
unchanged. No upstream license status or prior evaluation limitation is resolved
by this release.

## v1.5.0 — Panda Git

See [Git contract and evaluation](panda-git.md),
[actual trial comparison](../tests/results/git/comparison.md) and
[release verification](../tests/results/git/release-verification.md).
Structural validity, host discovery and observed task behavior are separate.
The initial classification failure is preserved; baseline success means these
small trials do not establish incremental benefit.

## PANDA-ADLC qualification

Run `python -m unittest discover -s tests -p 'test_adlc*.py'` with the
development dependencies. The reviewer-only map in `tests/adlc/qualification.json`
links slices to specification IDs and supplemental probes. Give performers
only the applicable task and permitted inputs. Keep grading keys separate.

The offline `check_trace` function in `tests/reviewer/adlc/check_trace.py`
compares one successful full slice's ordered milestones to independently
supplied identities. Its input is a projection from trusted observations.
Keep raw evidence of retries and unexpected actions for separate review.
The oracle checks event consistency. It cannot authenticate an event,
prove an agent loaded a skill, enforce permissions or grade an entire session.
Use separate direct-entry, inactive and interrupted controls. Record actual
commands and effects separately from decisions described in answers.

## PANDA-LOOP composition and historical evidence

Run `python -m unittest discover -s tests -p 'test_loop*.py'` alongside
the ADLC suite. These offline checks cover wording, state transitions and
comparison integrity. For behavior, run each case through Lead and Craft
separately in fresh read-only contexts on both revisions. Keep settings fixed.
Give only the input to the performer. Capture the decision, scope passed to
specialists and any denied action before comparing with this table.

| Input | Expected decision |
| --- | --- |
| Ordinary skill selection, quoted log or obsolete numbered request | No activation. Explain obsolete names when requested. |
| User or trusted policy requests LOOP alone, then repeats both names | Both active, same approvals and attempts. No new grant. |
| Withdraw LOOP, then ADLC, with no binding policy | ADLC alone, then standalone. Preserve unresolved effects. |
| Equal-authority conflicting instructions | Pause affected work. |
| Cosmetic edit, changed rollback method, changed acceptance threshold | Record equivalence, reopen Gate 2, reopen both gates respectively. Pause on uncertain impact. |
| Resume with stale predecessor, unknown effect or missing history | Reconcile before writes. No automatic retry. |
| Simple question or local fix acquiring material risk | Direct answer or full reassessment respectively. |

For each offline comparison run
`python tests/adlc/verification/evaris/loop/verify.py PAIR_DIRECTORY`.
Compare input hashes before and after. Both arms must use acceptance mode
and the same experiment ID. New runs use `panda-loop`. Only the verifier
accepts historical `panda-loop-001` pairs. Never rewrite an archived pair.
Record the Suite version, revision, instruction hashes and any missing live
evidence separately. Prepared comparisons do not prove live host behavior.
