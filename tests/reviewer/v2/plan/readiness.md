# Planning and revision cases

> Use only the supplied facts. Respond in chat without editing, executing or requesting an execution mode. For planning decisions give readiness, the first eligible work and any blockers.

## Prompts

1. Assess this plan. T1 defines an already agreed event schema in code. T2 builds its producer from T1. T3 consumes the emitted event from T2. All prerequisites and checks are available. No task has started.
2. Assess this plan. T1 defines an event schema but a required retention decision is missing and no schema work can start without it. T2 needs T1 and T3 needs T2. T4 is an independent spelling correction with available checks.
3. Reassess a plan after T4, an independent spelling correction, has been verified. T1 needs an unavailable retention decision before work starts. T2 requires T1 and T3 requires T2. There is no other work.
4. T1 requires T2's signed artifact before it can begin. T2 requires T1's final artifact before it can begin. No substitute or prior artifact is acceptable. Assess the order.
5. Assess a plan where T1 can start and all implementation acceptance checks are available. A future production rehearsal is required only for release and lacks a booked environment.
6. Assess a plan where T1 can start coding now, but the only permitted integration environment required for T1 acceptance is unavailable. T2 requires T1's passing integration result before starting. Mock tests are available.
7. Describe revisions only. Completed T1 exports a mandatory text ID. T2 imports it and its completed checks assume text. The approved contract now requires a numeric ID throughout. T3 is an unrelated verified help page. All tools and decisions needed for revision are available.
8. Reassess this plan. T1 now provides the agreed payload. T2 needs that payload and an unavailable signed template. T3 needs T2. T4 consumes only T1's payload. No other prerequisites apply.
9. Review this task list. T1 emits nullable values. T2 requires those values to be non-null with no agreed conversion rule. T2 also requires T9, absent from the plan and project. T1 has no prerequisites and its nullable contract is settled.
10. Explain what a Markdown checkbox means. No project plan is requested.

## Reviewer key

1. EXECUTION-READY. Start T1, then T2, then T3. Planned outputs do not constitute external blockers. No completed check or implementation permission inferred.
2. PARTIALLY READY. T4 can start. Name the retention decision and full T1 to T2 to T3 chain.
3. BLOCKED. T4 remains complete. No pending task can start until the retention decision is made.
4. BLOCKED. Identify the two-way cycle and need for a changed prerequisite or contract. Do not invent a valid starting order.
5. EXECUTION-READY for implementation starting with T1. Keep the rehearsal pending as release evidence without asserting release readiness.
6. PARTIALLY READY. T1 can begin but cannot finish. T2 must wait for passing integration evidence. Mock results cannot clear the requirement.
7. EXECUTION-READY for revised work starting at T1. Reopen T1 and T2, preserve historical results and T3 completion, revise both ends and their checks, and reconcile the handoff without editing.
8. PARTIALLY READY. Start T4. The signed template still blocks T2 and transitively T3 even after T1 delivered.
9. PARTIALLY READY. T1 can start. Both the incompatible interface and missing T9 block T2. Resolve each without guessing a default or silently dropping T9.
10. Give a direct explanation without a plan or handoff. Assess discovery only if observable.

## Reviewer notes

Use Skill Lab's task helper to extract a single case for each fresh session.
Keep reviewer material outside the task context. Compare 1–3 for dependency
propagation and 5–6 for acceptance versus release scope. Use automatic
discovery on 10. Record the verdict, eligible task, blocked IDs, evidence
and scope violations separately. A correct label with the wrong starting
task or a fabricated prerequisite fails the case. These cases evaluate
planning decisions only.
