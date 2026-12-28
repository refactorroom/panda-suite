# Protected publication and recovery

**Disabled by default.** Development checks are offline. Keep the production
workflow disabled until operators verify the external controls and a separately
authorized isolated rehearsal. No recorded test here establishes live delivery.

## Check the offline behavior

Run these from the repository root with Python 3.12, the development dependencies
and Node 20. The tests use disposable local repositories, an in-memory service
double, private Unix sockets and temporary state. The workflow test runs
fresh shells with Git restricted to file URLs. A lost npm reply leaves one
write visible. A new process resumes from the journal and a repeat downloads
the complete set again with zero writes. No test dispatches Actions.

```sh
python -m unittest discover -s tests -p 'test_publication.py'
python -m unittest discover -s tests -p 'test_remote_publication.py'
python -m unittest discover -s tests -p 'test_release_workflow.py'
python -m unittest discover -s tests -p 'test_release_parity.py'
```

The [tag rehearsal](verification.md#recover-an-interrupted-publication)
continues to use SQLite destinations without publication credentials. Its
successful result applies only to the local rehearsal.

## Admission and operator responsibilities

- The manual publish workflow has no token permissions. Restrict the
  panda-release-readers and panda-release-writers runner groups to reviewed
  workflows. Use fresh Linux runners. Require trusted stable tags, protected
  main, independent review of the panda-release-production environment,
  revocable policy and a separate external authority. Deny untrusted jobs
  access to the runners, sockets and mounts.
- Keep the exact read-only bundle under /mnt/panda-releases/bundles/TAG
  and the [external approval](verification.md#prepare-the-tag-rehearsal) under
  /mnt/panda-releases/approved/TAG.json. Review the repository, peeled commit,
  migration decision, licence approvals, detached record digest and channel
  before setting PANDA_RELEASE_TAG, PANDA_RELEASE_COMMIT and PANDA_RELEASE_SHA256.
  Keep PANDA_PUBLISH_ENABLED unset during development. Only an authorized
  operator may set it to true and dispatch the approved tag after all gates.
  The admission job passes its validated checksum to the protected job as
  PANDA_ADMITTED_SHA256. A missing value or a different current approval
  stops that job before cloning. The writer rechecks the exact tag, commit,
  approval, source and bundle before accessing any destination.
- The release must resolve to a public GitHub release for the exact protected
  tag. Verify its creation separately. The adapter never creates or moves a tag.
  It expects the existing npm package and checks a complete registry document.
  A denied or missing endpoint cannot authorize creation.
- Give every trusted publisher the same private, persistent /mnt/panda-publication
  directory, with durable SQLite commits and working POSIX locks. Keep it separate
  from rehearsal state. Back up journal.db and protect stable.lock against
  replacement. Concurrency groups alone cannot control other publishers.

## External service contract

The runner connects to local HTTP services through three protected Unix
sockets in /run/panda-release. This repository supplies the client. Operators
must provision and independently validate the services. There is no direct
credential fallback. Without these controls, keep publication disabled.

| Socket | Required behavior |
| --- | --- |
| admission.sock | GET /authority rechecks current external policy, environment, protected main and tag, peeled commit, record digest and exclusive writer. Return exactly the fields checked by authority in scripts/publish_remote.py. |
| writer.sock | Route only the admitted package, candidate tag, stable channel and assets. Enforce authorization, release identity, exclusion and the previous-value condition at delivery, including after a crash or expiration. Reject stale or ambiguous requests. |
| consumer.sock | Use a fresh independent read-only connection and verify the externally visible package, tags, release listing and downloads. Never accept mutations. |

Use the X-Panda-Upstream selector for control, npm, api or uploads. Bind
X-Panda-Repository, X-Panda-Tag, X-Panda-Commit, X-Panda-Record and X-Panda-Channel
to one independently authorized identity. On writes X-Panda-Previous carries
absent for conditional creation or the exact previously observed stable
version. The registry version and its candidate tag must be created together.
The service must check both in that operation. Allow only the intended HTTPS
origins for the npm registry, GitHub API, uploads and validated asset downloads.
Resolve download redirects inside the trusted service without forwarding
credentials to other origins. Return full uncached responses, X-Panda-Record
and X-Panda-Guard equal to exclusive-v2 on success. Reject partial inventories,
untrusted redirects and stale capabilities. Never log credentials or bodies.

### Bind a writer to one workflow attempt

This revision requires a coordinated service upgrade. Keep the writer disabled
while replacing the previous exclusive-v1 contract. The v1 approval file,
release record and credential-free SQLite rehearsal are unchanged.

1. Authenticate the job independently on each socket. Bind X-Panda-Run to
   GITHUB_RUN_ID.GITHUB_RUN_ATTEMPT and echo it on every response. A run ID
   identifies an attempt and grants no privileges by itself.
2. For GET /authority, check the live policy and return the exact JSON fields
   in `authority()`, including run, environment panda-release-production and
   generation. Return the same generation on each recheck of an active grant.
   Issue a strictly increasing positive 63-bit integer for every new grant
   across all writers of this channel. Invalidate all older grants.
3. On both writer and consumer requests, require X-Panda-Generation to match
   the current grant and echo it on success. Reject any mismatched attempt or
   stale generation at delivery, including a delayed request from a prior job.
   Enforce the previous-value condition and the complete 19-destination set
   when applying the final promotion. A failed check must have no effect.

The guard must cover every writer and pending operation across hosts. An
acknowledgement header alone cannot establish this. Before enabling a writer,
prove that alternate principals cannot mutate the channel, an expired writer
cannot deliver a late change and a concurrent release cannot supersede the
promotion checks. Require the service to reject stale preconditions and
revalidate the full staging set on promotion. Fail closed if the registry or
deployment lacks these guarantees.

## Inspect and resume

Read publication_attempts for the repository, channel, identity and next
action. Join events by tag, commit, record digest and attempt in row order.
Join publication_fences by tag and attempt for the workflow run and generation.
The first protected run creates this table alongside existing journal rows.
Keep the prior journal and initialize the external sequence above every grant
already issued. Fail closed on a reused workflow attempt or generation.
The paired npm intents commit atomically. The completion event and recovery
instruction also commit together. A replaced lock or journal stops the run.
Each event records destination, phase and expected and observed digests.
The combined npm request records both planned effects before delivery. The current
set has 19 destinations before latest. npm receives the retained tarball and
candidate tag. GitHub receives 15 other files, release.json and its detached
checksum. Nested, hidden and reserved names use panda-path- followed by the
lowercase hex of the original path bytes. Other simple names stay readable.
Reject a normalized, duplicate, missing or extra asset. Keep the same public,
non-prerelease GitHub release ID and each observed asset ID and size across
the writer and consumer. Stop on any channel change since admission, even if
the unexpected version is older than the candidate.

Every registry read exposing this version must show exactly the executable
mapping from `panda-suite` to `bin/panda-suite.js`. Stop on missing or changed
metadata even if the tarball and integrity match. Confirm actual CLI use separately
during public verification. The ten-minute monotonic budget covers repeated
admission, Git checks, retries and active relay I/O. Expiry shuts down the
socket. Treat any outstanding delivery as uncertain. This deadline bounds
transport waits, with local verification and cleanup still required.

Before changing latest, keep the same lock, run and generation. After writer
verification, open a fresh read-only consumer session. Require an independent
read of the predecessor, all 19 destinations, executable metadata and npm
integrity. Reconstruct and verify the bundle against the detached checksum.
Check release and asset identities and sizes against the writer. Require exactly
19 matched staged consumer receipts. Hold on any discrepancy or missing proof.
At delivery the service must atomically recheck the authority, main, release
identity, predecessor, metadata and all staged bytes under exclusion. Only then
may latest change as the last write. Start a separate fresh consumer afterwards,
verify the entire set and reread stable. If already promoted, skip writes and
repeat the full post-promotion check.

After interruption, disable writes and preserve the approved bytes, journal
and service history. Resolve denials, uncertain delivery and lost exclusion
at the service first. Obtain fresh authorization and resume the same workflow
on the same release identity with a fresh run attempt and generation.
Re-read all destinations and check for conflicts before resuming. Create the
npm version and candidate tag together only when both are absent. If exactly
one is present, stop and have the service operator investigate. The client
never writes the candidate tag separately. The service must independently
enforce the pair at delivery, even after a new grant.

A verified match needs no write. Stop on conflicting bytes or a newer stable
version. Reads have at most three observation attempts
and the publisher uses a ten-minute operation budget. After promotion, a
failed consumer check leaves the attempt incomplete. A repeat with matching
latest verifies consumers again without publication. Never rebuild, overwrite,
demote or unpublish as recovery.

Keep isolated testing separate from production. Use a disposable repository
and registry with distinct service identities, approvals, state and network
policy that cannot reach production. Isolate Git processes as well as
the three sockets. Admission runs `git ls-remote` for the production repository.
Use an isolated Git fixture with production egress denied for offline tests. The production dispatch is fixed to the
canonical identity. A separate authorized test deployment must isolate the
logical service routes and prove the isolation. Capture denied, interrupted,
resumed and repeat runs, redacted logs and independent download digests before
considering any live change.

## การเผยแพร่และกู้คืน

ปิดการเผยแพร่จริงไว้โดยไม่ตั้งค่า PANDA_PUBLISH_ENABLED ใช้คำสั่งทดสอบ
ด้านบนกับสภาพแวดล้อมชั่วคราวเท่านั้น การซ้อมด้วย SQLite ไม่ยืนยันผลบน
npm หรือ GitHub จริง ก่อนเปิดใช้งาน ผู้ดูแลต้องตรวจแท็กที่ได้รับการป้องกัน
คอมมิตบน main ชุดไฟล์เดิม ค่า SHA-256 หนังสืออนุมัติและสิทธิ์แจกจ่าย
ให้ผู้ตรวจอิสระอนุมัติสภาพแวดล้อมสำหรับการเผยแพร่ทุกครั้ง

แยกบริการอนุมัติ ผู้เขียนและผู้บริโภคตามตารางด้านบน ให้ผู้เขียนทุกเครื่อง
ใช้บันทึกถาวรร่วมกัน และบังคับสิทธิ์ผู้เขียนเพียงรายเดียวในขณะที่ปลายทาง
รับการเปลี่ยนแปลง หากป้องกันคำสั่งเก่าที่มาถึงล่าช้าไม่ได้ ให้ปิดการเขียนไว้
ทดสอบในระบบแยกที่ได้รับอนุญาต มีบัญชีและที่เก็บข้อมูลเฉพาะ และติดต่อระบบจริงไม่ได้
ห้ามส่งข้อมูลลับลงบันทึก

ตรวจค่า PANDA_ADMITTED_SHA256 จากขั้นอนุมัติให้ตรงกับค่าปัจจุบันก่อนเริ่มงาน
ปิดการเขียนจนกว่าจะใช้ exclusive-v2 ครบทุกบริการ ตรวจตัวตนของงานแยกจาก
X-Panda-Run ซึ่งระบุรหัสงานและครั้งที่รัน บริการอนุมัติออกหมายเลข generation
ที่เพิ่มขึ้นทุกครั้งที่ให้สิทธิ์ใหม่ และใช้หมายเลขเดิมเมื่อตรวจสิทธิ์เดิมซ้ำ
ตรวจ X-Panda-Generation เมื่อรับคำสั่งจริงและส่งค่ากลับทั้งฝั่งผู้เขียนและผู้อ่าน
ปฏิเสธคำสั่งล่าช้าทันทีเมื่อสิทธิ์หมดอายุ เก็บประวัติใน publication_fences
หากต้องทำต่อให้ขอสิทธิ์ใหม่ ใช้รอบงานใหม่กับชุดไฟล์เดิม ห้ามใช้หมายเลขเดิมซ้ำ
หยุดทันทีหากไฟล์ล็อก บันทึก รหัสไฟล์ที่ดาวน์โหลด ขนาดไฟล์ หรือค่า latest เปลี่ยน

สร้างเวอร์ชัน npm และแท็ก candidate พร้อมกันเมื่อยืนยันแล้วว่าทั้งคู่ยังไม่มีเท่านั้น
หากพบเพียงอย่างเดียว ให้หยุดและแจ้งผู้ดูแลบริการเพื่อตรวจสอบ ห้ามเขียนแท็ก candidate
แยกต่างหาก บริการต้องตรวจสอบทั้งคู่อีกครั้งเมื่อรับคำสั่งจริง แม้จะได้รับสิทธิ์ใหม่แล้ว

ก่อนเปลี่ยน latest ต้องอ่านกลับครบทั้ง 19 ปลายทาง ตรวจข้อมูล npm และ
ดาวน์โหลดไฟล์ GitHub เพื่อประกอบชุดเดิมและตรวจผลรวม หากงานหยุดกลางทาง
ให้เก็บชุดไฟล์ บันทึกและประวัติการล็อกไว้ ตรวจผลที่ปลายทางก่อนขออนุมัติใหม่
ทำต่อด้วยแท็กและคอมมิตเดิม ข้ามไฟล์ที่ตรงกัน หยุดเมื่อพบข้อมูลขัดแย้ง
หรือรุ่นที่ใหม่กว่า ห้ามสร้างชุดใหม่ เขียนทับ ลดรุ่นหรือลบรุ่นที่เผยแพร่แล้ว
หากอ่านกลับจากฝั่งผู้บริโภคไม่สำเร็จ ให้ถือว่างานยังไม่เสร็จ
เมื่อ latest ตรงแล้วให้ตรวจซ้ำโดยไม่เผยแพร่อีก


เมื่อพบรุ่นนี้ในทะเบียน ให้ตรวจว่ามีคำสั่ง `panda-suite` เพียงคำสั่งเดียวและชี้ไปที่
`bin/panda-suite.js` แม้แฮชจะตรงกันก็ต้องหยุดหากข้อมูลคำสั่งเปลี่ยน
การตรวจสิทธิ์ คำสั่ง Git การลองซ้ำ และการรับส่งข้อมูลใช้งบเวลาสิบนาทีร่วมกัน
เมื่อหมดเวลาให้ตัดการเชื่อมต่อแล้วตรวจสถานะจริงก่อนลองใหม่
การทดสอบออฟไลน์ต้องแยก Git รวมทั้ง `git ls-remote` และปิดเส้นทางไปยังระบบจริงด้วย


ก่อนเปลี่ยน latest ให้คงล็อก สิทธิ์ และรอบงานเดิม เปิดเซสชันใหม่ที่อ่านได้อย่างเดียว
ตรวจรุ่นเดิมและดาวน์โหลดผลลัพธ์ทั้ง 19 รายการอย่างอิสระ ตรวจข้อมูลคำสั่ง ค่าแฮช
และชุดไฟล์ที่ประกอบกลับ หากข้อมูลไม่ครบหรือไม่ตรงกันให้หยุด เมื่อส่งมอบให้บริการตรวจ
สิทธิ์ main รหัสรุ่น ข้อมูลแพ็กเกจ รุ่นเดิม และข้อมูลทั้งชุดอีกครั้งภายใต้ล็อกเดียวกัน
เปลี่ยน latest เป็นขั้นตอนเขียนสุดท้าย แล้วใช้เซสชันอ่านใหม่ตรวจทั้งชุดและอ่าน latest ซ้ำ
หากเป็นรุ่นที่ต้องการแล้ว ให้ตรวจอีกครั้งโดยไม่เขียน
