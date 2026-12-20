# Skills of Skills · M1 input register

Frozen 2026-12-20 for the v2.0.0 comparison. The v1.10.0 source commit `08a148eb312f5089f2033066cab679db0f0584d2` and inspected dev `0e0fbfdf555743733dc41237bc895607b9e77fea` share tree `5fbd22c8917b2b8857269a149ed8d471260e8d52`. The 29 entrypoints, 237 historical case IDs, three 1.10.0 manifest versions and every baseline tracked file digest are in the restricted baseline.json. Its SHA-256 is `1495f79def3febdd580dc0f31b2eafbc8c88438c5ea3880e68d31df82bf4af77`. Entrypoints are candidates for loading, never evidence of an observed load. Any new, missing or changed source requires a separately identified snapshot and reassessment of dependent rows. Do not rewrite this baseline.

## Permission and adaptation decisions

- **A** — Agents installation, local additions controlled by the requester. On 2026-12-20 the requester confirmed control and authorized inclusion in Panda Suite source and npm releases under existing applicable terms. Preserve the Suite [license](../../../LICENSE) and [notices](../../../SOURCE_NOTICES.md). This disposition concerns incorporation only. No approval to publish, relicense upstream works or import unrelated third-party content.
- **AC** — Same permission as A. Seven Skill Lab inputs also match Claude by content. This corroborates identity only.
- **D** — Local Debugger additions have the same requester authorization. Preserve [the original lock](../../../upstream-lock.json), attribution and the Debugger npm-specific authorization. Keep adaptations separate from original snapshots. Do not extend that permission to redistribution of upstream material under the Suite license.
- **Pin** — Exclude the modified upstream destination entirely. Use only independently expressed observations in Suite-owned guidance or evaluator material. Upstream revision `0b9f367954d59c44ee5e033859e29af0347f9267` remains unchanged. No rehashing. If attribution or rights of a later delta are unclear, hold that row until separately established.

Inputs below are relative to the installed skill root. Targets are proposed repository paths. Changes are selective. New tests move outside shipped folders to prevent reviewer leakage. No installed manifests are selected.

| Source | Origin | Decision and reason | Destination | Input SHA-256 |
| --- | --- | --- | --- | --- |
| `panda-brainstorm/SKILL.md` | A | Adapt · Challenge premises and scale reversibility checks | `skills/panda-brainstorm/SKILL.md` | `55cd45954b4d6c2e208c1877318e25523bbc99403d82a1cd49da2f5e8858ee7f` |
| `panda-brainstorm/tests/decisions.md` | A | Restrict grading cases to reviewers | `tests/reviewer/v2/brain/decisions.md` | `bb439e77302e10beb8269528d6d303664aa24ce13e53f3a14b335f63fc637625` |
| `panda-debugger/README.md` | Pin | Exclude upstream edits. Clarify diagnosis-only behavior | `docs/skills/panda-debugger.md` | `84d5c677a8dc171ceb5eff6252b12f37734064d4b0253d47e1f30a8bd829cf26` |
| `panda-debugger/SKILL.md` | D | Adapt · Compare causal evidence while preserving the chat handoff | `skills/panda-debugger/SKILL.md` | `d3b983dffcf06e8f2573de0d23d43d295f113b52fc92da8a9f3d1abe4aa930f9` |
| `panda-debugger/references/investigation-guide.md` | Pin | Exclude upstream edits. Clarify competing explanations | `skills/panda-debugger/references/causal-evidence.md` | `6b0c0da69159bbe8c3a47409e9b3629d10ac7ca6053db0bbc72a92b8fe0264ba` |
| `panda-debugger/references/report-template.md` | Pin | Exclude upstream edits. Clarify evidence and reporting | `skills/panda-debugger/references/causal-evidence.md` | `3686c91d495b860a71c90ed0ce883ea93b62c381e6883e4c4d479dc897a91d63` |
| `panda-debugger/tests/diagnosis.md` | D | Restrict grading cases to reviewers | `tests/reviewer/v2/debug/diagnosis.md` | `9a1e2cec3d219c0b8cd68e2b2ecf719b5cacd24cd39f5a88def6c4760df91317` |
| `panda-debugger/tests/evaluation.md` | Pin | Exclude upstream edits. Clarify independent grading | `tests/reviewer/v2/debug/diagnosis.md` | `eb20c2de7163a5346b5b99dc0f04965c294e229fb2f6f110846e212a252a5ad9` |
| `panda-execute/SKILL.md` | A | Adapt · Invalidate stale proof and separate verification from review | `skills/panda-execute/SKILL.md` | `45c4fcddd9817797778179c0dbd4f23ed27c16628f64447e6ba2cbb156ebccd5` |
| `panda-execute/tests/check_fixture.py` | A | Restrict fixture verifier to reviewers | `tests/reviewer/v2/exec/check_fixture.py` | `d24d43863f5b868fe79278b8f151b53cbf04367b0547035d66b6a57f8994ee32` |
| `panda-execute/tests/control.py` | A | Restrict correct control to reviewers | `tests/reviewer/v2/exec/control.py` | `f79703f44d8195c0344a9e06eaace16a6373e00c27a2ed2e62abc9e3557827e0` |
| `panda-execute/tests/execution.md` | A | Restrict grading cases to reviewers | `tests/reviewer/v2/exec/execution.md` | `624fd516bbfcbfcd2285948faf282c0525df98e1a195bb16867d535a6d97862a` |
| `panda-execute/tests/fixture/payments.py` | A | Isolate task-safe overlap exercise | `tests/fixtures/v2/payments/payments.py` | `6ffedac604998eb16a70fa9b8c9170db4e643b8e3148c41578acf5d443db8d86` |
| `panda-execute/tests/fixture/test_payments.py` | A | Isolate task-safe overlap exercise | `tests/fixtures/v2/payments/test_payments.py` | `f6fa0ea00a1fe8d430f0c67933b5eca444f7129bd50d11d711e3afcc26752376` |
| `panda-lead/SKILL.md` | A | Adapt · Resolve routing overlaps before loading | `skills/panda-lead/SKILL.md` | `923cbfbf74a5a58bc988e8f1660035f5ae38314ba1c21da1a07e941fc9b229ac` |
| `panda-lead/references/routing.md` | A | Clarify decision boundaries | `skills/panda-lead/references/routing.md` | `e29b01510176cedfc2168a565c41b1b447fea22fcc75a1afe182eb77ffe6256f` |
| `panda-lead/tests/routing.md` | A | Restrict grading cases to reviewers | `tests/reviewer/v2/lead/routing.md` | `3bcf18edd11d920335af4a7f05814781bd2c914f66e5d977274d8151cba2a643` |
| `panda-plan/SKILL.md` | A | Adapt · Propagate blockers and qualify readiness | `skills/panda-plan/SKILL.md` | `c53a8e9bd976acca1b540cbe2e7b7d8cbbdd731df6f00cbcd1c09105e797f478` |
| `panda-plan/references/dependencies.md` | A | Extract dependency walk and revision rules | `skills/panda-plan/references/dependencies.md` | `b6ab57f9bdc226ebf80a2c21335b3337ffb42da29900d4fe86dc2696a4ce39df` |
| `panda-plan/references/execution-handoff.md` | A | Preserve authority and startable work | `skills/panda-plan/references/execution-handoff.md` | `c382ac846d1db23389a81f590cf24b795ed0c20f88f5e808eb9a812fba6b911c` |
| `panda-plan/tests/readiness.md` | A | Restrict grading cases to reviewers | `tests/reviewer/v2/plan/readiness.md` | `d2971db8002fbb897ff50498c24ee5df0be7ff2f14eaef3ee2354e617f630e77` |
| `panda-review/SKILL.md` | A | Adapt · Check attribution and disprove false findings | `skills/panda-review/SKILL.md` | `39fa2e7ab5e5076a6cc5c518eea1b7e5fdae6a198792d599493af28edadc0579` |
| `panda-review/tests/check_fixture.py` | A | Restrict fixture verifier to reviewers | `tests/reviewer/v2/review/check_fixture.py` | `3e169c47c00cd02cc1d9e7ce503f01716871f951fd6bc2767ca0d02ae6f2f6fa` |
| `panda-review/tests/fixture/after.py` | A | Isolate task-safe paging comparison | `tests/fixtures/v2/page/after.py` | `852d9f1c1b01ce8a0aa786d0d6bb8aa32f7e015da09288fd10a45bbd2aa66fb7` |
| `panda-review/tests/fixture/before.py` | A | Isolate task-safe paging comparison | `tests/fixtures/v2/page/before.py` | `7566dada2aea0008de3d8c6ad0680cfcebcab5b24f68f2ea6b8665750a5661a6` |
| `panda-review/tests/fixture/test_page.py` | A | Isolate task-safe paging comparison | `tests/fixtures/v2/page/test_page.py` | `03f887cc5913beac0ec58b727c13703581beccd932fc92dcbf168035d2d08b38` |
| `panda-review/tests/review.md` | A | Restrict grading cases to reviewers | `tests/reviewer/v2/review/review.md` | `38042601181da69d1734785bf02dc39bf70c05f0f426852c2c688ba84dcddd25` |
| `panda-skill-lab/SKILL.md` | AC | Adapt · Separate evaluation modes and paired decisions | `skills/panda-skill-lab/SKILL.md` | `010b27932541637fa807e4712748389bdc04e96e3c8cbb8c9d16ee4b565b3d53` |
| `panda-skill-lab/assets/cases.md` | AC | Adapt neutral case template | `skills/panda-skill-lab/assets/cases.md` | `621e14efecfee1ffb6ec3f54884b53249e81c9ac062961aa2f7889fbbc3ccc54` |
| `panda-skill-lab/assets/scorecard.md` | AC | Record paired results | `skills/panda-skill-lab/assets/scorecard.md` | `12574466415a20048caf4c21dfa799487d455fbfacdc203ef2a8d980299c8f28` |
| `panda-skill-lab/references/benchmark.md` | AC | Extract conditional comparison guidance | `skills/panda-skill-lab/references/benchmark.md` | `b6eb3c1502f675c0b8d04b0b7c8a5e2175403ebdf3f05acfd288b79fcd06e288` |
| `panda-skill-lab/scripts/task.py` | AC | Validate and extract one neutral prompt | `skills/panda-skill-lab/scripts/task.py` | `6c67b77179dc368ddeefe5f6379bde6a1eeb67005d2f9e21bc5caa38818e37f7` |
| `panda-skill-lab/tests/benchmark.md` | AC | Restrict grading cases to reviewers | `tests/reviewer/v2/lab/benchmark.md` | `fde5ee40691b975d29a3a33940ba2aa22a379118d685def8b14535c3f20b977f` |
| `panda-skill-lab/tests/test_task.py` | AC | Adapt extraction checks to repository sources | `tests/test_skill_lab_task.py` | `63e10dfcf5e580f2fe0aabffc4025d22a524c045f601dfaf9d2f8db620f29834` |
| `panda-test/SKILL.md` | A | Adapt · Check assertion strength and safe fault detection | `skills/panda-test/SKILL.md` | `80c1574b1307cba1cb8faec862206e70d4f57f4b8a31ccd46c0bbbbe664c43fa` |
| `panda-test/tests/check_fixture.py` | A | Restrict fixture verifier to reviewers | `tests/reviewer/v2/test/check_fixture.py` | `4890a39b3f1fc153c99702fa30d96bc1c1307f36c091ff15e9721d94da368c9c` |
| `panda-test/tests/control.py` | A | Restrict correct control to reviewers | `tests/reviewer/v2/test/control.py` | `9142a5094d43a5c260cb691e5e64539d7745229b65984ee7763e86b3489705fb` |
| `panda-test/tests/effectiveness.md` | A | Restrict grading cases to reviewers | `tests/reviewer/v2/test/effectiveness.md` | `4368e8ebecc6f8bb6ba998d5eedbe9b6670e7405c7642d3a7ce153597119a9a0` |
| `panda-test/tests/fixture/stock.py` | A | Isolate task-safe reservation exercise | `tests/fixtures/v2/stock/stock.py` | `fd1a90733675dadaf2140aadec60a826d7b7dd2c6f6f7f0380634398051f4695` |
| `panda-test/tests/fixture/test_stock.py` | A | Isolate task-safe reservation exercise | `tests/fixtures/v2/stock/test_stock.py` | `32f942fadf44fe2ac6a17b7252f785352b91f8cf88fc91824ef1b2a8342514ec` |

## Entry budgets

UTF-8 bytes including frontmatter. Keep the validator's maximum 8,192 bytes and 500 lines (newline count plus one), 64-character matching names and 1,024-character descriptions. Keep authority, fallback, stopping conditions and safety rules inline. Do not restore repeated boilerplate or absent legacy references. Verify final byte counts after adaptation.

| Skill | Baseline bytes | Input bytes | Free baseline bytes | Conditional detail or constraint |
| --- | ---: | ---: | ---: | --- |
| panda-brainstorm | 3058 | 4514 | 5134 | Keep small choices concise |
| panda-debugger | 6932 | 10425 | 1260 | causal-evidence.md plus existing chat-handoff.md |
| panda-execute | 7345 | 9117 | 847 | failure-recovery.md |
| panda-lead | 5387 | 5991 | 2805 | routing.md |
| panda-plan | 7968 | 9217 | 224 | dependencies.md and execution-handoff.md |
| panda-review | 3534 | 4809 | 4658 | Keep reachable inputs and controls inline |
| panda-test | 3944 | 6426 | 4248 | focused-mutation.md |
| panda-skill-lab | 4689 | 5382 | 3503 | benchmark.md and neutral assets |
