# Execution handoff

Use the latest plan revision. Carry forward scope, stable IDs, acceptance
criteria, evidence, exclusions, decisions, mode and actual authorization.
Name the first task that can start and what can finish. For each blocked ID
list all remaining prerequisites and the evidence needed to resume. Distinguish
pending release checks from implementation blockers.

- No remaining work? Report completion evidence or gaps. If nothing can advance,
  identify the missing decision or evidence. Neither case needs a mode menu.
- For review only, chat-only plans or a request to omit execution discussion, respect
  the boundary. Give the requested assessment or plan without a mode menu.
  Honor explicit pauses and changes to scope.
- If execution is already authorized, follow the agreed sequence and mode
  without seeking approval again. Pass only eligible work to execution.
  Never substitute a different mode silently or restart a completed stage.
- For a saved plan awaiting approval with eligible work, end the user-facing
  reply with a review request and the next step. Include it even if the plan
  already contains a handoff. “Do not implement” bars edits. It still allows
  a review request and future mode options unless the user rules those out.
  Keep a chosen mode without another menu. Otherwise explain available modes
  and their costs, then recommend one based on task dependencies and risk.

**Native** uses the current session to implement and a fresh whole-change
reviewer when available and permitted. **Subagent-driven** requires permitted
delegation, fresh implementers and task reviewers, then a separate final
reviewer. This adds context and review overhead per task. Offer it only when supported and allowed.

For this saved-plan handoff, give a usable request naming the plan, eligible scope and recommended mode.
For example, “Use panda-execute in native mode for T4 in the linked plan.”
Do not estimate duration without evidence. Saving a plan or choosing a mode
alone never authorizes implementation. Plan itself makes no source or test
edits and works without Lead.
