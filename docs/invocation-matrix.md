# Invocation matrix

Generated from skill metadata and digest-bound overlays.
Claude and Agents routing is advisory until tested on a named host version.
A skill choice never grants permission for a write. See [routing](routing.md).

| Skill | Tier | Mode | Primary profile | Trigger and boundary |
| --- | --- | --- | --- | --- |
| buddhist-method | discipline | hybrid | full | Apply Buddhist work disciplines to check claims, diagnose failures, reconsider decisions and maintain focus under pressure. |
| panda-blue | discipline | hybrid | security | Investigate supplied incident evidence, hunt threats, verify fixes or correlate dated public intelligence (CVE, CISA KEV, EPSS, OSV, OWASP, ATT&CK) with dependencies. Never contact assessment targets. Scans and bounty cases belong to panda-red. Gate writes. |
| panda-brainstorm | discipline | model-allowed | architect | Explore ideas, clarify assumptions and compare engineering or product options before deciding. No implicit edits. |
| panda-clean | orchestrator | user-only | full | Explicit invocation only. Preview and clear selected tool caches or requested generated files. Excludes code cleanup, Git history and task archival. |
| panda-cognitive | discipline | model-allowed | full | Recover constraints, evidence and unfinished work after interruption, context loss or repeated failure. No implicit edits. |
| panda-correct | orchestrator | user-only | full | Explicit selection only. Turn recurring mistakes into tested project guards. Gate edits and execution. |
| panda-craft | orchestrator | user-only | full | Explicit invocation only. Coordinate selected specialists, handoffs and verification for one outcome. Direct specialist tasks need no Craft. Gate writes. |
| panda-debugger | discipline | model-allowed | core | Trace frontend or backend bugs, test failures, incidents and API errors to a proven root cause with source, runtime, browser and log evidence. Gate writes. |
| panda-design | discipline | hybrid | full | Design and audit frontend UI, UX flows, React components, shadcn/ui and MUI. Check accessibility. Exclude standalone logos, teaching and generic debugging. Gate writes. |
| panda-evaris | discipline | hybrid | security | Evaluate agents in Evaris, import results, grade experiments and compare reports. Gate writes. |
| panda-examine | orchestrator | user-only | full | Explicit selection only. Resolve dependent choices for one proposal and confirm scope. Gate record writes. |
| panda-execute | discipline | hybrid | core | Run read-only preflight or implement one approved unit. New plans go to panda-plan. Gate writes. |
| panda-git | discipline | hybrid | core | Inspect Git state, propose commits and handle authorized commits, branches, conflicts, history or recovery. Gate writes. |
| panda-impact | discipline | model-allowed | architect | Trace consumers, dependencies, compatibility and rollout risks before implementation. Report verification needs. No implicit edits. |
| panda-invaris | discipline | hybrid | security | Inspect, author and execute Invaris harnesses, guardrails, mutations and campaigns. Gate writes. |
| panda-lead | orchestrator | user-only | core | Explicit invocation only. Coordinate workflow handoffs. Require named panda-craft. Gate writes. |
| panda-learn | discipline | hybrid | docs-brand | Teach code through a source walkthrough or trace. Developer guides belong to panda-write. Gate writes. |
| panda-logo | discipline | hybrid | docs-brand | Create or audit logos, icons, wordmarks, brand assets, SVG, PNG, GitHub banners and favicons. Exclude general UI implementation, unrelated illustration and ordinary image editing. Gate writes. |
| panda-manual | discipline | hybrid | docs-brand | Write user and administrator manuals, onboarding and walkthroughs from observed journeys or supplied UI evidence. Gate writes. |
| panda-perf | discipline | hybrid | full | Diagnose CPU, memory, query plans and N+1 bottlenecks. Verify optimization diffs against behavior and resource costs. Gate writes. |
| panda-plan | discipline | hybrid | core | Create plans with ordered tasks, dependencies and verification gates. Review or archive plans on request. Implementation belongs to panda-execute. Gate writes. |
| panda-red | orchestrator | user-only | security | Explicit invocation only. Handle requested repository scans and authorized assessments with engagement limits. Defensive hunting, incidents, fix verification and threat intelligence belong to panda-blue. |
| panda-refactor | discipline | hybrid | architect | Assess, plan or implement one structural change preserving observable behavior. Check dependencies, boundaries and invariants against a baseline. Respect analysis-only scope. Gate writes. |
| panda-release | orchestrator | user-only | full | Explicit invocation only. Assess release readiness, prepare notes, deployment checklists, rollback and delivery handoffs for a defined target. |
| panda-requirements | discipline | model-allowed | core | Translate business requests into testable requirements. Resolve actors, permissions, workflow rules, scope and acceptance. No implicit edits. |
| panda-research | discipline | model-allowed | architect | Verify engineering claims and compare capabilities with repository evidence, official docs, standards and research. No implicit edits. |
| panda-review | discipline | model-allowed | core | Review diffs for defects and security findings. Triage PR feedback. No implicit edits. |
| panda-security | discipline | hybrid | security | Audit code, dependencies, CI/CD, Agent Skills, MCP and harnesses for security risks. Verify fixes and report coverage limits. Gate writes. |
| panda-setup | orchestrator | user-only | full | Explicit invocation only. Initialize projects or prepare repositories for agents. Verify stack versions, structure, instructions, Git ignores and commands. Support read-only setup audits. |
| panda-simplify | discipline | model-allowed | architect | Assess complexity and recommend simpler code, architecture, documentation or agent workflows. No implicit edits. |
| panda-skill-lab | discipline | hybrid | full | Improve Agent Skills, evaluate routing and compare reusable benchmarks, host compatibility and overhead. Gate writes. |
| panda-spec | discipline | hybrid | architect | Write backend, frontend, API, data and architecture specifications, RFCs or ADRs from evidence in Thai or English. Gate writes. |
| panda-test | discipline | hybrid | core | Design regression, unit, API and end-to-end tests. Assess coverage. Leave root cause to Debugger. Gate writes. |
| panda-verify-bootstrap | orchestrator | user-only | full | Explicit selection only. Generate project-local verification skills and rehearse trusted feature checks. Gate writes and execution separately. |
| panda-write | discipline | hybrid | docs-brand | Write developer docs, examples and runbooks in English or Thai. User guides belong to panda-manual. Gate writes. |
