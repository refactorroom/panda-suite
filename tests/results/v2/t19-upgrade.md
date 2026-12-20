# T19 local upgrade and rollback

The rehearsal passed on macOS arm64 with Node 26.14.0 and npm 11.21.3.
All installations and project edits used disposable copies. The scope was
the npm managed installer. Formal host qualification remains open.

| Input | Git commit | Archive SHA-256 | Files |
| --- | --- | --- | --- |
| Local v1.10.0 tag build | `0e0fbfdf555743733dc41237bc895607b9e77fea` | `a8ee123d93931c552a63f3934ea9ed0279ffa085d3b8b355f31bbf109a69c9d6` | 170 |
| Frozen T17 candidate | `ad282fa5b2f7a53b22cd086a74aaddea90db7754` | `010c68778e2c49539bcff5a2a74986b15157895fee7acf32233a030f6aa60eca` | 178 |

Two offline packs from the clean tag matched. Registry provenance was outside
this check. The first candidate rebuild had identical member contents but
different modes. A fresh checkout created under umask 077 reproduced T17
byte for byte. The rehearsal used the original frozen archive.

## Managed state and recovery

The [rehearsal](../../reviewer/v2/check_upgrade.py) compared every archive
member with Git and verified all 29 skill trees, references and installer
records after upgrade and recovery. Unmanaged notes survived. Tree hashes
cover relative paths, entry modes, file bytes and symlink targets, including
the state file. Timestamps and ownership are outside the comparison.

| Destination | Tree SHA-256 | State SHA-256 |
| --- | --- | --- |
| Original and both v1 restores | `bf192549bd88e0476ee0e1c096203ec510be66b907ba3024f14593a829ea7393` | `4e417c5af59226f27bd173c4ef4dd78065f170127eebf794a239fb0b4b84ae73` |
| Clean v2 update and retry | `d9239bdd574233c229a1379ba078171990832cef02ff3f9c32da00ec407055af` | `6d4e50266190bc4d6b1628dd9742d4a38e37beefb106b74756b69940632e38b5` |

- Independent v1 copies with a modified, added, deleted or symlinked file
  each refused update with exit 1 and identical before/after tree and state
  hashes. A v2 copy with an added file also refused a same-version update.
- A child exited 73 after replacing Brainstorm and before state commit.
  The old state, backup, lock, journal and new entrypoint confirmed a partial
  update. A retry refused without any changes. After confirming process exit,
  the rehearsal retained the entire interrupted tree and restored a matching
  pre-upgrade backup. A clean retry reproduced the successful upgrade.
- The restored v1 installer accepted its original state and reproduced the
  same tree on update. Both revisions passed 15 Node tests each, including
  transaction rollback at replacement and state commit. The frozen candidate
  passed 141 Python tests and the T18 offline distribution probe.
- Both wrong-archive controls and reuse of an existing output directory were
  rejected. Complete backups and detailed logs stay in restricted local storage.

## Saved-plan exercise

This separate native exercise used a disposable copy of the tag's
`tests/results/plan-ready/trials/execute-resume` project. The initial 15 tests
passed. Changing `int(value) <= 0` to `int(value) < 0` in the copy seeded a
stale completion. Installing v2 over the managed v1 copy and inspecting the
checked plan left all project and plan hashes unchanged.

On authorized local resume, the original suite caught a zero-quantity failure
and a downstream import error. The five parser and inventory checks still
passed. I reopened the Task 2 and 3 implementation boxes and all three shared
full-suite checks in the working copy, retaining IDs, earlier evidence and a
separate original. The installer does not interpret plans. No checkbox granted
authority to repair the project.

Restoring the full v1 skills and state left that reopened plan and the two
project failures intact. Offline Claude Code initialization listed all 29
standalone skills after recovery. Removing only the seeded fault restored
15 passing tests. This exercise establishes local handling of the supplied
case. Autonomous host behavior remains unverified.

## Repeat the installer checks

Use the recorded archives and Python 3.12 with the development requirements.
Choose a new private output directory outside any live installation. The
command keeps disposable installations, backups and the quarantined journal.

```sh
python -B tests/reviewer/v2/check_upgrade.py "$V1_ARCHIVE" "$T17_ARCHIVE" "$NEW_DIRECTORY"
```

To rebuild locally, use separate clean checkouts created under umask 022
for the tag and 077 for T17. From each run `npm pack --offline --ignore-scripts`
with the recorded npm version. Verify digests before use. Keep customized
installations with their own matching state. A skills restore cannot retract
sent data, published packages or external actions, or reverse changes to
user artifacts. Assess and recover those separately.
