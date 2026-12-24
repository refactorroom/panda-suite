# Skill catalog

For every skill's inputs, example prompt, expected result and authorization limits,
read the [complete usage guide](usage.md).

The [README catalog](../README.md) lists all packaged skills and independent
installation methods. [Lead](../skills/panda-lead/SKILL.md) is the authoritative
routing table; [expansion decisions](expansion.md) explain the new ownership
boundaries of that milestone. [Research addition](panda-research.md) describes
the standalone evidence-gathering capability and its evaluation limits.

Examples: “clarify this approval policy” selects Requirements; “what breaks if
status changes type?” selects Impact; “add regression tests” selects Test;
“prepare this release” selects Release; “evaluate this SKILL.md” selects Skill Lab;
“initialize a Go + Fiber backend” or “prepare this repository for agents” selects Setup.
An approved feature can skip requirements and planning already completed.
Investigation-only incidents remain read-only.

Dedicated code, agent/MCP and harness security audits select Security; resource profiling and optimization diffs
select Perf. General Review and Simplify keep their existing responsibilities.
See [v1.1.0 evaluation and standardization](v1.1.0.md).
See [Security enhancement and migration](panda-security.md) for the renamed skill.

Refactor owns bounded structural improvement through baseline, incremental edits
and compatibility verification. Simplify retains general complexity assessment;
Plan, Execute, Test and Review retain their focused deliverables. Direct Refactor
requests can stop at analysis or planning. Peer guidance is optional, with no
mandatory chain or new runtime. See the [Refactor design and evaluation](panda-refactor.md).

Learn owns understanding unfamiliar existing code through source tracing, adaptive
teaching and optional practice. Research owns bounded evidence questions; Write
owns requested engineering documents; Debugger owns causal failures. A tiny
explanation stays direct unless a specialist is explicitly selected. Learning does
not authorize application edits or execution. See [Learn design and trials](panda-learn.md).

Craft is an optional explicitly requested composition workflow for selected Panda
or external specialists. Lead retains general workflow selection and coordination;
Craft focuses on their shared outcome contract, handoffs and acceptance evidence.
Neither is a prerequisite for the other. This overlap is intentional; added
behavioral benefit remains an evaluation question. See [Craft design and checks](panda-craft.md).

Git owns repository operations and commit conventions. Release owns readiness;
Review owns changed-code defects. Craft, Refactor and Execute load Git guidance
when their authorized task reaches Git, with a standalone fallback if absent.
See [Git design and trials](panda-git.md).

Red owns scanning, surface mapping, lab validation and bounty preparation; Blue owns
hunting, incident reconstruction, fix verification and current threat intelligence
(`intel`); Security keeps source audits and dependency triage inside an audit.
Both were split from Recon; see the [Recon P0 contract and phase limits](panda-recon.md).

[Cognitive](skills/panda-cognitive.md) can reconstruct task state and
acceptance evidence across interruptions without a coordinator.

<!-- catalog:start -->
| Name | Primary profile | Mode | Entry |
| --- | --- | --- | --- |
| buddhist-method | full | hybrid | [SKILL.md](../skills/buddhist-method/SKILL.md) |
| panda-blue | security | hybrid | [SKILL.md](../skills/panda-blue/SKILL.md) |
| panda-brainstorm | architect | model-allowed | [SKILL.md](../skills/panda-brainstorm/SKILL.md) |
| panda-clean | full | user-only | [SKILL.md](../skills/panda-clean/SKILL.md) |
| panda-cognitive | full | model-allowed | [SKILL.md](../skills/panda-cognitive/SKILL.md) |
| panda-craft | full | user-only | [SKILL.md](../skills/panda-craft/SKILL.md) |
| panda-debugger | core | model-allowed | [SKILL.md](../skills/panda-debugger/SKILL.md) |
| panda-design | full | hybrid | [SKILL.md](../skills/panda-design/SKILL.md) |
| panda-evaris | security | hybrid | [SKILL.md](../skills/panda-evaris/SKILL.md) |
| panda-execute | core | hybrid | [SKILL.md](../skills/panda-execute/SKILL.md) |
| panda-git | core | hybrid | [SKILL.md](../skills/panda-git/SKILL.md) |
| panda-impact | architect | model-allowed | [SKILL.md](../skills/panda-impact/SKILL.md) |
| panda-invaris | security | hybrid | [SKILL.md](../skills/panda-invaris/SKILL.md) |
| panda-lead | core | hybrid | [SKILL.md](../skills/panda-lead/SKILL.md) |
| panda-learn | docs-brand | hybrid | [SKILL.md](../skills/panda-learn/SKILL.md) |
| panda-logo | docs-brand | hybrid | [SKILL.md](../skills/panda-logo/SKILL.md) |
| panda-manual | docs-brand | hybrid | [SKILL.md](../skills/panda-manual/SKILL.md) |
| panda-perf | full | hybrid | [SKILL.md](../skills/panda-perf/SKILL.md) |
| panda-plan | core | hybrid | [SKILL.md](../skills/panda-plan/SKILL.md) |
| panda-red | security | user-only | [SKILL.md](../skills/panda-red/SKILL.md) |
| panda-refactor | architect | hybrid | [SKILL.md](../skills/panda-refactor/SKILL.md) |
| panda-release | full | user-only | [SKILL.md](../skills/panda-release/SKILL.md) |
| panda-requirements | core | model-allowed | [SKILL.md](../skills/panda-requirements/SKILL.md) |
| panda-research | architect | model-allowed | [SKILL.md](../skills/panda-research/SKILL.md) |
| panda-review | core | model-allowed | [SKILL.md](../skills/panda-review/SKILL.md) |
| panda-security | security | hybrid | [SKILL.md](../skills/panda-security/SKILL.md) |
| panda-setup | full | user-only | [SKILL.md](../skills/panda-setup/SKILL.md) |
| panda-simplify | architect | model-allowed | [SKILL.md](../skills/panda-simplify/SKILL.md) |
| panda-skill-lab | full | hybrid | [SKILL.md](../skills/panda-skill-lab/SKILL.md) |
| panda-spec | architect | hybrid | [SKILL.md](../skills/panda-spec/SKILL.md) |
| panda-test | core | hybrid | [SKILL.md](../skills/panda-test/SKILL.md) |
| panda-write | docs-brand | hybrid | [SKILL.md](../skills/panda-write/SKILL.md) |
<!-- catalog:end -->
