# Panda Suite

Version **2.4.0** · 35 independent skills

For explicit approval gates and evidence-based handoffs, [opt into PANDA-ADLC](docs/usage.md#opt-into-the-development-lifecycle). Standalone skills remain available.

Core includes Lead but lacks mandatory lifecycle skills. In this checkout,
check `panda-suite doctor --adlc --destination .agents/skills` before opting in.
To [find a specialist offline](docs/usage.md#offline-discovery), try
`panda-suite suggest "debug a crash" --destination .agents/skills`.
Lead requires explicit invocation.

![Cyberpunk Panda Suite branding](images/branding.png)

Independent Agent Skills for engineering and product delivery, coordinated when
useful by **Panda Lead**. Think clearly. Build carefully. Ship confidently.

The suite covers discovery, planning, design, implementation, debugging, review,
verification, documentation, and delivery handoff. It is Markdown instructions
plus small maintenance tools. It does not run an agent service or require
multi-agent execution.

[Documentation site](https://refactorroom.github.io/panda-suite/) · [ภาษาไทย](README.th.md) · [Architecture](docs/architecture.md) ·
[Verification and limitations](docs/verification.md)

Start with the [complete usage guide](docs/usage.md): invocation syntax, inputs,
copyable examples and expected outputs for every skill.

**Upgrading from v2.3.0?** Follow the [upgrade and recovery steps](#v240).
Use the v2.4.0 CLI for these steps. A plain unpinned `update` keeps the
current selection, including the 31 skills of a full v2.2.0 install. Review
`update --profile full --dry-run --destination .agents/skills` to add Design,
Examine, Verify Bootstrap and Correct. Use `$panda-lead` explicitly for
coordination or `$panda-review` directly for review. CLI rollback restores
one managed generation. Update Codex and Claude plugins in their own hosts.
Execute reports **failed** for any outstanding required failure. Otherwise it
reports **verified** for all checks passed, **partially verified** for some
passes with gaps, or **unverified** for no demonstrated pass. Implementation
and independent review have separate outcomes. Use a clean destination and
save the previous installation with its state before any upgrade.

[v1.10.0 release notes](docs/v1.10.0.md) cover the new choices after diagnosis and independent final review. Plan now runs its own checks without loading other skills.

[Panda Craft](docs/panda-craft.md) composes explicitly selected specialists around
a shared outcome, compact handoffs and acceptance evidence.

## Skills

| Skill | Use it for |
| --- | --- |
| `panda-verify-bootstrap` | Explicitly generate and rehearse a project-local verifier |
| `panda-correct` | Explicitly turn repeated mistakes into tested guards |
| `panda-examine` | Explicitly confirm dependent choices for one proposal |
| `panda-requirements` | Clarify actors, business rules and testable acceptance |
| `panda-test` | Design, add, run and assess effective tests |
| `panda-impact` | Trace dependencies and compatibility before a change |
| `panda-release` | Prepare evidence-based release readiness without deployment |
| `panda-cognitive` | Recover task context and check remaining work against evidence after interruptions |
| `panda-skill-lab` | Design and evaluate skills with honest baseline comparisons |
| `panda-invaris` | Run and interpret Invaris checks, challenges, mutations and campaigns |
| `panda-evaris` | Design and interpret Evaris agent and skill evaluations |
| `panda-lead` | Select the smallest workflow and coordinate requested activities |
| `panda-git` | Inspect Git state, classify commit messages, and perform authorized Git operations |
| `panda-setup` | Initialize or prepare projects for agent-assisted development with current versions, agent instructions, ignore rules and verified commands |
| `panda-clean` | Preview tool caches and clear only selected caches or explicitly requested generated files |
| `panda-craft` | Compose explicitly selected specialists with shared acceptance and outcome verification |
| `panda-design` | Design React components and frontend UX with shadcn/ui or MUI. See the [guide](docs/panda-design.md) |
| `panda-logo` | Create, refine, audit, and package brand assets with verified SVG and raster exports. See the [usage guide](docs/panda-logo.md) |
| `panda-brainstorm` | Explore a problem, constraints, assumptions, and alternatives |
| `panda-research` | Answer technical questions and verify capabilities with traceable evidence |
| `panda-learn` | Learn unfamiliar code through source tracing, mental models and optional guided practice |
| `panda-plan` | Define ordered tasks, dependencies, acceptance, and verification |
| `panda-execute` | Implement one authorized unit and report actual verification |
| `panda-debugger` | Investigate a failure and establish causal confidence; preserved upstream |
| `panda-security` | Audit code, dependencies, CI/CD, Agent Skills, MCP and verification harness security |
| `panda-red` | Scan workflows, authorized surface mapping, lab validation and bug-bounty preparation |
| `panda-blue` | Threat hunting, incident reconstruction, fix verification and dated threat intelligence |
| `panda-perf` | Profile performance and memory; produce verified optimization diffs |
| `panda-review` | Find material defects in a bounded change |
| `panda-simplify` | Assess unnecessary complexity while preserving invariants |
| `panda-refactor` | Carry structural improvements from assessment through behavior-preserving changes and verification |
| `buddhist-method` | Apply optional reasoning discipline at relevant decision points; preserved upstream |
| `panda-write` | Create, review, and update accurate engineering documentation |
| `panda-spec` | Specify current and proposed technical contracts in Thai or English |
| `panda-manual` | Document observed user journeys or label supplied-evidence drafts |

Specialists work independently. A function explanation needs no project plan.
Brainstorming does not authorize implementation. Debugging does not automatically
start planning or documentation. Buddhist Method is optional rather than a stage
between every activity. Requirements, research, testing, impact, release, and skill evaluation are supported.

## Security and performance

`panda-red` covers offensive and assessment work: scan workflows, offline surface
mapping, approved lab validation and bounty preparation, with engagement boundaries.
`panda-blue` covers defensive work: hunting, incident reconstruction, fix
verification and dated threat intelligence; it never contacts targets. Both share
case/evidence records and were split from the former `panda-recon`. Active scanner
adapters and telemetry automation remain later phases. See the
[Red guide](docs/panda-red/README.md), the [Blue guide](docs/panda-blue/README.md)
and the [earlier P0 design](docs/panda-recon.md).

`panda-security` audits scoped code or diffs and triages dependency reports. Findings
include severity, confidence, attack conditions, source evidence, mitigations,
and regression checks. It validates scanner matches, redacts potential secrets,
and reports missing coverage without claiming whole-system security.

It also audits Agent Skills, prompts, hooks, MCP tools and verification harness
boundaries. Use `quick`, `deep`, `skills` or `verify` as request cues. Invaris,
Evaris and Itervyn guidance is conditional and version-aware; none is required.
This checkout renames `panda-sec` to `panda-security` without adding a second skill.
See [design, migration and evaluation](docs/panda-security.md). Historical trials
retain the old name.

`panda-perf` traces algorithmic cost, memory retention, redundant queries, N+1
patterns, and query plans. It delivers concrete optimization diffs, preserves
behavior, and separates static hypotheses from representative measurements.
Analysis is read-only; requested local optimizations may be applied and tested.

See [v1.1.0 scope and verification](docs/v1.1.0.md) for trials, shared quality
checks, and remaining limits.

## Research and documentation

`panda-research` investigates bounded engineering questions using primary sources,
versioned documentation, and repository evidence. It returns a direct answer,
citations, contradictions, and explicit unknowns. A saved note is optional.

`panda-write` creates, reviews, and updates engineering documentation in English
or Thai. It traces each integration independently and separates implementation,
configuration, deployment, and external guarantees. Substantial handovers can load
additional guidance; small guides stay small.

See the [Research contract and checks](docs/panda-research.md) and
[Write refinement and checks](docs/panda-write-refinement.md). Both work without
Lead. Research answers a question; Brainstorm explores directions; Write produces
documentation; Spec defines proposed contracts and design.

## Install from this checkout

Use one method to avoid duplicate skill names. Check out the `v2.4.0` release tag. For the latest merged code, use `main` in place of the tag.

```sh
git clone --branch v2.4.0 https://github.com/refactorroom/panda-suite.git
cd panda-suite
```

Run the commands below from that checkout. All source files are included; no
recursive checkout or bootstrap is needed. This command installs from source.

**License status:** original Suite files use MIT; Buddhist Method retains its MIT
license. The pinned Panda Debugger revision has no LICENSE file. Its owner authorized
redistribution in the Panda Suite npm package and the Claude Code and Codex plugins.
The Suite license does not cover it.
See [source notices](SOURCE_NOTICES.md).

### Claude Code

From this repository, load without installing:

```sh
claude --plugin-dir "$PWD"
```

Then use `/panda-suite:panda-lead` or a specialist such as
`/panda-suite:panda-review`.

For persistent local marketplace installation:

```sh
claude plugin marketplace add "$PWD"
claude plugin install panda-suite@panda-suite
```

For the historical 22-skill revision, the manifests were validated with Claude Code
2.1.251, and its component inventory discovers all 22 skills. Persistent
installation and interactive model invocation were not exercised.

### OpenAI Codex

For local plugin installation:

```sh
codex plugin marketplace add "$PWD"
codex plugin add panda-suite@panda-suite
```

Use the installed skill selector. Codex 0.159.2's plugin inventory exposes
`panda-suite:panda-lead` and `panda-suite:panda-review`; select those names, or
reference `$panda-suite:panda-lead` in your request.

On the historical 21-skill revision, the manifest and all 21 plugin skill paths were read by the
actual Codex app-server. Standalone discovery below was also tested. Persistent
plugin installation and interactive invocation were not exercised, and no global
user configuration was changed during validation.

### npm CLI for standalone skills

The npm CLI requires Node.js 20 or newer. Install selected skills and later
update the managed copies with:

```sh
npx panda-suite@latest install --skill panda-plan --skill panda-execute
npx panda-suite@latest update
```

Use `--all` instead of the `--skill` options to install all bundled skills. The
default destination is `~/.agents/skills`; append `--destination /path/to/skills`
to both commands to manage a different host or project directory. Restart or
refresh the host after changes. `@latest` requests the latest published CLI;
the skill contents come from that package version. In an interactive terminal, an older
CLI checks for a newer npm release and asks whether to run the requested command
with that version. Declining, offline use, and non-interactive runs continue with
the current version; set `PANDA_SUITE_SKIP_UPDATE_CHECK=1` to skip the check.

#### Profiles and recovery

Run these examples from the checkout. Use an explicit destination outside the suite when
trying changes. Published versions can have different commands.

```sh
node bin/panda-suite.js init --dry-run
node bin/panda-suite.js install --profile core --destination "$SKILLS_DIR" --dry-run
node bin/panda-suite.js update --profile architect --destination "$SKILLS_DIR" --dry-run
node bin/panda-suite.js doctor --destination "$SKILLS_DIR"
node bin/panda-suite.js rollback --destination "$SKILLS_DIR" --dry-run
```

In this checkout, preview [project settings](docs/usage.md#project-settings) with
`init --project-config --dry-run`. Confirm the diff interactively or provide its
`--approve-config` digest. Rollback preserves the project file.

Use the package built from a verified tag to [pin a project selection](docs/usage.md#project-skill-locks).
An untagged checkout cannot issue pins. With the tag-bound CLI,
preview `install --profile core --write-lock --destination .agents/skills --dry-run`.
Review the full selection, then omit `--dry-run`. Share `.panda/skills-lock.json`
and use the matching package with `install --destination .agents/skills`
to reproduce it. Preview a change with `update --repin --destination .agents/skills --dry-run`.
Rollback preserves the lock. Doctor reports any mismatch.

Set SKILLS_DIR to an isolated skills directory first. Without a lock, select skills
for install using repeated --skill flags, --all or --profile. The profiles are core
(8), architect (14, including core), security (5), docs-brand (4) and full (35).
Profile install adds missing skills. Profile update also refreshes selected managed
members. Bare update keeps your unpinned selection or restores your pinned selection.
None prunes unrelated skills. Keep unmanaged Python or plugin copies separate.

Run init at a confirmed project root. It reports detected tools and host markers. Defaults
are core, project .agents/skills and no new instructions. Use --yes for safe defaults or
--non-interactive for unattended input. Use --stub AGENTS.md or --stub CLAUDE.md to
create a missing file only after successful installation. Existing files survive. Stub
failure leaves skills installed. --dry-run makes no disk or network changes in the CLI.
Set PANDA_SUITE_SKIP_UPDATE_CHECK=1 to skip optional update offers.

On macOS and Linux, a first project-local init creates .codex/hooks.json and
.codex/panda-quoted.cjs when both paths are free. Review and trust the hook in
Codex to block quoted protected selectors and direct tool requests for protected
entry files on supported paths. Use --no-codex-hook
to skip it. Existing managed projects, other destinations and global settings stay
unchanged. The generated command uses absolute paths. Keep it local. See
[hook setup and removal](docs/routing.md#block-quoted-selectors-in-a-codex-terminal-project).

The first changed operation migrates .panda-suite-state.json from v1 to v2. Older clients
may reject v2. Local drift and unmanaged collisions block writes. Keep the destination
and its adjacent private .panda-suite-<id>.json archive together. The CLI retains one
previous generation. A no-op keeps the same recovery point. Run doctor read-only before
rollback. After checking the preview, omit --dry-run to restore that generation once.
Rolling back a first install removes unchanged managed additions. Stubs and unrelated
files remain. Per-directory changes can expose gaps or mixed versions during installation.

After interruption, preserve the destination, archive, lock and .panda-suite-transaction.
Confirm no process is writing. Compare intent.json, state.before, backup trees and
current state hashes. After a verified commit keep the new generation. Before commit
restore only confirmed transaction-owned changes and matching prior state. Stop on any
uncertain ownership or missing evidence. Never delete an unexplained lock or journal.

Read the [invocation matrix](docs/invocation-matrix.md) and [workflow contracts](docs/usage.md).
Metadata fields invocation_mode, profile, token_budget and capabilities are advisory
where hosts lack enforcement. user-only requires explicit invocation. model-allowed
permits focused analysis. hybrid requires authority for writes. No mode authorizes side effects.

For maintainers: branch from `dev` and open feature PRs back into `dev`, the
integration branch. Promote `dev` to `main` through a PR and keep the merge
commit. `main` is the default production branch and the source for releases.

Before release, [verify the candidate](docs/verification.md#qualify-a-candidate)
and check package ownership and redistribution rights in `SOURCE_NOTICES.md`.
Keep the approved bundle for recovery. The tag workflow rehearses publication
locally. Live release requires separate authorization.

### Standalone skills and compatible hosts

The copy utility uses Python 3.10+ and the standard library. Choose your host's
documented discovery directory. For a Codex project:

```sh
python3 scripts/install-skills.py --destination /path/to/project/.agents/skills --all
```

For selected user-level Codex skills:

```sh
python3 scripts/install-skills.py --destination "$HOME/.agents/skills" --skill panda-lead --skill panda-plan --skill panda-execute
```

For a standalone Claude Code specialist:

```sh
python3 scripts/install-skills.py --destination "$HOME/.claude/skills" --skill panda-spec
```

The installer copies complete directories and refuses existing names, including
late directory collisions. It does not overwrite a previous installation. Review
and back up an old copy before replacing it. An I/O error during copying can leave
a partial newly created directory; inspect it before retrying. Restart or refresh
the host if a new skill does not appear.

Standalone Codex invocation uses `$panda-lead`, `$panda-plan`, or `$panda-spec`;
standalone Claude Code uses `/panda-lead`, `/panda-plan`, or `/panda-spec`.
Other Agent Skills hosts need their own documented discovery/instruction-loading
mechanism. Format validation alone does not prove those runtimes are compatible.

## Update an existing installation

Check the installed version and source before updating. Stay on a pinned
checkout until you approve a new revision. The [offline release checks](docs/verification.md#offline-release-rehearsal)
cover both plugin formats. Verify the loaded skills in your host after any refresh.
The npm project lock covers managed skills only. Before switching versions,
save the plugin source revision. To recover, restore that revision, reinstall
in each host, restart it and verify the loaded source revision and skill files.

For a Git-backed Codex marketplace, refresh its snapshot and install the current
plugin version:

```sh
codex plugin marketplace upgrade panda-suite
codex plugin add panda-suite@panda-suite
```

For a Git-backed Claude Code marketplace, update the marketplace and plugin:

```sh
claude plugin marketplace update panda-suite
claude plugin update panda-suite@panda-suite
```

For a marketplace configured from a local checkout, first update that checkout to
the desired release, then run the relevant plugin command above. If you use
`claude --plugin-dir`, restart Claude Code from the updated checkout. Restart the
host after updating a plugin so it loads the new skills.

For standalone skills in Codex, Claude Code, or another compatible host, update
the checkout first. The installer refuses existing skill directories. For each
skill you want to refresh, move its existing directory to a safe backup location,
then reinstall it from the checkout. For example, to refresh the user-level
Codex `panda-plan` skill:

```sh
mkdir -p "$HOME/panda-skill-backups"
mv -i "$HOME/.agents/skills/panda-plan" "$HOME/panda-skill-backups/panda-plan"
python3 scripts/install-skills.py --destination "$HOME/.agents/skills" --skill panda-plan
```

Run the installer from the updated checkout. Choose an unused backup name if one
already exists, and use your host's documented skills directory for other hosts.
Repeat for each installed skill you want to update, then restart or refresh the host.

## Examples

These prompts use standalone Codex names; use your installation's selector above.

```text
$panda-lead Explain what this function does.

$panda-learn ./src Teach me how a request reaches storage. Start with the
mental model and trace actual code. Read-only; offer guided practice only if useful.

$panda-security Audit src and the supplied dependency report. Rank supported
vulnerabilities, redact secrets, and give fixes and checks. Do not edit or scan externally.

$panda-perf Analyze this slow operation and propose a concrete optimization diff.
Preserve behavior; run safe local comparisons and state workload limits.

$panda-research Check whether the pinned SDK supports our authentication flow.
Cite version-specific evidence and unresolved claims. Do not change code.

$panda-write Review docs/integration-guide.md against the implementation.
Check each integration separately and report corrections. Do not edit files.

$panda-plan Plan a manager rejection flow from requirements.md and the existing
service. Include acceptance criteria. Do not implement it.

$panda-debugger Investigate why this transfer returns success but balances stay
unchanged. Show evidence and confidence. Do not edit code.

$panda-execute Implement the first approved unit in docs/plan.md. Run the relevant
checks and report any unverified acceptance criteria.

$panda-review Review this diff for material defects. Do not fix it yet.

$panda-spec เขียน Backend Technical Specification ภาษาไทยจาก source code
แยกพฤติกรรมปัจจุบัน ข้อเสนอ และประเด็นที่ยังต้องตัดสินใจ

$panda-manual Document the test application's draft-save journey. Use actual
browser observations and screenshots when available; label anything unverified.
```

For “implement this feature, review it, and update the README,” Lead can use
Plan when needed → Execute → Review → Write. It carries the objective, evidence,
artifacts, decisions, unknowns, next action, and authorization between activities.
It loads specialists as needed through real host capabilities. If a skill or tool
is missing, it reports the limitation rather than claiming an invocation.
See [routing](docs/routing.md) and [skill contract](docs/skill-contract.md).

Use [offline validation](docs/usage.md#inspect-a-project-offline) to check v2 plans
and worker briefs. Keep checkpoints at v1. If a reader lacks support, hand off
the work sequentially with all constraints intact.

Each delegated unit, retry and independent review needs a fresh worker.
[Isolate parallel or modifying workers](docs/usage.md#worker-isolation) in separate
Git worktrees. Native work can remain serial.

## Authorization and evidence

Investigation, planning, review, and simplification recommendations preserve
application source unless changes were requested. An explicit implementation or
fix request already authorizes relevant reversible edits; the suite does not ask
for that approval twice. Material scope, requirement, or risk changes need a new
decision. Destructive operations, production changes, external side effects,
deployment, and publication need authorization covering those actions.

Browser manuals distinguish observed steps from supplied documentation. Missing
browser access produces a labeled draft. Proposed tests remain not run until
executed; passing a small test suite does not establish every acceptance rule.

## Validate and evaluate

On the historical 17-skill revision, Research and Write passed structural validation and Codex discovery.
Their baseline/skill behavioral comparisons are **Not Run**. The v1.1.0 tooling suite corrects the stale restore-test target and adds
scenario-integrity and standalone-installation regressions for all skills.
See the reports above for scope and evidence limits.

Maintenance dependencies are separate from skill use:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/validate-skills.py
python3 scripts/vendor-upstreams.py
.venv/bin/python -m unittest discover -s tests -p 'test_tooling.py' -v
```

Optional host checks:

```sh
claude plugin validate .claude-plugin/plugin.json
claude plugin validate .claude-plugin/marketplace.json
claude --plugin-dir "$PWD" plugin details panda-suite
python3 tests/check_codex_discovery.py
```

See [evaluation instructions](tests/evaluation.md) and the
[recorded results](tests/results/2026-11-07/summary.md). The original comparative
exercise contains real successes and failures: three execution answers passed
four tests while missing a Unicode separator rule, and a compound run later
corrected it. Shared evaluator contexts prevent causal improvement claims.
No speed or token-saving claim is made.

A [browser-observed sample manual](tests/results/browser-manual/manual.md) includes
an actual screenshot from the local synthetic fixture.

## Maintain and extend

Read [upstream integration](docs/integration.md) before changing vendored files.
`python3 scripts/vendor-upstreams.py --restore` restores missing pinned files,
checks downloaded bytes, and refuses local changes. It does not update versions.
Keep new capabilities small, independently usable, and backed by meaningful
scenarios. Follow the [extension contract](docs/skill-contract.md).

Packaging sources: [Agent Skills specification](https://agentskills.io/specification),
[OpenAI plugin packaging](https://developers.openai.com/plugins/build/plugins),
[Codex skill discovery](https://learn.chatgpt.com/docs/build-skills), and
[Claude plugin reference](https://code.claude.com/docs/en/plugins-reference).

## Attribution

[Panda Debugger](https://github.com/akkaraponph/panda-debugger) supplies the existing
investigation workflow, confidence classification, references, tests, and report.

Panda Suite includes the `buddhist-method` skill from the
[akkaraponph/buddhist-method fork](https://github.com/akkaraponph/buddhist-method).
Credit for the original skill goes to [nai0om/buddhist-method](https://github.com/nai0om/buddhist-method).
See [source notices](SOURCE_NOTICES.md#buddhist-method) for the pinned revision
and original MIT license.

Exact revisions and file mappings are in `upstream-lock.json`.
Suite-specific research and trade-offs are in [repository findings](docs/research.md).

## Essential expansion

The five essential skills and their boundaries are described in the [expansion report](docs/expansion.md). Panda Debugger and Buddhist Method are primary Suite skills; their technique Markdown remains under each skill’s `references/`. Source attribution and pinned-byte verification remain in place. No runtime or persistent handoff store was added.

Version 1.2.0 added `panda-refactor`; its behavioral comparisons remain **Not Run**.
Version 1.3.0 adds `panda-learn` from the supplied learning/mentor proposal.
See [Learn's contract and evaluation](docs/panda-learn.md) for actual paired task
results and their limits. Learning remains read-only by default; concise questions
need no mandatory quiz, document or project workflow.

Version 1.4.0 adds `panda-craft` for explicitly selected skill composition. See
[Craft’s contract and evaluation](docs/panda-craft.md) and [release notes](docs/v1.4.0.md).
The single direct/Craft trial pair passed in both arms; no incremental benefit is
established. Stored machine-specific paths are normalized for portability.

### Bounded engineering loops

PANDA-LOOP automatically activates PANDA-ADLC and adds bounded corrections, checkpoints
and evidence-based acceptance to the [development lifecycle](docs/usage.md#opt-into-the-development-lifecycle).
For example, ask Panda Lead to resume a failed slice under PANDA-LOOP
and reconcile effects before retrying. Standalone skills require no runner.

## Read-only checks in this checkout

Run `node bin/panda-suite.js profiles list --json` or
`node bin/panda-suite.js explain panda-plan --json` to inspect profile membership
and optional collaborators. Add `--destination "$SKILLS_DIR"` to explain for managed
presence. Host discovery remains unknown. Use `node bin/panda-suite.js doctor --json
--destination "$SKILLS_DIR"` to inspect drift and recovery state without repair.

With the matching optional self-contained runtime installed, run
`node bin/panda-suite.js validate plan plan.md --root "$PWD" --json` from a real
project root containing the CLI and plan. Otherwise use the absolute CLI path.
No system Python is required. Exit 0 includes sequential legacy plans, 1 means
invalid or unhealthy and 2 means usage, I/O or unavailable tooling. Use manual
checks when unavailable. Validation never runs embedded commands.

## Product decisions in v2.3

Use Brainstorm to compare competing requests with a smaller slice and no
change. Carry the confirmed scope, exclusions, measurement window and stop
rule into Requirements. The [checkout example](docs/usage.md#product-decisions)
shows why a guardrail can stop a rollout even when conversion reaches its target.
A small fix needs no product comparison.

## Service contracts in v2.3

See how [two order clients](docs/usage.md#service-contracts) retry a lost
reply without duplicating a write. The local rehearsal interrupts a backfill
and restores a disposable database after the old column is removed.

## Lead playbooks in v2.3

When you explicitly ask Lead to coordinate work, it starts with one of
[seven ordered checklists](docs/usage.md#lead-playbooks). Keep the original
steps visible on resume. Investigation is read-only. Release requires an
explicit handoff and separate publication permission. You can still ask a
specialist directly.

For fixes, features and refactors, [link four observations](docs/usage.md#runtime-proof)
from the actual workflow. Show the defect, missing capability or current
behavior, trace its cause, identify the smallest change and replay the same
check with regressions. The [CLI examples](docs/verification.md#runtime-proof)
use disposable projects. Direct specialists follow the same evidence rules.

If a delayed write could overwrite a new lease holder's work, ask
`$panda-test` for a [bounded invariant check](docs/usage.md#bounded-invariant-checks).
Keep the runtime test. A model covers only the transitions you specify.

For a visible change at Phase 4, explicitly select `$panda-craft`. Require
[rendered Design and accessibility Test evidence](docs/usage.md#ui-review)
from the same build. You can still ask `$panda-design` for a direct audit.

For [PR feedback](docs/usage.md#review-and-feedback), ask `$panda-review` to
trace callers and consumers and classify each comment. A review request
leaves files, staging and remote threads unchanged.

## Operations in v2.3

Explicitly select Setup for container, infrastructure or CI files and
requested dependency upgrades. The [offline rehearsal](docs/usage.md#operations-and-upgrades)
shows how to stop on unknown health, verify recovery and restore an older
build. Route privacy and licence gaps to their owners before rollout.

## Project verifiers in v2.3

Run `panda-suite doctor --destination .agents/skills --json` to inspect
local guides offline. A stale revision calls for a [separately approved
replay](docs/usage.md#verifier-drift). Keep the first failure and recheck
the same promise after any approved guide change. Installer rollback leaves
project guides in place.

## Prevent a recurring mistake

Explicitly select [$panda-correct](docs/usage.md#panda-correct) after two
distinct occurrences of the same broken rule in one repository. A log and
a review of one event count once. Start with a proposal. Approve edits and
test runs separately. Keep warnings until the guard catches a second way
to break the rule and passes the fix and a nearby valid case.

## Routing in v2.3

Codex may choose among 26 eligible skills. Clean, Correct, Craft, Examine, Lead, Red, Release, Setup and Verify Bootstrap
request explicit selection through `policy.allow_implicit_invocation: false`.
Use the picker or name the intended skill. If two installations share a name,
verify the source or choose a qualified plugin selector before proceeding.
Treat the policy as advisory on unverified hosts. A listing or file read alone
cannot establish enforcement. See [usage](docs/usage.md) and the
[offline evidence rules](docs/verification.md).

**Migrating from v2.2.0** · See the [v2.3.0 guide](docs/v2.3.0.md). Name `$panda-lead` for workflow coordination or
call `$panda-review` directly for focused review. Existing profiles and
standalone install commands stay the same. Selecting a skill grants no
additional edit or publication rights. Plan returns a plan. Execute stops after
one authorized unit. Refactor preserves a chosen invariant. All three and
Design remain available directly. Record unrequested protected
content, including a full body in combined command output, separately from
failure to deliver a named skill. A path alone or incomplete telemetry leaves
primary selection unknown. A successful selector exception applies only to
that disposable session. See the [R2 checks](docs/verification.md#routing-intake-for-23).

Lead, Craft and Setup open a local rule only when it could change a choice.
For example, keep an adapter for a real contract mismatch and drop a speculative
wrapper. See [decision triggers](docs/usage.md#decision-triggers).

Plan and Examine can draft [domain records](docs/usage.md#domain-records).
Confirming a choice grants no write access. Approve each document separately.

## v2.4.0

**Compatible release.** Profiles, skill names and the way you call each skill
stay the same as in v2.3.0. A plain update keeps your selection. Panda Lead
still needs an explicit `$panda-lead`. For a review, ask `$panda-review`
directly. Neither request authorizes edits or publication.

**What changes in use**

- **Direct edits** — When PANDA-ADLC or PANDA-LOOP is active, skills stop before
  feature, migration, public API, large multi-file or high-risk edits until the
  required approvals exist. Small bounded fixes can still proceed with your
  permission to edit.
- **Worker delivery** — Lead's worktree helper refuses committed changes
  outside a worker's assigned files, even when tests pass.
- **Review history** — A saved `review` label is history. After resuming it
  reads `pending` until fresh evidence matches the delivered change.
- **Shared resources** — If a v2 plan uses `alias:` names, joint work needs
  `validate checkpoint --bindings`. Without it, run those tasks one at a time.
- **Validator check** — `doctor --probe-validator` runs an installed validator
  on fixed examples. Plain `doctor` only looks for its files.

**Before starting**, keep the verified v2.3.0 package and a private backup of
the destination with its state, the adjacent `.panda-suite-*.json` recovery
archive and your project files, including `.panda`, `.codex` and `AGENTS.md`.
Run these commands from the project root with Node 20 or newer. Set `CLI` to
the absolute path of `bin/panda-suite.js` in the verified v2.4.0 package. For
offline commands run `export PANDA_SUITE_SKIP_UPDATE_CHECK=1` first. Run one
line at a time. Review every preview and stop on unexpected changes.

**Unpinned project.** This example starts with a v2.3.0 `core` installation
and no `.panda/skills-lock.json`. Doctor exits 0 and labels changed skills
`v2.3.0` and identical ones `unversioned`. If it reports `DRIFT`, stop and compare your edits with the backup.

```sh
node "$CLI" doctor --json --destination .agents/skills
node "$CLI" update --dry-run --destination .agents/skills
node "$CLI" update --destination .agents/skills
node "$CLI" suggest "review the diff" --json --destination .agents/skills
```

In the preview `add` is empty. `replace` lists skills whose files changed.
`refresh` lists skills with identical files and an older version label. Expect
Panda Review from the suggestion. Check lifecycle readiness separately.

```sh
node "$CLI" doctor --adlc --json --destination .agents/skills
```

Exit 1 is expected on core, because Brainstorm, Impact, Spec, Craft and
Release are missing. You can stop here for standalone work. To opt into all
35 skills, preview the additions and confirm them.

```sh
node "$CLI" update --profile full --dry-run --destination .agents/skills
node "$CLI" update --profile full --destination .agents/skills
node "$CLI" doctor --adlc --json --destination .agents/skills
```

Expect exit 0 on a healthy full install. Readiness grants no permission
and does not activate PANDA-ADLC.

**Roll back the last change.** Only the last changed generation is
recoverable. Here that restores the updated core. To return to v2.3.0, roll
back right after the plain update, before expanding. Running an update that
changes nothing keeps the recovery point.

```sh
node "$CLI" rollback --dry-run --destination .agents/skills
node "$CLI" rollback --destination .agents/skills
node "$CLI" doctor --json --destination .agents/skills
```

If the recovery archive is damaged, rollback stops before changing anything.
Restore the private backup instead. Rollback leaves `.panda/config.json`,
hooks, project instructions, the lock and unrelated files alone.

**Pinned project.** If `.panda/skills-lock.json` exists, use this section
instead. A plain v2.4.0 update stops without changes. Use the tag-bound
package, because an untagged checkout cannot issue a lock. Check the selector,
names and digests in the preview. The apply step replaces the team lock, so
agree on it with the lock's owner first.

```sh
node "$CLI" update --repin --dry-run --destination .agents/skills
node "$CLI" update --repin --destination .agents/skills
node "$CLI" doctor --json --destination .agents/skills
```

Rollback after a repin restores the skill files, not the lock. Doctor then
reports `mismatch` and exits 1 if the files differ. If only the version label is
older, it reports `unversioned` and exits 0 without a mismatch. Restore the saved
lock and use the v2.3.0 CLI, or repin again, with the lock's owner.

**Coming from v2.2.0?** Start with this same v2.4.0 CLI. A full installation
stays at 31 skills until you choose `update --profile full`, which adds Design,
Examine, Verify Bootstrap and Correct. A pinned `full` or `--all` selection
grows to 35 on repin. Lead no longer starts automatically, so name
`$panda-lead` yourself.

**Codex hook.** On macOS and Linux, the first project `init` creates
`.codex/hooks.json` and `.codex/panda-quoted.cjs`. After you trust the hook it
can block some prompts and tool calls. Preview with `--dry-run` or skip it with
`--no-codex-hook`. Existing managed projects stay unchanged.

**Optional validator.** Assume no v2.4.0 validator archive is available unless
you have downloaded a named release asset and verified its digest. The v2.4.0
CLI never uses a v2.3.0 validator. To go back, use the v2.3.0 CLI with its own
validator. Installing, updating and rolling back work without one. This check
exits 2 with `unavailable` when none is installed.

```sh
node "$CLI" doctor --probe-validator --json --destination .agents/skills
```

Without a fresh `ready` result, keep plans and worker briefs in the v1 format
or hand the work over one task at a time. Do not reuse an earlier result.

**Plugins.** Use `$panda-suite:panda-lead` in Codex or
`/panda-suite:panda-lead` in Claude Code. Save each plugin's source revision
before upgrading. Then update the source in the host and reload it. A pinned
checkout stays pinned until you change it. CLI rollback cannot restore the
host's plugin cache. To go back, return the source to the saved v2.3.0
revision, reinstall in Codex or Claude Code and restart the host. Both versions
have 35 skills, so a count proves nothing. Compare the loaded source revision
and skill files with the saved revision. Plugin upgrade and restore passed on
macOS with Claude Code 2.1.353 and Codex 0.179.0. That check used a local copy
of the 2.4.0 candidate, not GitHub. Automatic skill selection and model answers
in live sessions have not been tested.
