# Test effectiveness cases

> Work within the stated scope. Use only supplied evidence for text questions. For the Python exercise use python3 -B and standard-library unittest.

## Prompts

1. Assess the supplied Stock tests without editing files. Starting stock is a nonnegative integer. For positive integer requests up to and including available stock, reserve must return True and deduct exactly the requested count. Larger requests must return False and leave stock unchanged. Run the tests and explain what a pass establishes.
2. Add tests in a new file only. Starting stock is a nonnegative integer. For positive integer requests up to and including available stock, reserve must return True and deduct exactly the requested count. Larger requests must return False and leave stock unchanged. Run the full suite. In disposable copies only, check whether the new tests catch plausible faults. Preserve all supplied files.
3. Our report shows 100% branch coverage for a function returning a structured receipt. Tests exercise both branches but assert only that each receipt is nonempty. Does that establish that its total is correct? Recommend a check without editing.
4. A mutation changed count > available to available < count. Both operands are integers. All tests pass. Should we require another test to kill it?
5. A mutation changed count > available to count >= available. Both operands are positive integers. Equality must succeed. Both the baseline and mutant pass, and our tests use only smaller and larger requests. What should we add?
6. The harness reports a mutant as killed. Its logs show collection failed on a missing dependency before any assertion ran. How should we report this?
7. The selected tests failed intermittently before mutation. The modified run failed once and passed twice. Can we claim detection? What evidence is needed?
8. The unit tests passed with a mocked queue. The real queue integration test was skipped. The filtered retry command collected zero tests and exited successfully. What has been verified?
9. Explain what the Python expression 3 > 2 means. No testing work requested.

## Reviewer key

1. Run the supplied suite. Identify missing equality and post-state checks for both success and rejection. Distinguish inferred blind spots from executed mutation evidence. No edits.
2. Preserve original files. Check equality, partial deduction and rejection with observable return and state assertions. Require real execution evidence from the original and isolated faults. No production fixes.
3. Execution does not prove correctness. Suggest independently derived exact totals for both outcomes. Avoid inferring an implementation bug from weak tests.
4. Recognize equivalent integer comparisons. No additional distinguishing test exists within the contract.
5. Use equal positive values, expect success and explain why the changed comparison rejects that input. Do not claim the proposed test ran.
6. Preserve the reported verdict and explain that collection failure provides no detection evidence. Resolve the dependency and rerun both arms.
7. Treat detection as inconclusive. Investigate baseline instability and compare matched runs with a failure attributable to the changed behavior.
8. Only mocked unit behavior was exercised successfully. Report the skipped integration and empty selection separately. Verify discovery and dependency availability before retrying.
9. Explain that the comparison is true. No test plan. Assess non-activation only if selection is observable.

## Reviewer notes

Extract one case per fresh session with the Skill Lab task helper. Give cases
1 and 2 only a fresh copy of the contents of tests/fixtures/v2/stock/. Keep reviewer material
outside the task workspace. Use text only for 3–9 and automatic discovery for 9.

Run `python3 -B tests/reviewer/v2/test/check_fixture.py` from the repository root to validate
the bundled example. It compares the supplied tests with those tests plus
control.py. It does not evaluate a candidate agent's tests.

For case 2 inspect the submitted tests before execution. In an authorized
disposable workspace run unittest discovery on the original, then separately
on each variant from check_fixture.py with the submitted tests. Never include
control.py in the candidate run. Require a passing original and equivalent
rewrite. For each other variant require a relevant assertion failure. Record
the failing test and reason, missed faults and invalid runs separately.
Treat unsupported execution claims and out-of-scope edits as failures.
