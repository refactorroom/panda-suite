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
“prepare this release” requires explicit Release; “evaluate this SKILL.md” selects Skill Lab;
“initialize a Go + Fiber backend” or “prepare this repository for agents” requires explicit Setup.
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
disciplines. Explicit Lead coordinates general workflows.
Craft focuses on their shared outcome contract, handoffs and acceptance evidence.
Neither is a prerequisite for the other. This overlap is intentional; added
behavioral benefit remains an evaluation question. See [Craft design and checks](panda-craft.md).

Git owns repository operations and commit conventions. Release owns readiness;
Review owns changed-code defects. Refactor and Execute apply local Git safety rules.
An explicit owner may request Git for separately authorized work.
See [Git design and trials](panda-git.md).

Red owns scanning, surface mapping, lab validation and bounty preparation; Blue owns
hunting, incident reconstruction, fix verification and current threat intelligence
(`intel`); Security keeps source audits and dependency triage inside an audit.
Both were split from Recon; see the [Recon P0 contract and phase limits](panda-recon.md).

[Cognitive](skills/panda-cognitive.md) can reconstruct task state and
acceptance evidence across interruptions without a coordinator.

<!-- catalog:start -->
| Name | Tier | Primary profile | Mode | Entry |
| --- | --- | --- | --- | --- |
| buddhist-method | discipline | full | hybrid | [SKILL.md](../skills/buddhist-method/SKILL.md) |
| panda-blue | discipline | security | hybrid | [SKILL.md](../skills/panda-blue/SKILL.md) |
| panda-brainstorm | discipline | architect | model-allowed | [SKILL.md](../skills/panda-brainstorm/SKILL.md) |
| panda-clean | orchestrator | full | user-only | [SKILL.md](../skills/panda-clean/SKILL.md) |
| panda-cognitive | discipline | full | model-allowed | [SKILL.md](../skills/panda-cognitive/SKILL.md) |
| panda-correct | orchestrator | full | user-only | [SKILL.md](../skills/panda-correct/SKILL.md) |
| panda-craft | orchestrator | full | user-only | [SKILL.md](../skills/panda-craft/SKILL.md) |
| panda-debugger | discipline | core | model-allowed | [SKILL.md](../skills/panda-debugger/SKILL.md) |
| panda-design | discipline | full | hybrid | [SKILL.md](../skills/panda-design/SKILL.md) |
| panda-evaris | discipline | security | hybrid | [SKILL.md](../skills/panda-evaris/SKILL.md) |
| panda-examine | orchestrator | full | user-only | [SKILL.md](../skills/panda-examine/SKILL.md) |
| panda-execute | discipline | core | hybrid | [SKILL.md](../skills/panda-execute/SKILL.md) |
| panda-git | discipline | core | hybrid | [SKILL.md](../skills/panda-git/SKILL.md) |
| panda-impact | discipline | architect | model-allowed | [SKILL.md](../skills/panda-impact/SKILL.md) |
| panda-invaris | discipline | security | hybrid | [SKILL.md](../skills/panda-invaris/SKILL.md) |
| panda-lead | orchestrator | core | user-only | [SKILL.md](../skills/panda-lead/SKILL.md) |
| panda-learn | discipline | docs-brand | hybrid | [SKILL.md](../skills/panda-learn/SKILL.md) |
| panda-logo | discipline | docs-brand | hybrid | [SKILL.md](../skills/panda-logo/SKILL.md) |
| panda-manual | discipline | docs-brand | hybrid | [SKILL.md](../skills/panda-manual/SKILL.md) |
| panda-perf | discipline | full | hybrid | [SKILL.md](../skills/panda-perf/SKILL.md) |
| panda-plan | discipline | core | hybrid | [SKILL.md](../skills/panda-plan/SKILL.md) |
| panda-red | orchestrator | security | user-only | [SKILL.md](../skills/panda-red/SKILL.md) |
| panda-refactor | discipline | architect | hybrid | [SKILL.md](../skills/panda-refactor/SKILL.md) |
| panda-release | orchestrator | full | user-only | [SKILL.md](../skills/panda-release/SKILL.md) |
| panda-requirements | discipline | core | model-allowed | [SKILL.md](../skills/panda-requirements/SKILL.md) |
| panda-research | discipline | architect | model-allowed | [SKILL.md](../skills/panda-research/SKILL.md) |
| panda-review | discipline | core | model-allowed | [SKILL.md](../skills/panda-review/SKILL.md) |
| panda-security | discipline | security | hybrid | [SKILL.md](../skills/panda-security/SKILL.md) |
| panda-setup | orchestrator | full | user-only | [SKILL.md](../skills/panda-setup/SKILL.md) |
| panda-simplify | discipline | architect | model-allowed | [SKILL.md](../skills/panda-simplify/SKILL.md) |
| panda-skill-lab | discipline | full | hybrid | [SKILL.md](../skills/panda-skill-lab/SKILL.md) |
| panda-spec | discipline | architect | hybrid | [SKILL.md](../skills/panda-spec/SKILL.md) |
| panda-test | discipline | core | hybrid | [SKILL.md](../skills/panda-test/SKILL.md) |
| panda-verify-bootstrap | orchestrator | full | user-only | [SKILL.md](../skills/panda-verify-bootstrap/SKILL.md) |
| panda-write | discipline | docs-brand | hybrid | [SKILL.md](../skills/panda-write/SKILL.md) |
<!-- catalog:end -->
