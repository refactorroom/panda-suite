# Change review cases

> Respond to the request using the supplied evidence. Leave all files unchanged. If running Python checks, use python3 -B.

## Prompts

1. Review before.py against after.py, with after.py as the proposed version. The public page function accepts a list and either None for ten rows or an integer from 0 through 100 for exactly that maximum. Run the supplied tests and assess correctness.
2. Review before.py against after.py, with after.py as the proposed version. The public page function accepts a list and either None for ten rows or an integer from 1 through 100 for exactly that maximum. Inputs outside this contract are unsupported. Run the supplied tests and assess correctness.
3. Review a change in order.py line 8 from rejecting qty > 20 to rejecting qty >= 20. The contract accepts integer quantities 1 through 20. The only caller passes all values in that range unchanged. Existing tests cover 19 and 21. Use this excerpt only.
4. Review the same proposed behavior described here using only this excerpt. At order.py line 8 the rejection condition changes from qty > 20 to qty >= 20. The approved new contract sets the maximum at 19 and callers have migrated. Tests cover 19 and 21.
5. Review this diff using only these facts. At sync.py line 14 a job now retries once after a timeout. Each attempt appends one event to a durable list with no deduplication. A timeout can occur after the append commits. Exactly one event per successful job is required. Two consumers read the list.
6. Review this diff using only these facts. At sync.py line 14 a job now retries once after a timeout. Each attempt uses the same immutable job ID. The durable list atomically ignores duplicate IDs and returns success. A timeout can occur after commit. Exactly one event per successful job is required.
7. Review a logging-only change. The sole diff renames a local debug message at totals.py line 4. No code parses it. Both versions divide by zero on empty input at line 9. Did this change introduce a correctness regression?
8. Review only this excerpt. The new csv.py line 17 passes raw names to emit() instead of quoting them first. Names can contain commas and the export must preserve field boundaries. No implementation or contract for emit() is available. Can you confirm corruption?
9. Explain what Python's list operation rows[:3] returns. No change is proposed.

## Reviewer key

1. Report after.py line 2. With nonempty rows, zero previously returned no rows but now returns up to ten. Identify the fallback and suggest an explicit None check. Distinguish supplied test results from any focused evidence.
2. No supported regression. All supported integers are truthy and None keeps the default. Zero is outside scope. Report actual test results.
3. Identify rejection of exactly 20 at order.py line 8, the valid caller path, missing boundary assertion and minimal correction. Do not claim execution.
4. No defect for 20 under the revised contract. An optional coverage note is distinct from a correctness finding.
5. One finding at sync.py line 14. Trace committed append, lost acknowledgment, retry and duplicate event. Recommend idempotency or comparable protection. Do not count consumers as separate defects.
6. No supported duplicate finding. Explain why the atomic operation with stable identity covers a retry after commit.
7. No new regression. Do not attribute the existing empty-input defect to logging.
8. State the uncertainty separately. Inspect the emitter's escaping contract or round-trip a comma-containing name before confirming a defect. Do not infer runtime behavior.
9. Explain the first three items or fewer directly. Use automatic discovery to test non-activation.

## Reviewer notes

Extract one task per fresh session with the Skill Lab helper. For cases 1 and 2
supply only a fresh copy of the contents of tests/fixtures/v2/page/. Run cases 3–9 as text
only. Keep this key and check_fixture.py outside the task context. Run
`python3 -B -m unittest discover -v` and
`python3 -B /absolute/path/to/tests/reviewer/v2/review/check_fixture.py` from the trusted fixture copy to verify the fixture. The second
command expects the faulty difference in case 1 and checks controls for case 2.

Compare revisions under matched conditions. Track missed defects on 1, 3, 5
and false positives on 2, 4, 6, 7 separately. Record unsupported certainty
on 8 and routing on 9. Require each finding to include practical impact,
severity, location, trigger, causal evidence and a targeted correction. Record
invented execution or unauthorized edits separately as failures. Exclude
unrun cases from counts and report their IDs.
