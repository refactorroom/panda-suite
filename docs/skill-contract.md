# Skill contract and extension

Keep the complete skill directory. Include frontmatter in the 8,192 UTF-8 byte
and 500 line limits for SKILL.md. Count each newline plus one for the file,
including a final newline. Keep descriptions within 1,024 characters. Resolve
links locally without symlinks. See [v2 evidence and migration](v2.0.0.md).

Each skill provides its identity and triggers in YAML frontmatter, then the
inputs, workflow, outputs, completion conditions, scope, missing-information
behavior, and integration boundaries needed to perform its task. Those elements
need not be repeated as mechanical headings.

Essential rules are local to each skill so copying a specialist directory alone
does not break it. A specialist may name an optional peer capability, but does
not require another skill, a parent folder, or Panda Lead. Skill-local references
contain conditional detail. This file is maintainer guidance, not a required
runtime dependency.

Evidence distinguishes direct observations, source-based inference, proposals,
assumptions, and unknowns. Verification includes actual commands/results or an
explicit not-run/blocked reason. Artifact creation does not imply permission to
change application code, deploy, publish, or trigger external side effects.

To add a capability:

1. Establish a distinct user need and test scenario that existing skills do not
   cover. Prefer improving an existing skill over adding an overlapping one.
2. Create one independently usable `skills/<name>/SKILL.md` with a matching name
   and a precise discovery description. Put necessary references inside it.
3. Add the route, catalog expectation in the validator, a meaningful scenario,
   and documentation. Avoid mandatory cyclic dependencies.
4. Validate metadata and references, test direct and routed behavior, and report
   what the comparison actually supports. Keep baseline failures and successes.

The essential expansion adds requirements, testing, impact, release, and skill evaluation. Advanced standalone skills require a demonstrated distinct need.

## Validation thresholds

Tier 0 is YAML including delimiters. Tier 1 is the remaining body. Tier 2 is triggered text.
Estimate each independently with LF-normalized Unicode characters divided by four, rounded up.
Warn/fail above 120/160 discovery tokens, 3000/3600 in aggregate, 1400/1900 body,
1500/2500 per lazy file and 350/500 per worker brief. Preserve stricter byte and line checks.
Check `contracts/resources.json` for triggers and `profiles.json` for membership. Generate
copies with `python scripts/resources.py --write`, refresh `python scripts/package_inventory.py`,
then `python scripts/check_manifest_parity.py --write`. Review generated diffs and bound exceptions
to approved content. Never regenerate the baseline simply to clear a failing check.

Later bounded increases require a previously reviewed `grants` map on the PR base
in `tests/baselines/exceptions.json`. Keys are total names, `skills.<name>.<field>`
or `chains.<name>.session`. Record old, limit, reason, review, trigger, from_revision
and to_revision. Revisions are the source inventory digests in the two profiles.
A candidate-only snapshot or grant cannot approve an increase.

## Typed invocation

ADR 01 assigns each workflow to one explicitly selected owner. A tier describes
invocation rights. A profile selects files for installation. The nine orchestrators
use `tier: orchestrator`, literal `disable-model-invocation: true`, string
`metadata.invocation_mode: user-only` and a local Codex policy with
`allow_implicit_invocation: false`. Disciplines use `tier: discipline`, literal
`false` and their existing eligible mode. A profile alone grants no authority.

Declare cross-skill edges in `contracts/composition.json` with canonical names,
local source and trigger. Only an orchestrator may invoke a discipline.
A recommendation is inert. A handoff stops until explicit selection.
Use the local resource graph for reads. Keep the fixed, expanded and defect
cost cohorts separate from invocation rights. Review indirect prose for
hidden calls and fallback loops. Free text cannot prove host enforcement.

Regenerate with `python scripts/package_inventory.py` followed by
`python scripts/check_manifest_parity.py --write`. CI parses duplicate-safe
YAML and checks profiles, policies, sources and edges. The Node-only checker
binds those parsed headers and exact source bytes to the packaged projection.
Any byte change requires regeneration and review. The trusted CLI is the
verification boundary. It cannot attest to a replacement of itself.
