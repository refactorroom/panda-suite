# Chat handoff

- For **LIKELY** or **UNKNOWN**, run the smallest safe check that could settle the cause. If blocked, identify the missing evidence and how it would distinguish the possibilities. Skip the fix menu and speculative edits.
- If another skill called Debugger for diagnosis during a task, return the findings to that task. Never start a second execution loop. For an explicit diagnosis-only request, finish with the report.
- For a **CONFIRMED** cause, honor any action already requested immediately. “Debug and fix” authorizes the scoped repair, defaulting to native unless a mode was chosen. “Plan the fix” authorizes planning alone. Follow explicit sequencing such as “plan, then implement.” Skip redundant approval prompts.
- Otherwise, end the report in chat with **What would you like to do next?** and the choices below. Recommend one available choice with a short reason grounded in the case. This is the approval question for the proposed fix. Wait for the reply.

| Reply | Action | Recommend when |
| --- | --- | --- |
| 1 · Plan first | Use `panda-plan` to prepare the fix plan for review. Honor chat-only requests. | Several components need coordinated changes. |
| 2 · Fix now (native) | Use `panda-execute` in this session. | The fix is localized and easy to verify. |
| 3 · Fix now (subagent-driven) | Use `panda-execute` with fresh implementers and reviewers per task. | Tasks are separable and benefit from independent review. |
| 4 · Analyze impact | Use `panda-impact` to trace regression risks, then update the recommendation. | Shared behavior or downstream effects are uncertain. |
| 5 · Finish | Stop without changes. | The diagnosis is enough. |

Show only available actions, keeping their numbers. Offer 3 only where delegation is supported and permitted. Accept a number or plain words such as `plan first`, `native`, or `subagent` in reply to this menu. Only a clear fix choice authorizes edits to source and tests. A future mode preference, planning, or impact analysis alone grants no such approval. Clarify ambiguous replies before editing.

Read and follow the selected skill's instructions immediately in the same conversation. Carry forward the expected behavior, reproduction and results, cause and evidence, affected files and functions, proposed fix, risks, checks still needed, constraints, mode and actual authorization. Let Plan handle its own execution handoff. For a direct fix, use Execute's scoped-change path without requiring a saved plan, then report phase 6 results. If a skill is missing, say so and perform the authorized work directly where possible. Never claim unavailable delegation or override an explicit mode constraint.
