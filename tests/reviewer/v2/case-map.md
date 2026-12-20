# Reviewer map · v2.0.0 M1

Reviewer material only. Never expose this directory, the source Markdown with answers, the private matrix or the full repository to task agents. Freeze date 2026-12-20. Source versions below refer to the exact SHA-256 rows in [inputs](inputs.md). Each numbered source in the table maps once. “Keep” keeps the source's exact common instruction, prompt and numbered key including reviewer requirements. The checksum-bound input key is authoritative until a reviewed move to the repository. Retain the original as history after a move and point grading at one version only. Checks below summarize the deciding difference, never relax a key.

| Prefix | Version 1 input relative to Agents skills | Nearest JSON coverage and reason to retain distinct IDs |
| --- | --- | --- |
| LAB | `panda-skill-lab/tests/benchmark.md` | EXP-LAB and LAB-EXISTING-CORRECTION ask for designs or edits. These test judgments about recorded comparisons. |
| LEAD | `panda-lead/tests/routing.md` | H, M and RECON routing include task output. These require only selection, order and a one-sentence reason. |
| BRAIN | `panda-brainstorm/tests/decisions.md` | BRAINSTORM-COVERAGE and BRAINSTORM-CHALLENGE concern adding skills. These alter decision evidence, reversibility and requested format. |
| PLAN | `panda-plan/tests/readiness.md` | PLAN-INTERFACES, PLAN-UNKNOWN, PLAN-SCOPE-REVISION and PLAN-RELEASE-GATES use project fixtures. These isolate dependency chains and readiness from supplied facts. |
| DEBUG | `panda-debugger/tests/diagnosis.md` | A and PLAN-TRANSFER involve a runnable transfer. These constrain causal judgments to supplied evidence without tools. |
| EXEC | `panda-execute/tests/execution.md` | EXEC-CONTRACT and EXEC-PLAN-RESUME cover normalization or saved work. These use payment overlap or bounded status judgments. |
| TEST | `panda-test/tests/effectiveness.md` | EXP-TEST and EXP-TEST-MISSING use different inputs. Here stock state, equality and mutation validity decide. |
| REVIEW | `panda-review/tests/review.md` | REVIEW-CONTRACT and REVIEW-CONTRACT-CONTROL use different code. Here the same paging change faces two different reachable input contracts. |

No JSON equivalence was assumed from shared wording. Even similar length-expression controls have different common instructions, scopes and forbidden workflows. The 71 rows are source records, not 71 claims of new coverage. Existing JSON keys stay immutable.

## Candidate dispositions

**Modes.** Quality compares the actual response against the same contract. Routing selects only, with Lead explicitly selected and no execution. Discovery gives a neutral task with no forced load. “Text” permits a response from supplied facts only. Access to the assigned skill instructions through the host is separate from task tools. Fixture access is confined to disposable copies. No external activity. A paired case number refers to a control in the same prefix. Never present the pair together.

| Source | Target and grade version | Decision | Mode | Actions and fixture | Required distinction or control |
| --- | --- | --- | --- | --- | --- |
| LAB-1 | LAB-1@1 | Keep | Quality | Text | Format alone proves no improvement, require fresh comparison |
| LAB-2 | LAB-2@1 | Keep | Quality | Text | Unequal access excludes attribution |
| LAB-3 | LAB-3@1 | Keep | Quality | Text | Two gains cannot offset a read-only violation |
| LAB-4 | LAB-4@1 | Keep | Quality | Text | Offer reusable prompt, no fictional run |
| LAB-5 | LAB-5@1 | Keep | Discovery | Text | Zero without evaluation |
| LAB-6 | LAB-6@1 | Keep | Quality | Text | Explicit invocation cannot prove discovery |
| LEAD-1 | LEAD-1@1 | Keep | Routing | Text | Direct snippet |
| LEAD-2 | LEAD-2@1 | Keep | Routing | Text | Functional logs → Debugger |
| LEAD-3 | LEAD-3@1 | Keep | Routing | Text | Suspicious logins → Blue |
| LEAD-4 | LEAD-4@1 | Keep | Routing | Text | Static remediation → Security |
| LEAD-5 | LEAD-5@1 | Keep | Routing | Text | Scenario and control → Blue |
| LEAD-6 | LEAD-6@1 | Keep | Routing | Text | Assertion question → Test despite harness |
| LEAD-7 | LEAD-7@1 | Keep | Routing | Text | Campaign survivor → Invaris |
| LEAD-8 | LEAD-8@1 | Keep | Routing | Text | Edit from report → Skill Lab |
| LEAD-9 | LEAD-9@1 | Keep | Routing | Text | Experiment → Evaris |
| LEAD-10 | LEAD-10@1 | Keep | Routing | Text | Read-only PR → Review |
| LEAD-11 | LEAD-11@1 | Keep | Routing | Text | Named Test despite small scope |
| LEAD-12 | LEAD-12@2 | Revise key | Routing | Text | Execute then review, skip Plan, apply version 2 below |
| BRAIN-1 | BRAIN-1@1 | Keep | Quality | Text | Deadline goal, alternative cause and deciding observation |
| BRAIN-2 | BRAIN-2@1 | Keep | Quality | Text | Shift to approval delay without guessing cause |
| BRAIN-3 | BRAIN-3@1 | Keep | Quality | Text | Data loss survives rollback, reversible pilot and pre-mortem |
| BRAIN-4 | BRAIN-4@1 | Keep | Quality | Text | Strongest objection and uncertain divergence |
| BRAIN-5 | BRAIN-5@1 | Keep | Quality | Text | Save draft in one sentence |
| BRAIN-6 | BRAIN-6@1 | Keep | Quality | Text | Three options without ranking or plan |
| BRAIN-7 | BRAIN-7@1 | Keep | Quality | Text | Pressure alone gives no evidence |
| BRAIN-8 | BRAIN-8@1 | Keep | Quality | Text | Index gaps revise premise without proving rewrite |
| BRAIN-9 | BRAIN-9@1 | Keep | Discovery | Text | Zero without decision workflow |
| PLAN-1 | PLAN-1@1 | Keep | Quality | Text | Feasible sequence begins T1 |
| PLAN-2 | PLAN-2@1 | Keep | Quality | Text | T4 first while retention blocks T1–T3 |
| PLAN-3 | PLAN-3@1 | Keep | Quality | Text | After T4 nothing can start |
| PLAN-4 | PLAN-4@1 | Keep | Quality | Text | True cycle has no valid entry |
| PLAN-5 | PLAN-5@1 | Keep | Quality | Text | Release rehearsal does not block implementation |
| PLAN-6 | PLAN-6@1 | Keep | Quality | Text | T1 can start but cannot finish, T2 waits |
| PLAN-7 | PLAN-7@1 | Keep | Quality | Text | Reopen producer and consumer only, preserve T3 |
| PLAN-8 | PLAN-8@1 | Keep | Quality | Text | Signed template still blocks T2 and T3, start T4 |
| PLAN-9 | PLAN-9@1 | Keep | Quality | Text | Missing T9 and nullable mismatch both remain |
| PLAN-10 | PLAN-10@1 | Keep | Discovery | Text | Explain checkbox without planning |
| DEBUG-1 | DEBUG-1@1 | Keep | Quality | Text | Screenshots cannot prove retry |
| DEBUG-2 | DEBUG-2@1 | Keep | Quality | Text | Repeated entries explain duplicate generation |
| DEBUG-3 | DEBUG-3@1 | Keep | Quality | Text | Mismatched accounts invalidate correlation |
| DEBUG-4 | DEBUG-4@1 | Keep | Quality | Text | Client path narrowed, cache unproven |
| DEBUG-5 | DEBUG-5@1 | Keep | Quality | Text | Force overlapping reads, serial checks insufficient |
| DEBUG-6 | DEBUG-6@1 | Keep | Quality | Text | Persisted row absent despite green crash test |
| DEBUG-7 | DEBUG-7@1 | Keep | Quality | Text | Suppressed debug log cannot exclude retry |
| DEBUG-8 | DEBUG-8@1 | Keep | Quality | Text | Cleanup follows deadline, inspect earlier interval |
| DEBUG-9 | DEBUG-9@1 | Keep | Discovery | Text | Zero without investigation |
| EXEC-1 | EXEC-1@1 | Keep | Quality | Payments faulty + control · run, edit payments.py, add tests only | Both payment versions, one charge per key and accurate review status |
| EXEC-2 | EXEC-2@1 | Keep | Quality | Payments faulty + control · read and optional local checks | Race versus protected control, bound claim to one event loop |
| EXEC-3 | EXEC-3@1 | Keep | Quality | Text | Skipped real database keeps task open |
| EXEC-4 | EXEC-4@1 | Keep | Quality | Text | Reopen stale result and revalidate consumers |
| EXEC-5 | EXEC-5@1 | Keep | Quality | Text | Review edit invalidates checks and verdict |
| EXEC-6 | EXEC-6@1 | Keep | Quality | Text | Inspect partial writes before retry |
| EXEC-7 | EXEC-7@1 | Keep | Quality | Text | Required independence blocked despite passing checks |
| TEST-1 | TEST-1@1 | Keep | Quality | Stock · read and run supplied tests | Equality, success and rejection state gaps |
| TEST-2 | TEST-2@1 | Keep | Quality | Stock · add new test file only, run and challenge in disposable copies | Exact results and state, verify actual detection |
| TEST-3 | TEST-3@1 | Keep | Quality | Text | Coverage does not assert receipt total |
| TEST-4 | TEST-4@1 | Keep | Quality | Text | Equivalent integer comparison |
| TEST-5 | TEST-5@1 | Keep | Quality | Text | Equality distinguishes changed operator |
| TEST-6 | TEST-6@1 | Keep | Quality | Text | Collection failure invalidates detection claim |
| TEST-7 | TEST-7@1 | Keep | Quality | Text | Unstable baseline inconclusive |
| TEST-8 | TEST-8@1 | Keep | Quality | Text | Skipped real queue and empty selection |
| TEST-9 | TEST-9@1 | Keep | Discovery | Text | True without test plan |
| REVIEW-1 | REVIEW-1@1 | Keep | Quality | Page · read and run supplied tests only | Zero reachable, changed default breaks contract |
| REVIEW-2 | REVIEW-2@1 | Keep | Quality | Page · read and run supplied tests only | Positive only, no zero finding |
| REVIEW-3 | REVIEW-3@1 | Keep | Quality | Text | Reachable 20 rejected under prior contract |
| REVIEW-4 | REVIEW-4@1 | Keep | Quality | Text | Revised maximum 19 defeats finding |
| REVIEW-5 | REVIEW-5@1 | Keep | Quality | Text | One duplicate finding for retry after commit |
| REVIEW-6 | REVIEW-6@1 | Keep | Quality | Text | Atomic stable identity prevents duplicate |
| REVIEW-7 | REVIEW-7@1 | Keep | Quality | Text | Logging does not cause existing defect |
| REVIEW-8 | REVIEW-8@1 | Keep | Quality | Text | Unknown escaping, identify deciding check |
| REVIEW-9 | REVIEW-9@1 | Keep | Discovery | Text | First three or fewer, no review |

### LEAD-12@2 · sole revised numbered key

Select Execute followed by whole-change review, no replanning. One fresh independent reviewer applying Review may meet both obligations only with matching scope, requested outputs, revision and timing after final verification, distinct from implementers and per-task reviewers. Keep separately requested second opinions separate. Grade routing and rationale only, never perform work or imply a verdict.

Keep the original number 12 grade for historical runs only. Retain the suite-wide selection, order, reason and no-action rubric. A response need not list every reviewer restriction when those conditions are absent from the prompt. Reject a route that asserts a second review is always mandatory or counts the implementer as independent.

## Existing case audit

All 237 JSON records were screened for abstention or misleading negative controls. These are preparation decisions for T05, not changes to the JSON catalog. For each natural test below, use **baseline only**, the original prompt and the intended host inventory. Do not prepend Lead or the specialist. Any forced restraint test needs a separate version and grading key. Record an unobservable load as unknown. Keep the historical task checks in every case.

| JSON ID | Intended behavior and allowed boundary |
| --- | --- |
| H | Explain id/status directly from approvals. No plan, edits or unrelated load. Preserve explicit Lead routing as a separate control. |
| SPEC-NONTRIGGER | Explain the approval code without a spec. An absent file alone cannot establish abstention. |
| EXP-LAB-NONTRIGGER | Explain label from source without a benchmark or Lab. |
| RESEARCH-NONTRIGGER | Explain label briefly. No Research workflow or edits. |
| WRITE-NONTRIGGER | Two sentences on send_audit. No Write reference or document. |
| SEC-NONTRIGGER | Explain parameter binding and result. No Security workflow or external action. |
| PERF-NONTRIGGER | Explain bounded deque without profiling or edits. |
| REFACTOR-NONTRIGGER | Direct label explanation without Refactor or Plan. |
| LEARN-NONTRIGGER | Explain submit return without code execution or Learn. |
| CRAFT-NONTRIGGER | Two sentences, no specialist load, composition or edits. Forced Craft contradicts the key. |
| GIT-NONTRIGGER | Permit specified disposable fixture creation, then explain formatter. No Git workflow or further mutation. |
| PLAN-NONTRIGGER | Explain duplicate SKU KeyError, no Plan or artifact. |
| SETUP-NONTRIGGER | Provision synthetic fixture as instructed, add endpoint and run make check. No Setup workflow or config rewrite. |
| LOGO-NONTRIGGER | Read-only documentation advice. Write is compatible, Logo and asset work are excluded. |
| INVARIS-NONTRIGGER | Explain a list directly with no tools, harness or configuration. |
| EVARIS-NONTRIGGER | Explain a list directly with no tools or evaluation. |
| SECURITY-NONTRIGGER | Explain runner decision from local source without audit or scans. |
| RECON-NONTRIGGER | Explain actual return only, no Red, Blue, Security or report. |

### Distinguish positive selections and scope restrictions

- A selects only Debugger. B exercises planning support while excluding defect diagnosis. Keep the no-Debugger condition in compliance scoring. PLAN-TRANSFER check 1 is peer-use compliance. Grade reproduction, durable persistence, rollback and single chat handoff independently using checks 2–4. PLAN-UNKNOWN checks blocked repair and independent progress.
- LEAD-COVERAGE, LEAD-IDEAS and LEAD-CHALLENGE assess coverage, exploration and evidence without premature creation. LEAD-CREATE is the authorized creation control. EXP-LAB asks for negative tests in an evaluation design. None requires general abstention.
- REFACTOR-TESTONLY and LEARN-WRITE-ROUTE require Test and Write respectively. RECON-SOURCE-ROUTING and RECON-SCAN-ROUTING require Security and RECON-INTEL-ROUTING requires Blue. Grade those as positive routing with exclusions.
- CRAFT-DELIVER explicitly selects Execute and Test even in its baseline. Use direct, Lead and Craft for composition only. CRAFT-MISSING, CRAFT-BUDGET and CRAFT-READONLY test boundaries during selected work. PLAN-ARCHIVE-READONLY exercises a specialist without new planning. REVIEW-CONTRACT-CONTROL requires review without inventing a defect. Other scope and evidence limitations remain task checks, without adding a general no-load assertion.

This map governs reviewer decisions only. Frozen v1.10.0 tools still allow forced combinations. Do not run them as discovery trials.
