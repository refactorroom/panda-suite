---
name: panda-setup
description: Explicit invocation only. Initialize projects or prepare repositories for agents. Verify stack versions, structure, instructions, Git ignores and commands. Support read-only setup audits.
tier: orchestrator
disable-model-invocation: true
metadata:
  invocation_mode: user-only
  profile: full
  token_budget: "1900"
  capabilities: setup
---

# Panda Setup

Verify working commands, agent instructions and ignores. Leave ordinary features
to implementation. For optional project settings, preview `init --project-config
--dry-run`. Apply only the approved diff. Managed rollback preserves settings.

## Infer the request

Infer the mode from the request and destination.

- **New project** — Create a minimal app in an empty or absent destination.
- **Existing project** — Fill gaps. Preserve architecture, dependencies,
  package manager, locks and user settings. Propose migrations, manager
  changes and major upgrades separately.
- **Readiness audit** — For inspection, advice, previews or “do not change”,
  report gaps and propose edits without changes.

Only for container, infrastructure or CI authoring or requested upgrades read [operations](references/operations.md).

## Authorization

An explicit setup request authorizes reversible edits inside the target
project: generated or adapted source, dependency installation into the project,
agent instruction files, `.gitignore`, example environment files, and local
verification. It does not authorize commits, pushes, deployment, global tool
installation, changes to user/global host configuration, real credentials,
paid or external services, deleting user files, or rewriting the Git index.
Ask only for an unresolved consequential choice or an action outside this scope,
and continue independent work meanwhile.

## Workflow

1. Inspect instructions and referenced files, manifests, pins, locks, source,
   scripts, CI, ignores and Git status. Report missing inputs.
   Follow [discovery and versions](references/discovery-and-versions.md).
2. Resolve app scope, stack, destination, module name, persistence, identity,
   integrations, deployment limits, agent hosts and team conventions.
   Offer two or three choices with a recommendation. State low-impact defaults and proceed.
3. Follow [stack discovery](references/stack-discovery.md) and matching
   [stack notes](references/stack-notes.md) per application. Verify runtime
   support, compatibility, release status and scaffolding against current
   official docs or package metadata. Explain pin conflicts. Prefer compatible
   stable releases. No prerelease or existing app upgrade unless requested.
4. Build the smallest working structure. Honor user architecture, then framework
   conventions. Add useful files and required services only. Run official generators
   only in empty destinations or after verifying overwrite behavior.
5. Reconcile AGENTS.md and selected host files per [agent harness](references/agent-harness.md).
   Preserve rules. Document real paths and commands. Distinguish installed
   dependencies, plugins and services from proposals.
6. Follow [Git ignores](references/gitignore-and-artifacts.md). Preserve rules
   and trackable examples. Check with Git. Report tracked sensitive or temporary
   files without touching the index.
7. Verify [readiness](references/readiness.md) through actual install, build,
   types, lint, tests and smoke request or page load. Require all applicable
   checks for readiness.

Inspect before editing. Reruns must preserve customizations without duplicates.
On failure stop dependent work, preserve results and give the error and resume
steps. Give commands for missing tools. Label unverified versions.
Report changed files, stack choices with current sources, startup commands,
each check with command and status, gaps and user actions. No peer required.
Offer the [glossary](references/glossary.md) for terminology without creating it.

For Suite bootstrap from a confirmed root, preview `panda-suite init --dry-run`.
Default to project .agents/skills, core and no stub. Inspect Go, Node/Bun/TS, Python,
.NET, Rust, Docker, workflows and host configs without running project scripts.
Show conflicting markers and resolved destination. --yes accepts safe defaults.
--non-interactive never prompts. Optional --stub AGENTS.md or CLAUDE.md follows a
successful install, preserving existing files. Rollback covers managed skills only.

## Decision triggers

Open a rule only when its trigger could change a choice. Skip routine reads.
In the final report cite only rules that changed a decision, with local path,
before → after and reason. Otherwise say “No principle changed a decision.”

- [Wider diff or wrapper](references/_principles/diff.md)
- [Extra layer](references/_principles/subtract.md)
- [Invalid states](references/_principles/domain.md)
- [External input](references/_principles/edge.md)
- [Brittle test](references/_principles/behavior.md)
- [Proxy evidence](references/_principles/artifact.md)
- [Interrupted write](references/_principles/crash.md)
- [Bulk evidence](references/_principles/context.md)
