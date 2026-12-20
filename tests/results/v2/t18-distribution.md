# T18 distribution and discovery — partially verified

The local check used macOS 27.2.1 arm64, Codex CLI 0.177.4 and Claude Code
2.1.335. It applies to commit `ad282fa5b2f7a53b22cd086a74aaddea90db7754`
and `panda-suite-2.0.0.tgz` with SHA-256
`010c68778e2c49539bcff5a2a74986b15157895fee7acf32233a030f6aa60eca`.
The later verification commit and separate Cognitive work are outside this candidate.

## Checks completed

The clean rebuild matched the frozen archive byte for byte. All 178 archive
files matched the expected inventory and contents, including the installer
metadata used to restore the Debugger source .gitignore. No reviewer fixtures
shipped. All 29 installed trees and managed file hashes matched source.
The Python suite passed 141 tests, Node passed 15, and the documentation
checker verified 77 pages and 5,978 links.

| Mode | Input and observation | Result |
| --- | --- | --- |
| Codex plugin | Local marketplace `plugin/read`, exact `panda-suite:<name>` and enabled entrypoint paths under `skills/<name>/SKILL.md` | 29/29 |
| Codex standalone | Source installer, project `.agents/skills/<name>/SKILL.md`, `skills/list` with reload | 29/29 and 8/8 solo |
| Claude Code plugin | Both manifests validated, inline plugin details listed 29 skills, initialization reported `panda-suite:<name>` | 29/29 |
| Claude Code standalone | Packaged CLI, project `.claude/skills/<name>/SKILL.md`, initialization reported bare command names | 29/29 and 8/8 solo |

Each solo project contained one of Brainstorm, Debugger, Execute, Lead, Plan,
Review, Skill Lab or Test. Both installation methods preserved every file.
Local Markdown references resolved with no peers installed. Claude returned
no suite commands in an empty project. Its initialization response supplies
names, so the path evidence comes from the isolated install and file hashes.

The first Codex standalone check ran below a plugin checkout and returned
prefixed names. A disposable parent with just the Claude plugin manifest
reproduced the prefix. A parent with only root plugin.json returned bare
names. Keep standalone projects outside plugin trees. A separate duplicate
control exposed two panda-plan paths, one project and one disposable user
copy. The isolated check correctly rejected the latter. No global copy was changed.

## Reproduce the inventory

Use Python 3.12 with the repository development requirements, Git, Node and
the indicated CLIs. Run from the verification checkout on macOS. Keep TMPDIR
outside plugin directories. Supply the original archive.

```sh
python -B tests/reviewer/v2/check_distribution.py "$ARCHIVE"
```

The probe exports the pinned revision from local Git, creates temporary homes,
blocks network access, restricts file writes and denies reads from the user's
three standard skill directories. It sends only inventory requests. A write
outside the temporary home was denied. The checker rejected a wrong digest
and detected a removed Plan dependency reference in a disposable copy.
These controls apply to the inventory process. They cannot establish model
tool mediation or independent review isolation.

## Qualification rerun on the accepted D4 environments

The release owner accepted the two macOS hosts above and the
[reproducible rollback build](t19-upgrade.md) for this frozen T17 candidate.
D4 is closed for these inputs only. The fresh inventory, individual installs,
archive comparison, refusal, restore and retry checks passed. Both launcher
digests matched the original protocol. No support for another build is inferred.

The local Codex transport check used a fixed synthetic marker and a loopback
endpoint that returns a scripted response. The original M2 runtime inventory
was stale. Rebuilding the candidate inventory from T17 changed ten digests
and added four resources. The staged runtime subset matched 146 candidate
and 138 baseline archive members. The original launch records were preserved.

| Offline control | Observations | Limit |
| --- | ---: | --- |
| Explicit instruction bodies | 16/16 | Eight selectors per revision reached the endpoint with the expected body |
| Catalog and fixture layouts | 27/27 | Ordinary, v1 and v2 across nine permission profiles |
| Refusals | 5/5 | Synthetic budget, turns, text calls, fixture calls and deadline |
| Scripted broker exchanges | 9/9 | Eight nonempty suites and one text profile, no native tools forwarded |
| Reviewer transport | 2 distinct threads within the exchanges | Receipt only, no grading |

The [offline checker](../../reviewer/v2/check_preflight.py) reconciles the 57
records against the pinned profiles, release archives and synthetic action
digests. Run `python3 -B tests/reviewer/v2/check_preflight.py .panda-suite/evaluations`
with the restricted records available. The JSONL digest is
`0ed4102a4bfd1b1ccbbdaea6830b981f9af525ec64426b5d9aff82dcb9a2ad8d`.
Ten altered copies were rejected, including reused receipts, a fabricated
verdict, a changed action digest and a missing denial. These consistency checks
cannot authenticate a launch or demonstrate a real model's behavior.

## Remaining qualification

No explicit model task, natural selection, fallback response, delegated review
or denied model tool call was observed in any of the four modes. Persistent
plugin installs were outside the local check. The earlier T16 fixture traces
still validate against identical skill bytes. The feature trace loaded Lead,
Plan, Craft, Brainstorm and Impact. The mixed incident trace also loaded
Debugger. Solo planning loaded Plan alone. These historical cases cannot
replace a matched small-plan and defect-plan comparison on each host.

D3 remains open. The authorized scope is this ChatGPT session and existing
local resources. Codex used a ChatGPT login with no configured alternate
provider. Four candidate output-limit settings were rejected by strict
configuration. A thread goal budget cannot establish a provider stop.
The earlier on-device probe exceeded both requested limits. Claude Code
was signed out. No compatible local inference path was verified.

Before collection require a fixed model build and matched settings, a demonstrated
hard limit including reasoning, exclusive mediation of live actions, isolated
independent grading and a signed launch. Then exercise missing resources,
untrusted inputs, restricted delegation, natural selection and explicit tasks
in the approved modes. Keep T18 open until those results are available.
