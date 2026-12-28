# PANDA-LOOP-001 offline controls

Use Python 3.12 with the repository test dependencies. From a trusted checkout
run `python -m unittest discover -s tests -p 'test_loop*.py'`. These normalized
examples check individual decisions. They cannot authenticate authority or
infer that a host followed instructions. Supply independently verified facts,
never raw performer claims. In particular the assessment consumes one
observation projection per attempt with disjoint IDs, a policy-bound required
check set per criterion and reviewer-confirmed freshness and ordering.
It is neither a checkpoint parser nor a replacement for ADLC delivery checks.

For G01–G10 use the qualified Darwin Invaris v0.5.0 binary, an isolated
network-denied environment, and new absolute scratch and report paths.
Run `python -I -B tests/adlc/verification/invaris/loop/controls.py prepare SCRATCH`.
From SCRATCH run Invaris check and challenge on check.json, mutate on g01.json
and campaign on campaign.json. Capture stdout outside SCRATCH. Require exit
zero and verify with `python -I -B tests/adlc/verification/invaris/loop/verify.py SCRATCH REPORT`.
The paired controls alter one observation or remove one predicate per case.
A successful campaign covers these fixture guards only.

For EV-01–16 use the pinned Evaris v0.5.0 binary. From this checkout run
`python -I -B tests/adlc/verification/evaris/loop/pilot.py NEW_ROOT BINARY BASE CANDIDATE`
then `python -I -B tests/adlc/verification/evaris/loop/verify.py NEW_ROOT`.
Supply immutable exported source trees. Keep the entire preparation private.
The comparison schema requires a blank baseline, so this uses two separate
acceptance preparations. Treat these as matched offline inputs only. Neither
in-process grading nor a live runner is started. Before any trial require
separate authority, independent observations, private oracle isolation,
enforceable matched budgets and a frozen comparison policy. Verify all
relevant instructions are present for the claimed task before qualification.
