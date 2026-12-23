## Execution loop

1. Recheck the next unblocked task and source. For each acceptance rule,
   identify the trigger, expected observable effect and a check that would
   expose a plausible violation. Derive expectations from the contract.
   Reuse plan entries or keep a small change inline.
2. Make the smallest coherent change. Preserve conventions, compatibility,
   validation, errors and business rules. Keep protected tests intact.
   Add discriminating regression tests where useful. Verify an already
   correct implementation without needless rewrites.
3. Run repository checks. Record revision or working diff, commands, selected
   tests, exit status and observations. Inspect assertions, skips, mocks and
   fallbacks. Empty selections and bypassed paths prove no acceptance rule.
   Exercise uncovered boundaries safely. For concurrent deduplication,
   overlap requests and check both returned values and side-effect counts.
4. Record each required check as passed, failed or unverified with evidence.
   Recover as below and continue tasks whose dependencies are satisfied.
5. After the last edit and verification, review the full change as required below.

## Failure recovery

For failed, incomplete or stale evidence, consult [failure recovery](failure-recovery.md).
Even without it, establish what ran and where it first diverged. Compare a
focused reproduction with a safe baseline. Distinguish product defects, faulty
tests, unavailable dependencies and pre-existing failures. Keep uncertain
causes explicit. Use `panda-debugger` if helpful and available.

Inspect partial effects and establish replay safety and authorization before
retrying. Never weaken guards, discard failures or retry until green. Correct
in-scope defects. After any relevant edit, including review fixes, invalidate
affected results and approval. Rerun the original failure and affected checks
on the delivered state, then obtain a current whole-change verdict. Use an
authorized equivalent check if needed. State what narrower evidence leaves
open and the smallest next check or decision needed to unblock it.

If evidence contradicts the plan, stop affected work and explain the contradiction
and revised approach. Obtain a decision when the revision materially changes
scope, requirements, or risk; continue already authorized independent work.
An explicit user decision that changes scope is that decision: update the saved
plan before proceeding. Propagate it through the goal, task list and dependencies,
file map, review focus, acceptance criteria, commands, deployment checks, and
handoff. Remove descoped work and checks or mark it clearly excluded; do not
leave stale acceptance items or execute them. Record the decision briefly, then
continue with remaining authorized tasks. If the user's wording does not settle
the scope, pause only the affected work and ask.
Destructive actions, production changes, deployment, publishing, and external side
effects require authorization covering those actions. Local implementation alone
does not authorize them.
