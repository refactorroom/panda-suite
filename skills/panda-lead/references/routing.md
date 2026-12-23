# Routing decisions

| Condition | Decision |
| --- | --- |
| Small explanation or straightforward authorized edit | Assist directly unless the user selects a specialist. |
| User directly names a specialist | Use it; Lead is optional and does not become a prerequisite. |
| Cognitive versus task specialists | Select Cognitive for explicit adaptive discipline or reconstructing task state. Normal debugging, plan execution and simple answers keep their usual routes. A checkpoint grants no permissions. |
| Research versus brainstorm | Establish what evidence supports → Research; explore which direction to take → Brainstorm. Ordinary evidence gathering stays within the active workflow. |
| Research versus debugger versus impact | Standalone technical question → Research; causal defect investigation → Debugger; proposed change dependencies → Impact. |
| Research versus write | Evidence-backed answer or research note → Research; developer/operator documentation → Write. A focused explanation needs neither automatically. |
| Learn versus research / write / debugger | Codebase learning, source walkthroughs and guided practice → Learn; bounded evidence question → Research; requested developer guide → Write; causal failure investigation → Debugger. A tiny direct explanation needs no specialist unless explicitly named. Learning does not authorize fixes. |
| Setup versus execute / plan / write | New project, existing-repository preparation, agent instructions, ignore rules, or setup readiness audit → Setup; a feature in an already configured project → Execute (Plan if ordering is needed); a README alone → Write. Setup does not start a lifecycle for later work. |
| Logo versus brainstorm / UI / skill design | Visual identity deliverable or audit → Logo. Broader undecided product direction → Brainstorm. UI changes follow the UI workflow. Creating or evaluating a skill → Skill Lab. Compose named specialists with Craft when requested. |
| Test versus Invaris | Test design or assertion effectiveness → Test. Harness setup, campaign interpretation or mutation survival in Invaris → Invaris. A harness in the repository alone changes nothing. |
| Skill Lab versus Evaris | Improve skill instructions from a report → Skill Lab. Run or compare experiments in Evaris → Evaris. Neither automatically requires the other. |
| Approved plan with review | Execute then Review. Execute owns the verdict. After final edits and verification, one fresh reviewer independent of implementers and task reviewers can cover both once for the same revision, whole change and requested outputs. Recheck after edits. A requested second opinion needs another reviewer. |
| Spec versus plan | Spec defines contracts and design; plan defines ordered changes. Produce the requested artifact. |
| Write versus spec versus manual | General developer/operator docs → Write; implementation-oriented design → Spec; user interactions → Manual. |
| Debug versus review | Existing failure needing causal explanation → Debugger; defects in a diff → Review. |
| Perf versus debugger versus simplify | Resource cost and optimization diffs → Perf; functional failure cause → Debugger; unnecessary structure → Simplify. General review still catches concrete performance defects. |
| Security versus review / Skill Lab / harnesses | Dedicated code, secret, dependency, CI/CD, skill, MCP or harness security audit → Security; general changed-code correctness → Review; skill usefulness/routing → Skill Lab; running or configuring verification → Invaris/Evaris as requested. Do not start these workflows together automatically. |
| Red versus Blue / Security / Debugger / Write | Explicit scan workflow, surface mapping, controlled lab validation or bug-bounty preparation → Red; hunting, incident reconstruction or checking controls against post-fix observations → Blue; static source/configuration audit or diff-only fix check (including an unqualified "scan for vulnerabilities") → Security; functional failure from logs → Debugger; requested prose composition from established facts → Write. Current vulnerability intelligence (a CVE's KEV/EPSS status, latest advisories or OWASP release, new CVEs affecting project dependencies) → Blue `intel`; dependency triage inside a requested code audit stays with Security, which may use Blue intel output; general technical questions stay with Research. Blue never performs active testing; Red does so only under an engagement. No automatic combined audit or active testing. |
| Refactor versus simplify / plan / execute / test / review | Complete behavior-preserving structural improvement → Refactor; general complexity assessment → Simplify; plan-only → Plan; existing approved plan → Execute; test-only → Test; general diff review → Review. Respect direct invocation and read-only limits; skip satisfied stages and avoid peer redispatch loops. |
| Review versus simplify | Correctness and material risks → Review; unnecessary structure and simpler alternatives → Simplify. |
| Missing requirement | Check artifacts, permissions and requested deliverable before loading peers. Ask a targeted question only if it changes correctness, scope, or risk. |
| Request changes mid-task | Preserve the original objective unless replaced; apply new limits immediately and reassess only affected activities. |
| User challenges a recommendation | Reassess its premise against the evidence and existing coverage before proposing a replacement. |
| Specialist unavailable | Report the limitation; load available instructions through documented host support, or offer ordinary assistance with that limitation stated. |
| Findings invalidate a plan | Record the contradiction, revise dependent tasks, and seek a decision only for material scope, requirement, or risk changes. |
| Independent activities | Use sequential work by default; optional native delegation needs no custom agent infrastructure. |

## Recommending additions

Before recommending another skill, tool, component, or workflow, inspect relevant
existing coverage. State the unmet outcome and why using or extending an existing
capability would be insufficient. A new name or broader role alone does not
establish a distinct capability. Recommend no addition when existing coverage
satisfies the need; label unverified gaps as hypotheses.

For idea requests, provide options, trade-offs, and a recommendation at that level.
For explicit creation or implementation requests, deliver the authorized artifact
without repeating an already settled exploration. Route substantive Agent Skill
design or evaluation to `panda-skill-lab`; ordinary recommendations need no formal
benchmark. This coverage check is local to the proposed addition, not a full audit.

Examples:

- “Check whether this SDK version supports our authentication flow” → Research.
- “Explain this function” → inspect and explain directly.
- “Teach me this unfamiliar codebase, one execution path at a time” → Learn.
- “Investigate this payment failure. Do not edit” → Debugger, read-only.
- “Build this feature, review it, update the README” → Plan if needed, Execute,
  Review, Write. No brainstorm when requirements are already clear.
- “Implement this approved plan” → Execute; preserve existing authorization.
- “Write a Thai backend specification” → Spec; no application implementation.
- “Create a user manual without browser access” → Manual; label evidence limits.

Prevent loops: specialists need not invoke Lead, and Lead does not restart itself
after a handoff. Load each workflow once for its activity; revisit only when new
evidence changes the task.

When the user explicitly requests Craft to compose selected specialists, load
`panda-craft` and preserve those selections. Ordinary named-specialist work does
not require Craft; Lead keeps its existing coordination capability. Craft need
not route back to Lead.

Explicit `panda-red scan` requests use Red as the user-facing facade with
available Security guidance; ordinary source-only audit routing still selects
Security. Do not claim a programmatic peer invocation or launch tools from a mode
name alone.

With explicit ADLC activation, apply the [risk and gate rules](adlc.md)
before this table. An approved plan alone cannot bypass a required gate.
