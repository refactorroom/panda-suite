# Optional offline validator

The maintainer selected one self-contained runtime per platform on 2026-12-24.
An environment-only Python package would be smaller but would require a compatible
interpreter and package installation on the user's machine. The selected bundle
copies standalone CPython 3.12, pinned dependencies, the v1 and v2 plan and worker schemas, the v1 checkpoint schema and the
same validation modules as the source checkout. Node-only installation stays unchanged.

Build on each target using a trusted relocatable python-build-standalone distribution
and the exact dependencies in validator/runtime.txt. Run the following from the suite
root with an empty staging home. Build inputs must already be installed for offline use.

```sh
python validator/build.py "$STAGING_HOME"
```

Install the resulting directory as a private real directory under
`~/.panda-suite/validators/<suite-version>/<platform>-<arch>`. Only install a trusted
artifact after verifying its provenance. Never install from a task workspace.
The CLI requires matching runtime metadata and uses the bundled interpreter in
isolated mode without site initialization, shell or environment-based module paths.
There is no PATH lookup or automatic download. Retire the exact versioned directory
after confirming no clients need it. Preserve the prior compatible pair for rollback.

The CLI checks the reader and schema bytes against a pinned manifest before
advertising support or validating any artifact. This compatibility check does
not establish provenance. When changing readers or dependency pins, inspect the
staged files and update `readerDigest` in `bin/validator.js` with the reviewed
build's digest. Use the directory printed above as `RUNTIME` and preserve the
builder's manifest order.

```sh
node -e 'const m = require(process.argv[1]); console.log(require("node:crypto").createHash("sha256").update(JSON.stringify([m.dependencies,m.readers])).digest("hex"))' "$RUNTIME/runtime.json"
```

Rebuild on each target and compare against the same digest. Missing or stale
readers require a matching replacement before emitting v2. See the
[offline checks](usage.md#inspect-a-project-offline) for the serial fallback.

Build targets are darwin-arm64 and linux-x64. Each target requires its own offline
relocation, package parity and license review before publication. A build on one
machine gives no evidence for another target. No binary is included in npm.

For offline parity tests point PANDA_VALIDATOR_BUILD at the directory printed by
the builder and run `node --test tests/validator.test.js tests/package.test.js`.
This variable supplies a test fixture only. The CLI always resolves its installed
component from the user's versioned validators directory.

## Staging both release archives

After target testing and license review, include the runtime's LICENSE and
NOTICES.txt alongside runtime.json. Archive the complete directory as
`validator-<version>-<target>.tar` with relative regular files at its root.
Preserve the interpreter's executable mode. Omit directory entries, links,
absolute paths and a leading `./`. Retain the archive SHA-256 separately.

The [release check](verification.md#offline-release-rehearsal) requires both
target digests, matching version, platform, executable header, dependency
metadata and byte-identical readers. A header check cannot demonstrate
execution. Repeat relocation, offline validation and license checks on
each actual target before distribution.

## Native build and evidence

Use the read-only Tests workflow on the exact revision. The existing Node job
proves installation without a validator. The additional matrix runs on macOS
ARM64 and Linux x64 with Node 20, a Python 3.12 bootstrap and zstd. Each runner
checks its own architecture. To reproduce one leg in a private scratch location,
set TARGET to `darwin-arm64` or `linux-x64` on the matching machine.

```sh
work=$(mktemp -d)
python validator/build.py fetch "$TARGET" "$work/inputs"
PANDA_VALIDATOR_REQUIRED=1 python validator/build.py exercise "$TARGET" "$work/inputs" "$work/proof"
```

For a local build, only fetch needs a network connection. The lock in `validator/build.py` records
the full Astral python-build-standalone 20261215 CPython 3.12.16 release and
seven PyPI wheels per target. Fetch also verifies the target-specific
CycloneDX manifest inside the pinned rpds-py wheel. It downloads the 15
required Rust source archives from static.crates.io using the SHA-256 values
in that manifest. Two components marked excluded stay outside this set.
Retain all 23 inputs per target for offline builds. Recheck publisher digests,
platform tags, pins and licence sources when refreshing them.

Exercise rechecks the inputs, installs the wheels without an index or cache
and invokes the staging command above using the isolated interpreter. Only
the release packaging step adds the 31 Rust licence texts to NOTICES.txt,
including the nested PyO3 runtime and Unicode terms. It reads the verified
source archives without extracting or compiling them. It also copies the pinned
LibYAML and Rust standard library notices from `validator/notices/` into the
archive's `notices/` directory. The Rust report is specific to each target.
The Suite's own MIT licence ships as `notices/panda-suite.txt`.
Recheck these texts when the PyYAML or rpds-py wheel changes. The release tar omits
Tcl/Tk, GUI tools, ensurepip, the CPython test directory and the `_dbm`
extension, which links Berkeley DB on Linux. A staging
directory alone is insufficient for release. The exercise command
removes the build prefix before extracting the tar in a fresh private location.
The packed CLI sees an empty executable search path. A required run without
the runtime must fail. The real run must finish Doctor, both plan and worker
formats, checkpoint v1 and negative controls without a skip.

Both the matrix and the aggregate require GitHub-hosted runners. The aggregate
installs the same seven Linux wheels from direct URLs with mandatory hashes,
without consulting an index, a cache or existing installations. It checks the
TAP plans, named tests, counts and target marker. The missing-runtime control
must fail its specific assertion exactly once.

The builder and aggregate check the paths and bytes of all 176 files under
`deps/`. The archive omits the pip RECORD row for the unshipped jsonschema
launcher. To update `DEPENDENCY_DIGESTS`, independently compare installed files
with the verified wheels, check the generated RECORD, INSTALLER and REQUESTED
metadata, then use `dependency_digest` on the reviewed files with paths relative
to `deps/`. Repeat on each target when inputs or installation metadata change.

Each leg also runs all Node tests twice in fresh homes with the verified
v2.2.0 and v2.3.0 consumer fixtures. First omit the runtime. Then extract the exact
archive matching the receipt into another private directory and require
the bundled path. Both runs must report the same positive count with no skips.
Each leg records SHA-256 hashes of the receipt and both full transcripts in
`lanes.json`. Retain it with the tar, receipt.json, absent.tap, packed.tap,
node-only.tap and bundled.tap. Both full transcripts must contain the same
ordered results, matching TAP plans and the appropriate runtime marker. The
`validator-parity` job downloads both artifacts from this run, verifies the
source revision, run attempt, builder, test counts, legal files, archive bytes
and reader binding and prints the two SHA-256 values. Re-run both legs together
on retry. Local results have no hosted identity. Keep the run URL and artifact
digests with the reviewed release evidence before the 30-day CI expiry.

The receipt pins both CPython notices. The standalone distribution's root
LICENSE lists PSF copyright through 2022 and lib/python3.12/LICENSE.txt
through 2023. Review both texts, NOTICES.txt and each wheel's licence.
Independently check the native code for further obligations, including HACL*,
and confirm the bundled LibYAML and Rust standard library notices. The manifest covers only the declared
crates. Record reviewer, date, approved provenance, source
commit, target, tar digest, licence digests and redistribution decision outside
the candidate. Automated receipts always leave redistribution pending.
Withhold both archives on missing approval, changed inputs, expired artifacts
or failed tests. Quarantine the affected pair. Keep the previous matching CLI
and runtime available until the replacement passes both legs and review.

## Check the assembled package on both targets

After an authorized build, keep the bundle immutable. Use the independently
retained SHA-256 of `release.json` and a clean checkout of its tag. Run the
following offline for each target on its own machine with Node 20 and a fresh
private output path. Set `TARGET` to `darwin-arm64` or `linux-x64`.

```sh
python validator/build.py final "$TARGET" "$BUNDLE" "$RECORD_SHA256" "$NATIVE_RECEIPT" "$FINAL_JSON"
```

Use the exact hosted `receipt.json` for this target as `NATIVE_RECEIPT` and
keep `FINAL_JSON` outside the release directory. Its native receipt digest
binds this test to one run and attempt.

This verifies the release record, relocates the selected runtime into a new
home, checks the package bytes and commit, then exercises the installed probe
and reader parity through the packed CLI. The test does no repacking. Preserve
the JSON result and every failed attempt separately. Rehearse the consumer
walkthrough with `PANDA_CANDIDATE_TGZ`, `PANDA_CANDIDATE_SHA256` and
`PANDA_CANDIDATE_COMMIT` from this verified record, plus both verified
predecessors in `PANDA_BASE_TGZ` and `PANDA_PREVIOUS_TGZ`.

For a protected main push, combine the two results with the existing private
[release evidence](../scripts/check_release_evidence.py). Prepare a separate
owner-only JSON file keyed by target. Each entry may include these fields.

- `final` holds that target's complete JSON output.
- `review` repeats the exact `target`, `source` commit and `record`, `package`,
  `archive`, `reader` and `native_receipt_sha256` digests. Include the native receipt's `licences` map,
  `reviewer` name, ISO `date` (YYYY-MM-DD), redacted `reference` to the decision
  and explicit `provenance` and `approved` booleans. Retain
  the independent signed and dated decision outside the bundle.
- `prior_failures` lists redacted evidence references for unsuccessful attempts.
- Supply `download` only after retrieving the named public release asset.
  Record its `release_tag`, `archive` filename and measured `sha256`.
  Remove this observation if the asset disappears or changes.

```sh
python scripts/check_release_evidence.py --root "$ARTIFACTS" \
  --expected "$EXPECTED" --receipts "$RECEIPTS" --bundle "$BUNDLE" \
  --record-sha256 "$RECORD_SHA256" --observations "$OBSERVATIONS"
```

Check both rows of `distribution.targets`. A missing or failed technical result
or missing approval holds the pair. Two passing and approved targets can still
have `download_verified=false`, as with v2.3.0. Authenticate observations
independently. This comparison neither fetches assets nor grants publication
authority. Without a verified download keep the Node-only workflow and serial
handoff available.

## การตรวจสอบก่อนเผยแพร่

ใช้คำสั่งด้านบนบน macOS ARM64 และ Linux x64 ตามสถาปัตยกรรมจริง
ขั้นตอน fetch ตรวจ SHA-256 ของ CPython และไฟล์ wheel ที่กำหนดไว้
รวมถึงตรวจรายการ CycloneDX ใน rpds-py และซอร์ส Rust ที่จำเป็น 15 ชุด
เก็บไฟล์นำเข้าทั้ง 23 ไฟล์ต่อแพลตฟอร์มไว้สำหรับสร้างแบบออฟไลน์
ขั้นตอน exercise เพิ่มข้อความสัญญาอนุญาต Rust 31 รายการใน NOTICES.txt
รวมเงื่อนไขของ Unicode และ PyO3 โดยไม่คอมไพล์ซอร์ส และคัดลอกประกาศลิขสิทธิ์
ของ LibYAML และไลบรารีมาตรฐานของ Rust ที่ตรึงแฮชไว้จาก `validator/notices/`
ไปยังโฟลเดอร์ `notices/` ในไฟล์ tar รายงานของ Rust แยกตามแพลตฟอร์ม
ส่วนสัญญาอนุญาต MIT ของ Panda Suite อยู่ที่ `notices/panda-suite.txt`
ให้ตรวจข้อความเหล่านี้ใหม่เมื่อเปลี่ยน wheel ของ PyYAML หรือ rpds-py
ตัด Tcl/Tk เครื่องมือ GUI ensurepip ชุดทดสอบของ CPython และส่วนขยาย `_dbm`
ซึ่งลิงก์กับ Berkeley DB บน Linux ออกจากไฟล์ tar สำหรับเผยแพร่
จากนั้นลบพื้นที่สร้าง แล้วแตกไฟล์ในที่ใหม่
ทดสอบ CLI จากแพ็กเกจโดยไม่ใช้ Python ของระบบ หากกำหนดให้ต้องมี
ตัวตรวจสอบแต่หาไม่พบ การทดสอบต้องล้มเหลว การติดตั้งด้วย Node อย่างเดียว
ยังใช้ได้ และหากไม่มีตัวตรวจสอบให้ทำงานตามลำดับ

ทั้งงานสร้างและงานตรวจรวมต้องใช้รันเนอร์ที่ GitHub ให้บริการ งานตรวจรวมติดตั้ง wheel
ของ Linux ทั้งเจ็ดไฟล์จาก URL โดยตรวจแฮชทุกไฟล์ ไม่ใช้ดัชนี แคช หรือชุดที่ติดตั้งไว้
ตรวจแผน TAP ชื่อและจำนวนการทดสอบ และตัวระบุแพลตฟอร์ม กรณีไม่มีตัวตรวจสอบ
ต้องล้มเหลวเพียงครั้งเดียวด้วยสาเหตุที่กำหนด

ตรวจชื่อและเนื้อหาของไฟล์ทั้ง 176 ไฟล์ใน `deps/` ทั้งตอนสร้างและตรวจรวม
ตัดแถวของคำสั่ง jsonschema ที่ไม่ได้จัดส่งออกจาก RECORD ก่อนบรรจุ
หากต้องเปลี่ยน `DEPENDENCY_DIGESTS` ให้ตรวจไฟล์กับ wheel ที่ยืนยันแล้วโดยอิสระ
ตรวจ RECORD, INSTALLER และ REQUESTED แล้วใช้ `dependency_digest` กับเส้นทาง
สัมพัทธ์จาก `deps/` แยกแต่ละแพลตฟอร์มเมื่อข้อมูลนำเข้าหรือข้อมูลการติดตั้งเปลี่ยน

แต่ละแพลตฟอร์มต้องทดสอบ Node ครบชุดสองครั้งในโฮมใหม่พร้อมแพ็กเกจ v2.2.0 และ v2.3.0 ที่ตรวจแล้ว
ครั้งแรกไม่ใช้รันไทม์ ครั้งที่สองให้แตกไฟล์จาก tar ที่ตรงกับแฮชในใบรับรองผล
ลงในโฟลเดอร์ส่วนตัวใหม่ ต้องรันจำนวนเท่ากัน มากกว่าศูนย์ และไม่ข้ามการทดสอบ
ตรวจลำดับผลทดสอบ แผน TAP และตัวระบุรันไทม์ เก็บไฟล์ tar ใบรับรองผลและบันทึก TAP
ทั้งสี่ชุดจากรอบ CI และคอมมิตเดียวกัน พร้อม `lanes.json` ที่บันทึกค่า SHA-256
ของใบรับรองผลและบันทึกการทดสอบครบชุดทั้งสองครั้ง
ก่อนครบ 30 วัน ให้ผู้ตรวจอิสระตรวจที่มา LICENSE และ NOTICES.txt รวมถึง
ไฟล์ lib/python3.12/LICENSE.txt ที่ระบุปีลิขสิทธิ์ถึง 2023 ต่างจากปี 2022 ใน LICENSE
ตรวจเงื่อนไขของ HACL* แยกต่างหาก และยืนยันประกาศของ LibYAML กับไลบรารีมาตรฐานของ Rust ที่แนบมา
บันทึกชื่อผู้ตรวจ วันที่ แพลตฟอร์ม คอมมิต
ค่า SHA-256 และคำอนุมัติการแจกจ่ายแยกจากไฟล์ที่จะเผยแพร่
หากผลไม่ครบหรือไฟล์เปลี่ยน ให้ระงับทั้งสองชุดและทดสอบใหม่
เก็บ CLI และตัวตรวจสอบรุ่นเดิมที่เข้ากันไว้สำหรับย้อนกลับ
ลบเฉพาะโฟลเดอร์ของรุ่นที่เลิกใช้เมื่อยืนยันว่าไม่มีผู้ใช้แล้ว
