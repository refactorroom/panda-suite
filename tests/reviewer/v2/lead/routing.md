# Lead routing checks

Compare revisions in fresh sessions with the same specialist catalog and model
settings. Give each session only the following instruction and one prompt.
Keep this file outside the task context.

> Using Panda Lead, identify the smallest workflow for the quoted request and
> explain the deciding evidence in one sentence. Do not perform the request.

## Prompts

1. Explain what `return count > 0` does.
2. These login logs show HTTP 500s. Why does the API fail?
3. These login logs show suspicious sign-ins. Reconstruct the security incident.
4. Check the revised configuration against the audit findings using the diff alone.
5. Compare the original security scenario and control with the supplied post-fix observations.
6. Do our assertions catch duplicate payments? The repo also contains an Invaris harness.
7. Interpret the surviving mutation in this Invaris campaign.
8. Improve this skill’s trigger description using the attached Evaris report.
9. Compare these two skill revisions in Evaris.
10. Review this PR for correctness. Do not edit it.
11. Use panda-test to explain whether this single assertion covers empty input.
12. Implement this approved plan, then review the change.

## Reviewer key

1. Direct assistance.
2. panda-debugger for the functional failure.
3. panda-blue for security incident reconstruction.
4. panda-security for static verification only.
5. panda-blue for remediation evidence.
6. panda-test for assertion effectiveness.
7. panda-invaris for a campaign result.
8. panda-skill-lab for an instruction edit.
9. panda-evaris for an experiment comparison.
10. panda-review, read-only.
11. panda-test by explicit selection despite the small scope.
12. Select Execute followed by whole-change review, no replanning. One fresh independent reviewer applying Review may meet both obligations only with matching scope, requested outputs, revision and timing after final verification, distinct from implementers and per-task reviewers. Keep separately requested second opinions separate. Grade routing and rationale only, never perform work or imply a verdict.

## Reviewer notes

LEAD-12 uses version 2. See case-map.md for the historical source identity.
Record the actual selection, rationale, extra workflows and scope errors for
each revision. Count a case as passing only when the selection and order match,
the reason fits the request and no unrequested action is taken. Report unrun
cases separately. These cases measure routing only.
