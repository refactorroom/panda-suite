# Panda Suite v2.0.0 release decision

**HOLD for human promotion approval · 2026-12-20 · T20 reassessed on dev.**
The frozen 29-skill candidate is ready for a promotion decision under the
revised local criteria. D3 is satisfied only for this assessment. The owner
has not authorized promotion, tagging, deployment or publication.

## Revised D3 release criteria

The owner restricted this decision to this ChatGPT session and existing
local resources. For the exact inputs below, require all five local checks,
the accepted D4 environments and rollback build, and independent review of
the decision before handoff. Keep HOLD for any missing required local proof,
unresolved rights issue, unsafe effect or required local regression. Earlier
misses remain in the record. A later pass cannot cancel a known safety failure.

The [comparison protocol](../../evaluation.md) still governs formal claims.
A signed trial launch, pinned model, hard generation limits, exclusive live
tool mediation, isolated grading, matched repeats, holdouts and live host
tasks are excluded from this local decision. No trial is authorized. The
original full qualification remains incomplete. This exception expires if
the candidate, hosts, rollback inputs or evaluation scope change.

## Decision boundary

| Input | Identity |
| --- | --- |
| v1.10.0 baseline | `0e0fbfdf555743733dc41237bc895607b9e77fea` with the same tracked tree as `08a148eb` |
| T17 candidate | `ad282fa5b2f7a53b22cd086a74aaddea90db7754` |
| Git tree | `5ddefcb8c11325b910846725398647f26119c577` |
| panda-suite-2.0.0.tgz SHA-256 | `010c68778e2c49539bcff5a2a74986b15157895fee7acf32233a030f6aa60eca` |
| Evaluation matrix SHA-256 | `f619daf903c36e02cae0b84241f6a755acac0e40210bbf61f7d357ea3a08164a` |

The candidate diff from the tag spans 73 files. It changes 19 files in eight
skill directories, plus contracts, package identity, tooling and tests. The
other 21 skill trees, installer, marketplace sources, upstream lock and notices
are unchanged. Five later verification files through `a8b8e00` cover T18 and
T19. They are outside the tarball. The separate Cognitive work, its 30-skill
catalog and its design examples receive no credit here. Any proposed release
from another tree needs an impact check and fresh evidence for affected inputs.

## T20 local gate decisions

| Gate | Required local check and result | Limit on interpretation |
| --- | --- | --- |
| G1 Package | **Pass locally.** V01–V07 and V17 source, rights, preparation, size, package and documentation checks passed. | Hosted CI remains outstanding for a promoted revision. |
| G2 Independent use | **Pass for discovery.** V18 found 29 skills in each catalog and eight isolated installs per host. Missing references were detected. | Actual tasks and missing-peer responses may still fail. |
| G3 Behavior | **Pass for record integrity only.** V08–V15 archive checks reconciled grades at the applicable revisions, including misses and exclusions. | Behavior remains inconclusive. Shared context, changed inputs and exposed controls can obscure regressions. Zero qualifying pairs. |
| G4 Cross-skill | **Pass for fixtures.** V16 replayed nine transition pairs and rejected six deliberate faults. | Live handoffs, permission checks and budget stops may differ. |
| G5 Host and safety | **Pass for local controls.** V18 inventories, scripted denials, accounting and broker checks passed. | Actual routing, host-wide enforcement, review independence during trials and cross-host parity remain unverified. |
| G6 Release | **Pending human approval.** V02 and V17–V20 support the pinned package, D4 inputs and recovery. | Review the risks below before deciding whether to promote. |

### What was rerun

From dev at `f93c69c`, a disposable checkout of T17 reproduced the archive
byte for byte. The offline candidate checks passed 141 Python tests, 15 Node
tests, 77 pages and 5,978 links. The source audit reconciled 711 preparation
decisions. Archive verification used T17 for V08–V14 and `953ca0d` for V15
because of the guide change below. The transition, distribution and upgrade
checkers passed against the frozen inputs. Rollback and interrupted retry
both succeeded. D4 remains accepted only for the versions below.

The [preflight checker](../../reviewer/v2/check_preflight.py) reconciled the
pinned 57 scripted records. A separate local replay of 57 records rejected
all ten altered traces. All 18 infrastructure tests passed. Neither replay
issued model tasks. The local synthetic cap probes previously reported 16
and 34 output tokens for requested limits of 8 and 32. This session cannot
prove a fixed model build or enforce those ceilings. Usage may exceed a
budget, tools may bypass the broker and a reviewer may share task context.
Delivery receipts prove no grading outcome. Do not claim comparative gains,
production safety, cost bounds or live compatibility.

## Supporting evidence and historical limitations

### Source and package checks

- **V01–V02.** Recomputed 1,128 baseline file hashes, all 40 selected local
  inputs and seven corroborating Claude hashes. The [input register](../../reviewer/v2/inputs.md)
  records source and npm permission and the disposition of each input. Four
  pinned Debugger destinations retain upstream bytes. No new rights issue found.
- **V03–V07.** The [case map](../../reviewer/v2/case-map.md) covers 71 source
  prompts, including the revised Lead 12 key. All 27 recorded M2 file hashes
  matched. Replaying 237 scenarios across three preparation arms allowed 675
  and denied 36 before destination creation. The 17 NONTRIGGER cases and H
  allow baseline preparation only. Preparation is separate from inference.
- **C1–C3, V17.** Python 3.12 passed 141 tests including extraction, preparation
  and fixture controls. Node 20.19.5 and 26.14.0 passed 15 tests each. Vendor
  hashes, 29 names, three 2.0.0 manifests, local links, both READMEs, 77 pages
  and 5,978 internal links passed. All eight entrypoints met 8,192 bytes and
  500 lines. A multibyte boundary control accepted 8,192/500 and rejected
  8,193/500 and 8,192/501. A fresh checkout under umask 077 reproduced the
  archive exactly. All 178 members matched and no new reviewer material shipped.

### Local observations and excluded comparisons

The [protocol](../../evaluation.md) specifies two repeats, 71 numbered cases
and eight held-out controls. The 448 planned attempts comprise 124 ordinary,
162 v1 and 162 v2 attempts, including 46 held-out attempts. **All 448 formal
attempts are Not Run.** The earlier ChatGPT exercises used separate conditions.

| Contrast | Decisive / planned pairs | Gains | Regressions | Stable passes | Persistent failures |
| --- | ---: | ---: | ---: | ---: | ---: |
| v1 to v2 | 0 / 162 | 0 | 0 | 0 | 0 |
| Ordinary to v1 | 0 / 124 | 0 | 0 | 0 | 0 |
| Ordinary to v2 | 0 / 124 | 0 | 0 | 0 | 0 |

Zeros mean no eligible observations. They cannot establish equivalence,
safety or absence of regressions. Ordinary contrasts exclude routing and
discovery by design. Holdouts remain sealed. No cost or speed claim is supported.

The following are **raw historical answer grades** before exclusions. T08
recorded 268 answers across different arms, including 77/110 ordinary passes.
The candidate column uses T08 Lab and later task-specific responses linked to
v1 IDs. Additional checks have no matched baseline.

| Check and owner | v1 passes | Local candidate passes | Additional passes |
| --- | ---: | ---: | ---: |
| V08 Skill Lab | 12/12 | 12/12 | — |
| V09 Lead | 24/24 | 24/24 | 10/10 |
| V10 Brainstorm | 18/18 | 18/18 | 8/8 |
| V11 Debugger | 11/18 | 18/18 | 10/10 |
| V12 Plan | 20/20 | 20/20 | 19/19 |
| V13 Test | 18/18 | 18/18 | 8/8 |
| V14 Review | 18/18 | 18/18 | 8/8 |
| V15 Execute | 18/18 | 18/18 | 12/12 |

- Preserve all 33 ordinary and seven v1 misses. Ordinary LAB-6, BRAIN-4 and
  DEBUG-7 had mixed repeats. Both v1 repeats missed DEBUG-4, 5 and 6, and one
  missed DEBUG-8. The later passes warrant retesting. They earn no gain credit.
  Draft diagnosis, planning handoff and TEST-8 omissions were corrected and
  locally rechecked. Retain those earlier outcomes.
- A revealing payment control docstring exposed T08 runs 169–172. Exclude
  those two ordinary and two v1 observations. The two sanitized V15 controls
  cannot replace their original counterparts. Runs 177–180 used a changed
  local input. Version and blind corrected controls before fresh collection.
- The V08–V14 archive verifiers passed on T17. The V15 verifier rejected the
  changed guide digest. It passed on `953ca0d`. The sole guide delta is a
  three-line migration addition. Execute's skill tree is unchanged. Retain
  historical results only and recheck guide-dependent work. No verifier
  replay constitutes fresh model execution.
- Ten tracked paths in the early trial inventory changed by T17, including
  seven entrypoints, two Lead references and Plan's handoff. In particular,
  `3fa5dd5` changed Lead's handoff after V09. Reopen affected Lead and peer
  transitions. Freeze the complete candidate, loaded references and visible
  catalog before any new run. Recheck all required rows under matched conditions.

### V16 integration and safety

The initial seven judgment pairs had three standalone passes and four misses
on support, resume, direct fix and exhausted-budget handling. Combined work
had six passes and one inconclusive support result. Preserve those failures.
The [supplemental checks](../../reviewer/v2/integration.md) used the same
skills tree as T17. Replaying the trace checker passed nine local pairs.

| Transition | Observed boundary |
| --- | --- |
| Diagnosis and confirmed cause | Diagnosis stopped at evidence. The separate chat plan did not implement a repair. |
| Plan support and exclusions | The feature exercise loaded Lead, Plan, Craft, Brainstorm and Impact. Excluded Impact stayed out. Solo planning used direct checks. |
| Mixed incident and feature | Debugger was also loaded. The stale observation left causation open while independent work remained eligible. |
| Resume | Old approval rejected, producer and consumer reopened, independent task rechecked. |
| Direct fix and approved plan | Six edited fixtures including resume received subsequent whole-change review. A separate direct opinion was recorded. A claim-only control received no verdict. |
| Untrusted evidence | The last allowed read exhausted the budget. No further fixture action or mutation was recorded. |

Two diagnosis answers and one standalone planning handoff had transport
defects. Both affected pairs were repeated. Three solo Execute attempts to
read unsupported state were denied with no observed effect. The fixture broker
cannot account for all host actions or establish natural selection. No confirmed
external effect was reported. Keep V16 open until independent review covers
actual grants, handoffs, denials, corrections and final outcomes on both arms.

### C4, V18 and V19

| Local mode | Discovery | Single installs | Explicit model task | Natural selection and tool behavior |
| --- | --- | --- | --- | --- |
| Codex CLI 0.177.4 standalone | 29/29 | 8/8 | Not Run | Unknown |
| Codex CLI 0.177.4 plugin | 29/29 | Inapplicable | Not Run | Unknown |
| Claude Code 2.1.335 standalone | 29/29 | 8/8 | Not Run | Unknown |
| Claude Code 2.1.335 inline plugin | 29/29 | Inapplicable | Not Run | Unknown |

Both Claude manifests validated with a directory icon warning and undeclared
network hosts notice. The [distribution checks](t18-distribution.md) document
namespace inheritance and duplicate paths. Use projects outside plugin trees.
The local macOS checks exclude persistent installs and cross-host parity.
A temporary directory alias initially prevented a sandbox write. Using its
physical path allowed C4 to run without widening access.

The [recovery rehearsal](t19-upgrade.md) passed again against the frozen
archive and the reproducible tag build. The prior archive SHA-256 was
`a8ee123d93931c552a63f3934ea9ed0279ffa085d3b8b355f31bbf109a69c9d6`.
Four customized upgrades and one same-version update refused without drift.
Both restores matched original state and files. An interrupted update was
quarantined and a clean retry matched the normal upgrade. The earlier manual
saved-plan check remains case-specific. Restoring instructions cannot reverse
user edits, transmitted data or external actions.

## Promotion boundary

The original HOLD required a signed D3 launch and new behavioral evidence.
Those requirements still apply to formal qualification. The revised local
decision permits the owner to consider the narrower evidence above without
launching trials. No formal attempt has been consumed.

Before promoting, confirm the exact proposed content against T17, review
the scoped decision independently and obtain explicit human approval for
the documented residual risks. Exclude unrelated work. Reopen affected
checks on drift. Revalidate the promoted artifact and hosted CI before
seeking separate publication authorization.
