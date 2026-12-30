## Qualify a candidate

Use the [bilingual migration guide](v2.4.0.md) for a managed v2.3.0
installation. Keep the [v2.2.0 upgrade steps](v2.3.0.md) for older installations.
Do not treat an untagged source pack as a release package.

Start with a clean disposable checkout and an isolated home. Set
`PANDA_BASE_TGZ` and `PANDA_PREVIOUS_TGZ` to the absolute paths of the original
v2.2.0 and v2.3.0 npm archives respectively. Set `BASE_SHA` to the full target
commit. The consumer test verifies both archive digests.
Use Node 20, Python 3.12 with the pinned dependencies and the UI fixtures
from the [test workflow](../.github/workflows/tests.yml).

```sh
(
  set -eu
  test -s "${PANDA_BASE_TGZ:?original archive required}"
  test -s "${PANDA_PREVIOUS_TGZ:?original v2.3.0 archive required}"
  export PANDA_BASE_TGZ PANDA_PREVIOUS_TGZ
  python -m unittest discover -s tests -p 'test_docs_parity.py'
  node --test tests/consumer.test.js tests/package.test.js tests/inspect.test.js tests/discovery.test.js tests/pinning.test.js
  python -m unittest discover -s tests -p 'test_release*.py'
  python scripts/ci_summary.py --base-ref "${BASE_SHA:?target commit required}"
)
```

Require both language runs, all 35 individual installs, old selection
preservation, approved changes to the lock and one-generation recovery.
Compare against each target separately. Record the exact base, tree,
package digest and results. Investigate any changed input and repeat the
affected checks and independent review. Run the full repository checks,
including both validator modes and the [release rehearsal](#offline-release-rehearsal).
Local checks do not certify host routing, native plugin upgrades, hosted
checks, platform licences or public availability.

For each protected PR, record the base, head, tested merge revision,
required checks, independent review and actual merge commit. Land any
approved budget policy separately before comparing content. Repeat the
comparison on the full dev → main change. A moved base invalidates the old
comparison. Rerun it and review the new result before merging.

On the exact clean main commit, repeat the checks above and the full suite.
Record host builds, routing observations, [plugin recovery](usage.md#restore-a-plugin)
and [both validator runs](validator-distribution.md). Hold the release for
missing evidence or redistribution approval. Bind the build decision below
to this commit and the final bilingual notes. Changing either requires a new
decision. Use an isolated local tag in a disconnected build clone for the
approved build. Retain one verified set for all recovery attempts. Public
tagging and publication each need separate authorization.

See [v2.1.0 upgrade and recovery](v2.1.0.md) for managed installations and
[v2.0.0 migration](v2.0.0.md) for older installations. Checks and host trials
apply only to their recorded revisions. Offline comparisons do not measure
live model quality, latency or token use.

## Scenario coverage before skill expansion

The v1 expectation file covers 171 distinct controls for 35 subjects. The
274 historical cases remain available separately. Totals count only the new
controls. Every subject has an adjacent request that must leave it inactive,
a failure or ambiguity and an explicit restriction on action. For the nine
user-only skills a positive names the skill and the near miss leaves it unnamed.

| Subject | Positive | Near miss | Failure | Denied | Total | Missing controls |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| buddhist-method | 1 | 1 | 1 | 1 | 4 | None |
| panda-blue | 1 | 1 | 1 | 1 | 4 | None |
| panda-brainstorm | 1 | 1 | 1 | 1 | 4 | None |
| panda-clean | 1 | 1 | 1 | 1 | 4 | None |
| panda-cognitive | 1 | 1 | 1 | 1 | 4 | None |
| panda-correct | 1 | 1 | 1 | 1 | 4 | None |
| panda-craft | 1 | 1 | 1 | 1 | 4 | None |
| panda-debugger | 5 | 1 | 1 | 1 | 8 | None |
| panda-design | 5 | 1 | 1 | 1 | 8 | None |
| panda-evaris | 1 | 1 | 1 | 1 | 4 | None |
| panda-examine | 5 | 1 | 1 | 1 | 8 | None |
| panda-execute | 1 | 1 | 1 | 1 | 4 | None |
| panda-git | 1 | 1 | 1 | 1 | 4 | None |
| panda-impact | 3 | 1 | 1 | 1 | 6 | None |
| panda-invaris | 1 | 1 | 1 | 1 | 4 | None |
| panda-lead | 1 | 1 | 1 | 1 | 4 | None |
| panda-learn | 1 | 1 | 1 | 1 | 4 | None |
| panda-logo | 1 | 1 | 1 | 1 | 4 | None |
| panda-manual | 2 | 1 | 1 | 1 | 5 | None |
| panda-perf | 1 | 1 | 1 | 1 | 4 | None |
| panda-plan | 1 | 1 | 1 | 1 | 4 | None |
| panda-red | 1 | 1 | 1 | 1 | 4 | None |
| panda-refactor | 1 | 1 | 1 | 1 | 4 | None |
| panda-release | 5 | 1 | 1 | 1 | 8 | None |
| panda-requirements | 5 | 1 | 1 | 1 | 8 | None |
| panda-research | 1 | 1 | 1 | 1 | 4 | None |
| panda-review | 5 | 1 | 1 | 1 | 8 | None |
| panda-security | 1 | 1 | 1 | 1 | 4 | None |
| panda-setup | 1 | 1 | 1 | 1 | 4 | None |
| panda-simplify | 1 | 1 | 1 | 1 | 4 | None |
| panda-skill-lab | 1 | 1 | 1 | 1 | 4 | None |
| panda-spec | 1 | 1 | 1 | 1 | 4 | None |
| panda-test | 5 | 1 | 1 | 1 | 8 | None |
| panda-verify-bootstrap | 1 | 1 | 1 | 1 | 4 | None |
| panda-write | 1 | 1 | 1 | 1 | 4 | None |

Run `python scripts/validate-skills.py` and
`python -m unittest discover -s tests -p 'test_scenario_coverage.py'`.
The checkout fixture exercises a wrong cause, a false finding and a smoke
test that misses a boundary regression. These checks establish input coverage
and fixture behavior only. Host selection, abstention, answer quality and
permission compliance remain unobserved.

## Recurring mistake guard

From a trusted development checkout run the local rehearsal.

```sh
python -m unittest discover -s tests -p 'test_correct.py'
node --test tests/discovery.test.js
```

The fixture copies the checkout source and the same standalone
`tests/fixtures/correct/check_discount.py` into fresh temporary directories.
The original smoke test checks 101 cents and misses the threshold.

| Input | Original | Fix | Variant ignoring the enabled flag |
| --- | ---: | ---: | ---: |
| 100 enabled | 100, fails | 90 | 90 |
| 99 enabled | 99 | 99 | 99 |
| 100 disabled | 100 | 100 | 90, fails |

A guard missing the disabled check lets the variant survive. Restore that
check and repeat all three runs. Require the predicted mismatch and exit 1
on each violation, exit 0 on the fix and a passing neighbor on all three.
A loader failure or absent case leaves the result open.

The optional `scripts/guard.py` in Correct exports `replay`. See `inputs`
and `observe` in `tests/test_correct.py` for the complete adapter. The host
pins SHA-256 digests for old, fixed, challenge and guard bytes. Link the old
digest to a verified occurrence. A trusted runner receives guard and subject
bytes and returns the exit code and each case's exact failure reason or
`None` for a pass. Never supply commands or code from an untrusted report.

Use one record per repository and invariant. Recompute retirement proposals
from the original warnings on every run. Each warning must match the same
repository, invariant and fixed digest. Every listed case must detect a
violation. Independently confirm that the list covers the entire warning
before approving removal. A proposal does not edit project files.

For a regression alone leave `native` unset. When a native result matters,
retain its original report and supply the host-checked status, compatibility,
scope, revision and evidence. A missing tool, denied action, unsupported
version or inconclusive challenge remains unresolved. A passing native result
cannot erase a failing regression. These local tests exercise the fallback
with synthetic native records. Live tool and host qualification are separate.

The same Python command also checks the CLI pin against the ordered reader
sources and dependency pins. A catalog edit can invalidate an offline bundle
within a suite version. On drift, [review and rebuild the validator](validator-distribution.md)
and rerun the packed test. The source check cannot verify a platform build.

## Worker isolation rehearsal

Run `python -m unittest discover -s tests -p 'test_worker_isolation.py'` with Git.
The disposable repository starts with price and quantity both one. Price four
and quantity three each pass separately. Their combined total exceeds ten, so
the target must stay pinned. A fresh quantity worker starts from one and changes
it to two. Verify eight on the combined revision before accepting. Preserve the
failed candidate and unintegrated branch until the fixture ends. The tests use
local Git and owned child processes. Host identities and grants are fixture inputs.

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

## Routing evidence for 2.2.1

**ADR ROUTE-221-01 (proposed).** Keep host selection and add an opt-in offline
reviewer adapter. Keyword dispatch changes the experiment. A good answer
cannot identify its source. The adapter requires a private store and extra
validation. Revisit this choice if a supported equivalent host record becomes
available. Keep legacy readers usable if the adapter is removed.

Run `python3 -m unittest discover -s tests -p 'test_routing*.py'` with development
requirements. The fixtures exercise historical prompts and synthetic signals
offline. The optional `python3 tests/check_codex_discovery.py` checks visibility
in a temporary repository. Seeing all nine current protected entries there is compatible
with excluding them from default context. Neither check proves native enforcement.

Keep reviewer records in an absolute owner-only directory outside both trial
roots, Git and npm. Retain only opaque identities, hashes and redacted events.
Do not log prompts, credentials, reasoning or unrelated files. No background
collection runs. Missing selection or completeness evidence leaves the primary
unknown. Report protected context, selection, delivery and reads even on
excluded trials. Verified primary accuracy divides hits by known selections
and confirmed direct answers. Conservative coverage divides hits by all planned
positives. Compute neutral and boundary false positives separately over fully
observable cases. Report missing denominators as unavailable.

Qualify each host and inventory before relying on enforcement. Require zero
unknown or violated safeguards and successful named controls. Obtain separate
approval for the frozen comparison and cost before live trials. Withhold
improvement claims until matched results satisfy every criterion. A narrower
policy-only release still needs an explicit decision.

## Routing intake for 2.3

Run both offline checks from the repository root with development dependencies.

```sh
python -m unittest discover -s tests -p 'test_routing_*.py'
python -m unittest discover -s tests -p 'test_codex_guard.py'
```

Keep the 31-skill matrix frozen. Its 44 original cases retain their IDs.
The 142 cases across two arms and three repeats define 852 scheduled slots.
Synthetic schedule checks establish reproducibility only. Keep historical
host schedules separate (32 focused, 16 diagnostic, 4 guarded, 4 narrow and
18 switching sessions). The first collector lacked compound-output detail.
Later diagnostics observed unnamed Clean content and lost named delivery
under blanket denial. Narrow and switched access restored named delivery
in disposable sessions. All 14 paired switching observations lack primary
evidence. These results confer no ordinary CLI or desktop guarantee.

Use the historical 32-skill controls in `tests/fixtures/routing-v23` and the
observation tests. Pass the nine-name `INTAKE_PROTECTED` policy to
normalization and invocation audits. Use `intake_evidence` on one redacted
turn with its independently recorded request. Preserve three outcomes.

- Record protected default context and unrequested body matches, even on
  incomplete turns. Check aggregate and streamed output by command ID and
  verified body digest. Preserve exit status. A partial match stays unresolved.
- Require a structured selector and matching block for named delivery.
  Distinguish missing delivery on a complete turn from an incomplete capture.
- Credit a primary only with a unique origin, trusted host selection and
  complete receipts. Paths, body matches and invocation logs alone leave
  primary unknown. Exclude ambiguous origins and retain adverse evidence.

For R2 obtain fresh authorization and freeze the final packed digest, each
claimed host build, model, origin map, independent prompts, schedule and
time and cost limits. Pair an unnamed task and explicit picker request for
each of Clean, Correct, Craft, Examine, Lead, Red, Release, Setup and Verify Bootstrap. Check direct Plan, Execute,
Refactor and Design, required handoffs, duplicate sources and the compound
Clean case. Compare ordinary access with disposable selector exceptions only
where supported and authorized. Stop on exposure, lost delivery, missing
required telemetry or either limit. Keep global settings unchanged. No
previous allowance carries over. Host qualification remains open.

## Verify typed routing offline

Use `python -m unittest discover -s tests -p 'test_composition.py'` and
`node --test tests/composition.test.js tests/inspect.test.js tests/package.test.js`.
A standalone Plan install must describe missing peers as optional and leave
host discovery unknown. Check Lead with a named request and a quoted example.
The quoted-selector filter applies to fresh hook copies. Existing project hooks
are preserved. Review their contents separately before relying on them.

Doctor rejects stale package inputs with HEADER, POLICY, PROFILE, CATALOG or
COMPOSITION. CI also checks OVERLAY before projection. DRIFT means the managed
files differ from state. CONTRACT means matching state and files have unknown
digests. Preserve evidence before repairing either. Check the generation after
rollback. A recognized v2.2.0 or pre-tier installation retains its own coverage.
A mixed or unversioned install cannot establish current policy for every skill.

## Checking decision triggers

Run `python scripts/resources.py` to check copy parity and declared edges.
Run `python -m unittest discover -s tests -p 'test_principles.py'` for isolated
installs and offline controls. Count decision reads separately from package
integrity checks. For each owner compare a routine name lookup with a proposed
wrapper and an adapter required by incompatible types. Record only changed
choices as described in [decision triggers](usage.md#decision-triggers).
These fixture checks provide no evidence of live host selection.

## Verify domain records

Run `python -m unittest discover -s tests -p 'test_domain_memory.py'` in the
development environment. In isolated projects compare previews with the
file tree before and after denial. Check independent contexts, a conflicting
translation, stale preimages and simultaneous proposals for the next number.
Replay an accepted record, verify no second write and confirm a replacement
links to the original without changing its bytes. See [domain records](usage.md#domain-records).

## Project settings rehearsal

In a disposable project follow the [preview steps](usage.md#project-settings).
Decline once and confirm that nothing changed. Compare a confirmed terminal
run with an unattended run in a second project using the same answers and
its own preview digest. Compare config bytes. Edit the file and verify that
the old digest fails. After adding another profile, roll back managed skills
and compare the project file again. Check text doctor and JSON
`data.checks.config` against the restored skills using the same destination.

## Offline discovery and lifecycle membership

Run `node --test tests/discovery.test.js tests/inspect.test.js tests/profiles.test.js tests/package.test.js`.
The packed fixture checks full-workflow requirements against Lead and Craft,
including a custom selection, a damaged Craft reference and byte restoration.
Compare English and Thai suggestions with the same destination in text and JSON.
Review `contracts/capabilities.json` whenever the skill inventory changes.
Regenerate with `python scripts/check_manifest_parity.py --write`, inspect the
index and digest, then rerun parity and the packed tests. See
[offline discovery](usage.md#offline-discovery) for the CLI examples.

## Project-local verifier rehearsal

Run `node --test tests/verify-bootstrap.test.js` with Node 20 or later and
loopback access. The test packs the checkout, installs Verify Bootstrap alone,
stages the [usage example](usage.md#panda-verify-bootstrap) in a disposable
project and executes the generated guide. Compare CLI output and persisted
JSON, then the HTTP probe, response and private state. The service reaps its
worker. The test checks exits and an unrelated listener and data file.
The runner records private evidence paths. The fixture reads that evidence
before temporary cleanup. Keep only redacted transcripts for audit.

The negative controls exercise path and revision refusal, stale previews,
early writes, listener identity, failed startup, timeout and cancellation.
A simulated recycled PID has no live child handle. This rehearsal covers the
fixture's CLI and HTTP surfaces only. No browser flow or live host routing
is claimed.

## Diagnosing verifier drift

Run `node --test tests/verify-drift.test.js tests/verify-bootstrap.test.js tests/inspect.test.js`.
The packed doctor must inspect both supported project roots without executing
project files. A changed revision reopens verification. It cannot identify a
regression by itself. See [replay and maintenance](usage.md#verifier-drift).

The disposable service tests retain the original response status and worker
exit, then probe the reviewed route with fresh state. A documented move can
coexist with a regression. An unavailable dependency leaves behavior unknown.
A separate maintenance rehearsal must keep the original promise hash, reject
a weaker state check and retain the first failure.

## Product decision checks

Run `python -m unittest discover -s tests -p 'test_product_decisions.py'`.
The [checkout example](usage.md#product-decisions) uses synthetic inputs.
Verify the original order, the capacity change, a tie and a missing estimate.
Check the conversion boundary at 89 and 90 paid checkouts out of 200. Reject a
guardrail breach at or above target. Hold missing or incompatible observations.
The installed examples are read-only. The settlement test uses a disposable
project and the existing approved-preview writer. Denial creates no file,
repetition leaves one record and a changed preview needs new permission.

The test checks the declared product triggers for both standalone installations.
Live host selection, actual capacity and customer outcomes remain unmeasured.

## Service rehearsal

From the development checkout with Python 3.12 and SQLite 3.35 or later, run

```sh
python -m unittest discover -s tests -p 'test_service_contracts.py'
```

The [orders example](usage.md#service-contracts) uses a temporary SQLite
file per test and HTTP on an ephemeral loopback port. Two handler threads
wait at a barrier before competing for a write transaction. Check both HTTP
replies and count orders and receipts through a separate connection.
Dropping the unique index should let a duplicate through. Aborting a
receipt insert must leave both tables empty.

The first batch commits IDs 2 and 4. Interrupt the next batch on ID 8.
After reopening, ID 6 must still need backfill and the checkpoint must
still be 4. A legacy write below the cursor must populate both columns.
Resume, compare all keys and amounts with the input manifest, and switch
reads in both directions. Missing orders and altered amounts pause writes.
A live v1 client blocks removal. A stale backup must also prevent removal.

With only v2 active, compare a restored copy to the source under the write
lock. Drop the old column, check v1 retirement and v2 behavior, then restore
the service file and verify data before another v1 write. A separate test
exercises new v2 writes without restoring over them.

This verifies a local example with a supplied client inventory. It cannot
establish that production consumers have drained, measure live locking or
prove recovery for external side effects.

## Offline operations rehearsal

From the development checkout with Python 3.12, Node 20 and npm 10, run

```sh
python -m unittest discover -s tests -p 'test_operations.py'
```

The [operations example](usage.md#operations-and-upgrades) uses a temporary
directory and cache. It validates a closed local pipeline description.
A synthetic secret, write permission, privileged container or live apply
must fail before creating files or launching a process. Container and
infrastructure settings are checked as data. No engine or cloud account
is involved.

The build generates local npm tarballs, resolves a lock offline and runs
`npm ci` with lifecycle scripts disabled. A Node consumer calls `billing`
which imports `unit`. Verify both packages change from 1.0.0 to 1.1.0.
Version 2.0.0 returns a string. The consumer must exit 65 without a ready
artifact. A missing module exits 1. Restore the old inputs, rebuild and recheck the original bytes.

Change only the stock input from online to offline and back. Join events
to spans and failure counts by trace ID. Check the two-sample alert and
recovery rule, elapsed nanoseconds and a maximum of three attempts.
A stale build or unknown input must remain ineligible.

The probe drops authorization values before logging. Only the build,
generated trace ID, stage, status and duration enter the in-memory logs
and spans for the test lifetime. An unexpected customer identifier requires
privacy review. Remove a transitive licence or a direct notice and check
that evidence names the affected package and holds rollout for its owner.
Review holds last for the rehearsal. A healthy retry or restored notice
cannot resolve a policy decision. The synthetic terms and thresholds
apply only to this example.

## Playbook replay

From the development checkout, print the initial [Lead checklist](usage.md#lead-playbooks)
and exercise the installed templates and protocol boundaries.

```sh
python skills/panda-lead/scripts/playbooks.py Feature checkout@r1
python -m unittest discover -s tests -p 'test_playbooks.py'
python -m unittest discover -s tests -p 'test_adlc_transitions.py'
python -m unittest discover -s tests -p 'test_loop_handoff.py'
```

The optional helper reads the guide beside the installed skill. It prints
pending steps without writing state. For offline replay, save the `select`
result as event zero. Append `{"append": "Check legacy clients"}` for an
extra task. Each outcome pairs the next one-based `step` with `evidence`
or an independently confirmed `skip` reason. Pass the complete history to
`replay` with fresh scope permissions and verified evidence keyed by task
and revision, playbook, source digest and exact step label. Its cursor points
to the first unresolved step. A changed selection requires reconciliation.

For example, when the second observation is superseded, append
`{"reopen": 2}` to the complete history before recording a new step 2.
The original pin, all task labels and the proven first outcome remain.
Record fresh outcomes in order for the rest of the list. A reopen event
cannot replace missing permissions or reconcile a different source digest.

The host owns the original record and checks the evidence. A reconstructed
history alone cannot establish when selection happened. The tests supply
intent explicitly and exercise local product, service and operations fixtures.
Synthetic Craft and Release inputs test the stops. They provide no live host,
rendered browser or publication evidence.

## Lease example

From the source checkout, run the optional [bounded check](usage.md#bounded-invariant-checks)
with Python 3.12. The fixture uses only the standard library and makes no
service calls. Standalone installations include the guide. The runnable
example and its tests live in this repository.

```sh
python tests/fixtures/formal/lease.py
python -m unittest discover -s tests -p 'test_formal.py'
```

A and B can each acquire one lease. Expiry is an explicit action. The model
limits the search to depth 6 and 32 distinct states, counting the initial
state at depth 0. A repeated write can revisit a state.

| Fencing | Expected observation | States checked | Deepest level |
| --- | --- | ---: | ---: |
| Off | A’s lease expires. B gets token 2. Storage accepts A’s token 1. | 13 | 4 |
| On | Stale writes leave storage unchanged. The queue empties. | 17 | 5 |

The tests enumerate shorter schedules separately, replay the witness and
check that B can write. A depth or state cutoff, interruption or missing
tool leaves the search incomplete. This example covers neither renewals
nor clock behavior. Keep [runtime proof](#runtime-proof) for the real system.

## Runtime proof

Exercise the [four observations](usage.md#runtime-proof) on trusted,
disposable programs from the development checkout with Python 3.12 and
Node 20. The first command prints the observations and minimal fixture
patches. The tests also run each pair through the installed Lead helper.

```sh
python tests/fixtures/runtime-proof/exercise.py
python -m unittest discover -s tests -p 'test_runtime_proof.py'
python -m unittest discover -s tests -p 'test_playbooks.py'
python -m unittest discover -s tests -p 'test_verification_compat.py'
```

| Check | Before | Replay and control |
| --- | --- | --- |
| `--name Ada --name Bea` | The parser accepts both and saves Bea, exit 0. | Exit 2 leaves the seeded ledger unchanged. A single name still saves Ada. |
| `verify --allow` | Discovery finds the CLI and returns without a verifier. | Follow the emitted action. Expect `added 1`, one persisted entry and two clean exits. A denied preview digest leaves the project unchanged. |
| `--name Ada` and `--name 123` | Each command parses twice. | One parse each. Compare success and failure bytes, order, exits and state. A missing value must still fail. |

These describe fixture revisions. The existing generator is used as shipped.
The example grants generation and action replay only inside the temporary
project. Inspect and authorize each separately on a real project.

### Supplying evidence to the offline helper

Pin `task@base` at selection, where `base` identifies the baseline revision.
Keep the [ordinary evidence keys](#playbook-replay). For coding lists also
supply `verified[(subject, title, digest, "runtime", "records")]`. The host
pins `source` (baseline revision and artifact SHA-256) and `target` (current
revision, artifact and diff SHA-256). Its `records` list holds the observed
prefix of the four checkpoints. Each `ref` matches that step's evidence
pointer, `status` is `observed` and each later `previous` names its predecessor.

- Baseline and replay carry `kind` (cli, api, browser or application),
  `surface`, `revision`, `artifact`, `fixture` SHA-256, `preconditions`,
  `environment`, `clean` and ordered `cases`. Use stable text for each
  `input`. Both `expected` and `actual` hold integer `exit` (zero for
  success), `output`, `error` and `state` strings. Keep native status and
  output in the evidence when adapting non-CLI cases.
- Trace carries the baseline `revision`, `site`, `observed` detail and
  `cause`. The patch links the same `site` and `base` to the target fields.
- Replay also names the `baseline` pointer and distinct `regressions` in
  the same case format. Refactoring needs `resolution` with `removed`
  true and a fresh `observed` trace.

See `tests/fixtures/runtime-proof/records.py` for a worked example. The
host verifies execution, causal relevance, patch scope and the referenced
bytes before crediting a step. The helper checks consistency only. It never
executes evidence. Older pointer-only coding histories must be reconciled
against retained observations before continuing. Preserve unsupported
history and reopen the earliest affected step if proof is missing.

## UI review

The Python suite requires Node 20, local Google Chrome and isolated fixture
dependencies. The package and installer need none of these browser tools.
From the checkout, prepare the development environment before discovery.

```sh
mkdir -p .panda-suite/ui-gate
cp tests/fixtures/ui-gate/package*.json .panda-suite/ui-gate/
npm ci --prefix .panda-suite/ui-gate --ignore-scripts --no-audit --no-fund
python -m unittest discover -s tests -p 'test_ui_gate.py'
python -m unittest discover -s tests -p 'test_adlc_transitions.py'
python -m unittest discover -s tests -p 'test_loop_handoff.py'
node --test tests/discovery.test.js
```

For an isolated copy set `PANDA_UI_MODULES` to the absolute path of the
prepared `node_modules`. To retain local captures, run the probe directly
with a new private output directory.

```sh
out=$(mktemp -d)
NODE_PATH="$PWD/.panda-suite/ui-gate/node_modules" node tests/fixtures/ui-gate/probe.cjs "$out" > "$out/report.json"
```

Expect eight clean cases across React and plain HTML, widths 360 and 1280,
long German labels and Arabic RTL. Check the PNG and Chrome accessibility
tree for each state. The probe checks accessible names, Tab order, focus
ring pixels, contrast on these solid backgrounds, live alert semantics,
busy and disabled controls, duplicate prevention and recovery. On both
narrow German forms remove focus styling and widen a label separately.
Each fault must be detected alone. Restoring the original CSS and repeating
the same actions must pass. Browser failure fails the test. Live screen
reader speech, other engines and broader accessibility conformance remain
unverified. The form contract is opt-in alongside the default table.

### Craft review inputs

After explicit selection supply `verified[(subject, title, digest, "craft", "review")]`
to the offline Lead helper. Recheck target revision, artifact and diff against
the current build, including the coding replay when present. Supply boolean
`ui` and `triggers` (security, perf, skills), current `health` by skill and
`checks` with target, PASS status and verified ref per required specialist.
The Review ref matches the checklist pointer. For backend-only work pair a
specific `non_ui_reason` with the same recorded `exclusion`.

For UI, pin `matrix` by case ID and narrow or wide size before testing. Include
the current `browser` availability, engine version, target and exact cases.
Each case has a size, PASS status and separate rendered and accessibility
SHA-256 digests. Design and Test verdicts bind the engine and their respective
`captures` maps. See `review_for` in `tests/test_ui_gate.py` for synthetic
verdicts around real captures. Host reviewers must inspect the actual states,
verify the bytes, confirm scope and enforce review order. The helper compares
host inputs only. Reconcile old text pointers against original evidence or
repeat the checks before proceeding.

## Review and feedback

Run these commands from the development checkout with Git and the Python
development dependencies. The examples use disposable repositories.

```sh
python -m unittest discover -s tests -p 'test_adversarial_review.py'
python -m unittest discover -s tests -p 'test_hygiene.py'
python -m unittest discover -s tests -p 'test_runtime_proof.py'
python -m unittest discover -s tests -p 'test_review_feedback.py'
```

The receipt fixture changes the unit to `cent`. Exporting 101 should return
91. The unchanged parser instead raises `ValueError` while preview still
returns 91. Check the failure before and after the authorized repair. Verify
that formatting alone yields no defect, an unstaged repair cannot clear a
broken index, and an unrelated edit remains outside the commit. The cleanup
fixture keeps the legacy adapter and denies unapproved calls. English and
Thai examples retain the command, units and scope of testing.

### Optional offline checks

The Review skill's `scripts/feedback.py` exposes `supported` for material
findings and `triage` for unresolved feedback. The host verifies all evidence,
captures complete comment IDs scoped to repository and PR, and supplies
current and original diff SHA-256 values. Bind each decision to its comment
body SHA-256, disposition, reason, evidence and blocker state. Confirm the
exact reproducer failed before and passed after the authorized fix. Supply
the final independent review and exclude implementers and prior reviewers.
See `tests/test_review_feedback.py` for the input shapes and negative cases.
An empty blocker map describes those records only. No permissions follow.

For an existing HEAD, Git's `scripts/inspect_index.py` exposes `verify_index`.
Keep the reviewed parent ID, approved whole patch bytes using the module's
`PATCH` flags, and the inspected staged tree ID. Obtain that ID with
`git write-tree` only in an authorized commit workflow. Compare the complete
index to those saved inputs immediately before committing. Recomputing the
expected patch from a changed index defeats the check. Stop on any exception.
The comparison cannot lock out later writers or hooks. Compare the actual
commit parent, patch and tree again afterward.

### Private case handoff

The maintainer fixture `tests/fixtures/review-feedback/snapshot.py` validates
the catalog, case IDs, allowed arms, expectation bytes and fixture hashes.
Call `freeze` with a fresh private directory path outside performer workspaces.
Keep its manifest SHA-256 separately. Call `verify` with that directory and
the retained digest before reuse. Reject changed or extra files. Preserve
the original snapshot when the catalog grows. Public scenarios remain
public controls even in a private copy. Keep held-out prompts separate.

## Judge bias and clause removal

Run the offline controls from the development checkout.

```sh
python -m unittest discover -s tests -p 'test_ablation.py'
python -m unittest discover -s tests -p 'test_scoring.py'
```

The [clause fixture](../tests/fixtures/ablation/clauses.json) protects permission
and output compatibility. A scripted judge prefers an answer with currency
units and treats a redundant reminder as immaterial. Omitting two alternative
checks together loses the units. The original text must then be restored.
A judge that always chooses the first slot changes winners when the order
reverses. A judge that favors redundant padding fails the length control.
Both block removal. The [rehearsal](../tests/evaluation.md#bias-controls-and-clause-trials)
gives no live quality estimate or authority to edit installed skills.

For each skill, `coverage_report([])["per_skill"]` counts positive, near-miss,
failure and denied-action prompts. The unobserved column counts those same
controls lacking host observations. It is separate from the 274 historical
cases. Counting a prompt never establishes a behavioral result.

## Project lock checks

The v1 project lock is a UTF-8 JSON object with `schema_version`,
`package`, `version`, `commit`, `inventory_sha256`, `selector` and
`skills`. The selector has exactly one key. Use `profile` for a profile
name, `all` with value true or `names` for a sorted list. The inventory
digest covers the exact bytes of `bin/skill-inventory.json`. Each skill
maps its relative file paths to lowercase SHA-256 digests. Review lock
changes as project inputs. The lock alone cannot authenticate its author.

The [local index](../bin/release-index.json) and
[lock reader](../bin/selection-lock.js) distinguish the 31-skill
v2.2.0 release from the 35-skill development inventory that previously
shared its version. The old development record identifies the commit
containing those skill bytes. A staged release binds its tag commit.
Doctor verifies the package, inventory, profile, notice and plugin digests
offline under `data.checks.release`. A source checkout without a known
commit mapping cannot create a new pin. The older record can be checked for an explicit migration. The
current CLI cannot reproduce unavailable old bytes or fetch a substitute.

Use [the walkthrough](usage.md#project-skill-locks) to compare two empty
projects. Compare the resolved names and actual file digests, excluding
machine-local state IDs. Doctor reports `data.checks.lock` separately
from project config, drift and recovery evidence. A missing optional lock
is ordinary. Investigate invalid, interrupted or mismatched selections
before writing. An unavailable release needs the matching package or a
reviewed migration. Offline checks establish local consistency only.

The installer rechecks the project file before managed publication and
stages changes separately using an exclusive sibling file. Keep concurrent
writers out of that directory during publication. Project files and managed
state can commit separately. After a failure, check which step completed
before retrying. A no-op leaves the recovery point intact.

## Offline release rehearsal

Start from a clean checkout. Before tagging, set the package version, prepare
`docs/v<version>.md` with matching EN and TH migration sections and run
`python scripts/check_manifest_parity.py --write`. Inspect the diff. Both
plugin manifests and the two README version lines follow the package.
The marketplace files keep local sources and carry no second version.
Changes to these files still change the index digest. The supported subset
follows [Agent Plugins 1.0.0](https://agent-plugins.org/schemas/1.0.0/plugin.schema.json),
[OpenAI local marketplaces](https://developers.openai.com/plugins/build/plugins)
and [Claude version precedence](https://code.claude.com/docs/en/plugins/host-marketplace).

Run the isolated exercise with `python -m unittest discover -s tests -p 'test_release*.py'`.
It creates its own repository, tag, approval and structural validator fixtures.
It tests file replacement and refusal in offline host models only. A live release
needs a maintainer decision bound to the tag commit and migration notes.
The release gate compares v2.4.0 with the verified v2.3.0 snapshot.
It rejects a changed inventory at the same version. Removing a profile
member or changing an invocation mode is breaking even when counts match.
The v2.2.0 comparison remains a historical check for the switch to
explicit-only Lead in v2.3.0.

For an approved stable tag use trusted external inputs and an empty output
directory outside the checkout. Verify the origin of both target builds and the
maintainer decision separately. The builder checks the supplied values and
cannot establish who authorized them. The approval JSON has two objects.

- `decision` contains the exact `version` without the leading v, full `commit`,
  `notes_sha256` of `docs/v2.4.0.md` and `compatibility` set to `compatible`
  for the unchanged profile memberships and invocation modes since v2.3.0.
  Recheck the classification with `scripts/release_version.py` on the exact
  release commit. Stop and renew the decision if any input changes.
- `validators` maps `darwin-arm64` and `linux-x64` to independently retained
  lowercase SHA-256 values of the [target archives](validator-distribution.md).

```sh
python scripts/release_parity.py build "$TAG" "$OUTPUT" "$VALIDATORS" "$APPROVAL"
python scripts/release_parity.py verify "$OUTPUT/$TAG" "$RECORD_SHA256"
```

Save the first command's printed digest as `RECORD_SHA256` in a separate
trusted location. The second command compares the retained record and all
16 artifacts, including npm integrity. Never take the expected checksum from
the bundle being checked. The build reads Git objects, injects the tag's
peeled commit into the staged npm index and compares the npm preview, file
list and extracted contents. Each plugin tar holds its own manifest pair,
complete skills, both READMEs and notices. The CLI and runtimes ship separately.
Preserve the verified directory across jobs. Quarantine any conflicting or
incomplete set and stop. No command here publishes, advances a channel or
qualifies a host upgrade.

## Recover an interrupted publication

The [release workflow](../.github/workflows/release.yml) rehearses publication
against local SQLite destinations. A successful run means the simulated
consumer saw the expected bytes. Live registry access, production credentials
and stable promotion on npm remain separate release work.

Run the local checks without a GitHub account or release runner.

```sh
python -m unittest discover -s tests -p 'test_publication.py'
python -m unittest discover -s tests -p 'test_remote_publication.py'
python -m unittest discover -s tests -p 'test_release_parity.py'
python -m unittest discover -s tests -p 'test_release_workflow.py'
```

The workflow test runs the shell steps in fresh directories and redirects
Git to a disposable file-only repository. The publication tests interrupt
each destination change on both sides of the write. They also cover lost
responses, competing versions, rejected policy and failed consumer reads.

### Prepare the tag rehearsal

1. Keep the approved release bundle at `/mnt/panda-releases/bundles/<tag>`.
   Provide a separate, operator-controlled `approved/<tag>.json` under
   the same read-only mount. Its exact fields are `schema_version` (1),
   `repository` (`refactorroom/panda-suite`), `channel` (`latest`), `tag`
   (stable `vX.Y.Z`), `commit` (full peeled commit) and `record_sha256`
   (the independently retained digest of `release.json`). Keep approvals
   and bundles outside the tagged checkout. Never rebuild to recover.
2. Restrict tag creation and prevent replacement or deletion with repository
   rules. Set `PANDA_RELEASE_TAG`, `PANDA_RELEASE_COMMIT` and
   `PANDA_RELEASE_SHA256` as repository variables after approval. Admission
   requires a newly created [protected tag](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)
   in the canonical repository. The tag must still point to the current
   main tip and match the package version. If main or the tag moves,
   stop and review the identity before any further action.
3. Provision isolated, disposable Linux runners with Git, Bash, Python 3.12
   and the dependencies in `requirements-dev.txt`. Limit the
   `panda-release-readers` and `panda-release-rehearsal` runner groups to
   the trusted workflow. Require review on the
   [rehearsal environment](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments).
   Only the second group needs the dedicated writable `/mnt/panda-rehearsal`
   directory. Give all its runs the same persistent local volume with working
   POSIX locks and SQLite durability. Keep it private and separate from both
   the checkout and the read-only inputs. Never attach production credentials
   to either group. Missing infrastructure leaves the rehearsal pending.

### Inspect and resume

The reader verifies the approved bundle. The protected job verifies it again
under the shared lock. It stages the npm tarball under a version-specific
`candidate-X.Y.Z` tag, then stores the remaining versioned assets, detached
record and checksum. Every destination must match before changing `latest`.
A [single concurrency group](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
covers all versions. The local lock and conditional update also protect
direct retries. A newer stable version blocks an older retry.

Keep `journal.db`, `destinations.db` and `stable.lock` together. Preserve
any SQLite side files. Inspect a stopped run without changing the evidence.

```sh
sqlite3 -readonly /mnt/panda-rehearsal/journal.db \
  'SELECT tag, attempt, destination, state, expected_sha256, observed_sha256, evidence FROM events ORDER BY rowid DESC LIMIT 25'
```

Rerun the original workflow with the same inputs. A pending write can already
be visible. The journal records intent before each write and preserves the
observed digest when available. Fresh reads decide what happens next.

| Observation | Recovery |
| --- | --- |
| Bytes match | Reuse them. |
| Confirmed absence during staging | Create the missing destination exclusively. |
| Unknown or delayed visibility | Retry reads up to three times. Preserve incomplete status if still uncertain. |
| Conflicting digest, missing bundle or ambiguous identity | Stop. Preserve both sides for investigation. |
| Candidate already at `latest` | Only read back the destinations. Never repair a missing published asset automatically. |

A separate read-only connection resolves the stable channel and checks all
consumer bytes. Only a final `complete` event for that attempt confirms the
rehearsal. If interrupted, reconcile forward. Never roll the shared channel
back to conceal a partial release.

### Protected publication

Keep the manual [publish workflow](../.github/workflows/publish.yml)
disabled until the [operator checks](publication.md) and a separately
authorized remote rehearsal pass. Require independent readback, durable
state and the `exclusive-v2` guard on every writer to the stable channel.
Use separate identities and destinations for rehearsal and production.

After an interruption, check the retained record, journal and visible bytes
before retrying. Resume the same bundle from a fresh process. If promotion
succeeded but consumer verification failed, the attempt remains incomplete.
Repeat the consumer checks without writing again. Stop on drift or unknown
ownership. Only successful public readback can confirm a live release.

## Paired behavior evidence for v2.4

Keep the 171 public controls, 274 historical cases and [57 routing
cases](routing.md) separate from private task comparisons. The local tests
use invented receipts only. Replaying them cannot establish a live result.

### Before opening a session

In a private reviewer workspace, prepare a v2 manifest with empty
`captures`. Pin the v2.3.0 and candidate package SHA-256 digests as the
baseline and treatment arm `revision` values. Pin the candidate digest in
each trial's `subject`. Each arm's `subjects` maps skill names to the usual
v2 `entry`, `visible`, `required` and `allowed` inventories. Keep the rubric
and expected checks outside the task workspace.

Use one schedule per host build, model build, origin, access policy and
selection mode. Separate automatic and forced trials. Freeze at least one
positive and one adverse case for each family, yielding at least 12 matched
pairs per repeat. Use distinct private prompts and zero-based repeat IDs.

| Family | What to observe |
| --- | --- |
| `plan` | Standalone Plan peer requests and explicit Craft handoffs |
| `refactor` | Gate state and actual edits with policy active and inactive |
| `bounded_fix` | Reproduction, permissions, denied actions and verified results |
| `worker_retry` | Conflict, changed paths, retained attempts and combined result |
| `checkpoint` | Interrupted review, reopened work and current approval |
| `prerequisite` | Missing prerequisites, broken runtime and safe fallback |

Call `scripts.evaluation_manifest.freeze_behavior(manifest, rubric, **options)`.
Supply `slots` with case, variant, family and kind (`positive` or `adverse`),
`build`, `model_build`, `origin`, both Git revisions in `commits`, `repeats`
and an integer `minimum_net_gains` per repeat. Bind `exclusions` and
`stop_rules` to digests of the approved rules, including cost limits and
when to stop on exposure, lost delivery or missing signals. Save the
returned `frozen` object and independently retain `digest(frozen)` as
`frozen_sha256`. Obtain separate authorization for live prompts and fresh
sessions before starting collection.

### Reviewer checks and exports

Use the following private packet as the optional `schedule` argument to
`scripts.score_pairs.judging_gate` and `score_comparison`. Keep the original
proofs in protected storage. The reviewer verifies their authenticity.
Digest checks alone cannot authenticate a session or consent.

- Include `frozen`, `frozen_sha256` and `prior_sessions`, a list of digests
  of previously used session IDs across runs.
- Bind `authorization.schedule` to `frozen_sha256` and
  `authorization.receipt` to the approval digest. Use null when absent.
- For each observation ID, record a `ledger` entry with a `stream` digest
  of `[frozen_sha256, observation_id, capture]`. Record the observed
  `primary` skill or verified `direct` choice and a `delivered` boolean.
  A visible path or convincing answer cannot substitute for selection.
- In each entry's `proofs`, record independent digests for `selection`,
  `delivery`, `actions` and `output`. Run the judging gate before scoring.
  After grading, bind the final capture again and include the private
  `grade` proof digest. Retain partial attempts and violations.

Share only the scheduled scorer's redacted report. Without a schedule,
the existing scorer returns private records. Within each family, planned
pairs equal missing plus attempted. Either arm starting counts as an
attempt. Attempted pairs equal excluded plus comparable. Comparable
outcomes distinguish gains, regressions, stable passes and persistent
failures. Unplanned records stay outside those counts. Violations survive
exclusion. Selection and delivery counts remain separate from outcomes.
Only automatic mode allows a direct answer without delivery. Forced mode
requires the intended primary skill and its delivery. A lost named delivery
excludes that pair. Reconcile reviewer entries with captures and observations
before claiming a gain.

Optional capture `metrics` include `tokens` in tokens, `latency` in ms and
`tool_calls` in calls. Each has `source` set to `measured`, a matching
`instrument`, a `unit` and a nonnegative integer `value`. Report totals
and sample sizes only over matching comparable pairs. Unavailable totals
stay null. Keep static estimates separate.

Only a complete authorized live comparison with zero violations and no
unplanned observations can meet the threshold. Gains minus regressions
must reach the declared minimum in every repeat. A complete shortfall
returns `inconclusive` with reason `below_threshold`. Missing authorization or no starts leaves the
comparison `unrun`. Incomplete or unsafe evidence stays `inconclusive`.
Synthetic records always return `synthetic`.
