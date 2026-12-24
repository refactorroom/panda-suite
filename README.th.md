# Panda Suite

[เว็บไซต์เอกสารและวิธีใช้งาน](https://refactorroom.github.io/panda-suite/)

เวอร์ชัน **2.2.0** · 32 skills ที่ใช้แยกกันได้

หากต้องการให้ผู้ใช้อนุมัติสเปกและแผนก่อนเริ่มพัฒนา โปรดดู[วิธีเปิดใช้ PANDA-ADLC](docs/usage.md#opt-into-the-development-lifecycle) โดยยังใช้แต่ละทักษะแยกกันได้ เมื่อเปิดใช้ PANDA-LOOP ระบบจะเปิดใช้ PANDA-ADLC โดยอัตโนมัติ

ก่อนอัปเดต โปรดอ่าน[บันทึกการเปลี่ยนแปลงและวิธีอัปเกรดเป็น v2.2.0](docs/v2.2.0.md) การอัปเดตปกติจะคงรายการเดิมไว้ หากต้องการใช้ Panda Clean ให้ติดตั้งเพิ่มแยกต่างหาก
Execute รายงาน **failed** หากยังมีข้อกำหนดที่ตรวจไม่ผ่าน หากไม่มีข้อผิดพลาดค้างอยู่
ใช้ **verified** เมื่อผ่านครบทุกข้อ **partially verified** เมื่อผ่านบางข้อแต่ยังตรวจไม่ครบ
และ **unverified** เมื่อยังไม่มีหลักฐานว่าผ่าน แยกสถานะการลงมือทำและผลตรวจโดยผู้ตรวจอิสระ
ทดสอบในโฟลเดอร์ว่าง สำรองโฟลเดอร์เดิมพร้อมไฟล์สถานะก่อนอัปเกรด และกู้คืนทั้งชุดหากต้องย้อนรุ่น

เวอร์ชัน 1.10.0 เพิ่มตัวเลือกหลังพบสาเหตุของบั๊ก ให้ Panda Plan เรียกใช้ทักษะที่เกี่ยวข้องโดยอัตโนมัติ และให้ผู้ตรวจแยกต่างหากตรวจงานก่อนส่งมอบเมื่อระบบรองรับและอนุญาต ดู [รายละเอียด v1.10.0](docs/v1.10.0.md)

เวอร์ชัน 1.9.0 แยก Panda Recon เป็น 2 skills: Panda Red (สแกน สำรวจขอบเขต ทดสอบใน lab และ bug bounty) และ Panda Blue (ล่าภัยคุกคาม วิเคราะห์เหตุการณ์ ตรวจยืนยันการแก้ไข และ `intel`) ดู [รายละเอียด v1.9.0](docs/v1.9.0.md)

เวอร์ชัน 1.8.0 เพิ่มโหมด `intel` ให้ Panda Recon ดึงข้อมูลช่องโหว่ล่าสุดพร้อมวันที่ (CVE, CISA KEV, EPSS, OSV, OWASP, ATT&CK)
และเทียบกับ dependency ของโปรเจกต์ ดู [รายละเอียด v1.8.0](docs/v1.8.0.md)

เวอร์ชัน 1.7.2 ปรับ Panda Plan ให้เชื่อมข้อกำหนด งาน และหลักฐานการตรวจสอบ
พร้อมระบุความพร้อมเริ่มงานและเกณฑ์ตรวจสอบก่อน release ดู [รายละเอียด v1.7.2](docs/v1.7.2.md)

เวอร์ชัน 1.7.1 เพิ่มเครดิตที่มาของ Buddhist Method จาก nai0om ผ่าน fork ของ akkaraponph
ดู [รายละเอียด v1.7.1](docs/v1.7.1.md)

เวอร์ชัน 1.7.0 เพิ่ม Panda Setup สำหรับเริ่มหรือเตรียมโปรเจกต์ให้พร้อมทำงานร่วมกับ agent
และ Panda Logo สำหรับออกแบบ ปรับปรุง ตรวจสอบ และจัดชุดไฟล์แบรนด์
ดู [รายละเอียด v1.7.0](docs/v1.7.0.md)

เวอร์ชัน 1.6.2 ปรับให้ Panda Plan และ Panda Execute ส่งต่อการเปลี่ยนขอบเขตงาน
ไปยังแผนที่บันทึกไว้ครบถ้วน และเพิ่มแนวทางเขียนเอกสารของ Panda Write สำหรับการจัดกลุ่ม
เอกสารตามเรื่อง การรักษารูปแบบ DOCX และการเขียนที่ชัดเจนโดยยึดหลักฐาน ดู
[รายละเอียด v1.6.2](docs/v1.6.2.md)

รุ่น 1.1.1 ก่อนหน้าปรับปรุง 6 skills ให้ตรวจ acceptance criteria นอกเหนือจาก tests ที่ผ่าน
แยกขอบเขต error ให้ชัดเจน และตรวจความสามารถเดิมก่อนเสนอสิ่งใหม่ ดู
[รายละเอียด v1.1.1 และผลตรวจสอบ](docs/v1.1.1.md) ยังไม่ได้รันการเปรียบเทียบ
พฤติกรรมโมเดลรอบใหม่

ดู [คู่มือใช้ครบทุก skill](docs/usage.md) สำหรับวิธีเรียกใช้ สิ่งที่ต้องเตรียม
ตัวอย่าง prompt ผลลัพธ์ที่คาดหวัง และขอบเขตสิทธิ์ของทั้ง 32 skills

ชุด Agent Skills สำหรับงานวิศวกรรมซอฟต์แวร์และการส่งมอบผลิตภัณฑ์ โดยมี
**Panda Lead** ช่วยเลือก workflow เท่าที่จำเป็น แต่ละ skill เรียกใช้แยกกันได้
ไม่มี server, database หรือระบบ multi-agent ที่จำเป็นต้องติดตั้งเพิ่ม

[English guide](README.md) · [สถาปัตยกรรม](docs/architecture.md) ·
[ผลตรวจสอบและข้อจำกัด](docs/verification.md)

## เลือก skill ให้ตรงงาน

| Skill | หน้าที่ |
| --- | --- |
| `panda-requirements` | กำหนดผู้ใช้ กฎธุรกิจ และ acceptance criteria |
| `panda-test` | ออกแบบ เพิ่ม รัน และประเมิน tests |
| `panda-impact` | วิเคราะห์ dependencies และ compatibility ก่อนเปลี่ยนระบบ |
| `panda-release` | เตรียมและประเมินความพร้อมของ release |
| `panda-cognitive` | ติดตามข้อจำกัด หลักฐาน และงานค้างเมื่อบริบทขาดหายหรือวิธีเดิมล้มเหลว |
| `panda-skill-lab` | สร้างและประเมิน skill โดยแยกผลจริงจากข้อสมมติ |
| `panda-invaris` | จัดการ harness และตรวจผล checks, challenges, mutations และ campaigns ของ Invaris |
| `panda-evaris` | ออกแบบและประเมินผลการทำงานของ agent และ skill ด้วย Evaris |
| `panda-lead` | เลือกและประสาน workflow ตามเป้าหมายและสิทธิ์ที่ได้รับ |
| `panda-git` | ตรวจสถานะ Git เลือกข้อความ Conventional Commit และทำ Git operations ตามสิทธิ์ที่อนุญาต |
| `panda-setup` | เริ่มโปรเจกต์ใหม่หรือเตรียมโปรเจกต์เดิมสำหรับการพัฒนาร่วมกับ agent โดยตรวจเวอร์ชันจากเอกสารทางการ ตั้งค่า AGENTS.md และ .gitignore และรันคำสั่งตรวจสอบจริง |
| `panda-clean` | แสดงรายการแคชของเครื่องมือให้เลือก และลบเฉพาะแคชที่เลือกหรือไฟล์ที่สร้างอัตโนมัติตามที่ระบุ |
| `panda-craft` | ประสาน skills ที่เลือกไว้ รักษาขอบเขตงาน และตรวจผลตาม acceptance criteria |
| `panda-design` | ออกแบบส่วนประกอบ React และ UX ด้วย shadcn/ui หรือ MUI ดู [คู่มือ](docs/panda-design.md) |
| `panda-logo` | ออกแบบ ปรับปรุง ตรวจสอบ และจัดชุดโลโก้ พร้อมไฟล์ SVG และ PNG ดู [คู่มือการใช้งาน](docs/panda-logo.md) |
| `panda-brainstorm` | สำรวจปัญหา สมมติฐาน ทางเลือก และ trade-off |
| `panda-research` | ค้นคว้าคำถามทางเทคนิคและตรวจข้อกล่าวอ้างจากหลักฐานที่อ้างอิงได้ |
| `panda-learn` | เรียนรู้ codebase จาก source จริง ติดตาม execution flow และฝึกทำความเข้าใจตามระดับที่ต้องการ |
| `panda-plan` | วางงานตามลำดับ พร้อม acceptance criteria และวิธีตรวจสอบ |
| `panda-execute` | ลงมือทำงานที่ได้รับอนุญาตและรายงานผลจริง |
| `panda-debugger` | วิเคราะห์สาเหตุจากหลักฐาน ใช้ skill ต้นฉบับ |
| `panda-security` | ตรวจความปลอดภัยของ code, dependencies, CI/CD, Agent Skills, MCP และ verification harness |
| `panda-red` | สแกนโค้ด สำรวจขอบเขตที่ได้รับอนุญาต ทดสอบใน lab และเตรียมรายงาน bug bounty |
| `panda-blue` | ล่าภัยคุกคามจาก log วิเคราะห์เหตุการณ์ ตรวจยืนยันการแก้ไข และดึงข้อมูลช่องโหว่ล่าสุดพร้อมวันที่ |
| `panda-perf` | วิเคราะห์ performance และ memory พร้อม optimization diff และหลักฐานการตรวจสอบ |
| `panda-review` | ตรวจข้อผิดพลาดสำคัญใน diff |
| `panda-simplify` | ลดความซับซ้อนโดยรักษาพฤติกรรมและข้อกำหนดสำคัญ |
| `panda-refactor` | วิเคราะห์ วางแผน และปรับโครงสร้างโค้ดโดยรักษาพฤติกรรม พร้อมตรวจสอบก่อนและหลังแก้ไข |
| `buddhist-method` | ใช้วินัยการคิดเมื่อต้องตรวจข้อเท็จจริง ตัดสินใจ หรือรับมือความไม่แน่นอน |
| `panda-write` | เขียน ตรวจทาน และปรับปรุงเอกสารวิศวกรรมและคู่มือนักพัฒนา |
| `panda-spec` | เขียน technical specification ภาษาไทยหรืออังกฤษ |
| `panda-manual` | เขียนคู่มือผู้ใช้จากพฤติกรรม UI ที่สังเกตได้หรือหลักฐานที่ให้มา |

คำถามอธิบาย function ไม่ควรสร้างแผนโครงการ การระดมความคิดไม่ใช่การอนุญาต
ให้แก้โค้ด และไม่ต้องโหลด Buddhist Method ในทุกขั้นตอน

## ติดตั้งจาก checkout นี้

เลือกวิธีเดียวเพื่อหลีกเลี่ยง skill ชื่อซ้ำ ใช้สาขา `main` สำหรับโค้ดที่รวมแล้ว หรือใช้ tag `v2.2.0` เมื่อเผยแพร่แล้ว ตามคำสั่ง clone ในคู่มือภาษาอังกฤษ
คำสั่งติดตั้งด้านล่างให้รันจาก checkout ในเครื่อง

Claude Code แบบไม่ติดตั้งถาวร:

```sh
claude --plugin-dir "$PWD"
```

จากนั้นใช้ `/panda-suite:panda-lead` หรือ `/panda-suite:panda-spec`

Codex แบบ local marketplace:

```sh
codex plugin marketplace add "$PWD"
codex plugin add panda-suite@panda-suite
```

เลือก skill จาก selector ของ host โดยผลการตรวจรุ่นเดิมที่มี 21 skillsใช้ชื่อ
`panda-suite:panda-lead` การอ่านแพ็กเกจและ discovery ผ่านแล้ว แต่ยังไม่ได้ทดสอบ
การติดตั้งถาวรและการเรียกโมเดลผ่าน plugin ใน session แบบ interactive

ติดตั้งเฉพาะ skill สำหรับ Codex ในโครงการอื่น:

```sh
python3 scripts/install-skills.py --destination /path/to/project/.agents/skills --skill panda-spec
```

หรือใช้ `--all` เพื่อติดตั้งทั้งชุด ต้องมี Python 3.10 ขึ้นไป ตัวติดตั้งจะปฏิเสธ
ชื่อที่มีอยู่แล้วและไม่เขียนทับ skill เดิม หากเกิด I/O error ระหว่างคัดลอก
ให้ตรวจ directory ที่สร้างใหม่ก่อนลองอีกครั้ง

Standalone Codex ใช้ `$panda-spec`; Claude Code ที่ติดตั้งไว้ใน
`$HOME/.claude/skills` ใช้ `/panda-spec` รายละเอียดการติดตั้งทุกแบบอยู่ใน
[คู่มือภาษาอังกฤษ](README.md)

## ติดตั้งและอัปเดต standalone skills ผ่าน npm

CLI ต้องใช้ Node.js 20 ขึ้นไป ใช้คำสั่งต่อไปนี้:

```sh
npx panda-suite@latest install --skill panda-plan --skill panda-execute
npx panda-suite@latest update
```

ใช้ `--all` แทน `--skill` เพื่อติดตั้งทั้งหมด ค่าเริ่มต้นคือ
`~/.agents/skills` หากใช้ตำแหน่งอื่นให้เพิ่ม `--destination /path/to/skills`
ในทั้งสองคำสั่ง แล้วรีสตาร์ตหรือรีเฟรช host เมื่ออัปเดตเสร็จ `@latest`
เลือกแพ็กเกจล่าสุดที่เผยแพร่แล้ว และ skills มาจากแพ็กเกจเวอร์ชันนั้น

### โปรไฟล์และการกู้คืนในซอร์ส v2.2.0

ตัวอย่างนี้ใช้ไฟล์ใน checkout รุ่นที่เผยแพร่แล้วอาจมีคำสั่งต่างกัน กำหนด SKILLS_DIR
เป็นโฟลเดอร์ทดลองแยกจากชุดทักษะที่ใช้งานจริงก่อน

```sh
node bin/panda-suite.js init --dry-run
node bin/panda-suite.js install --profile core --destination "$SKILLS_DIR" --dry-run
node bin/panda-suite.js update --profile architect --destination "$SKILLS_DIR" --dry-run
node bin/panda-suite.js doctor --destination "$SKILLS_DIR"
node bin/panda-suite.js rollback --destination "$SKILLS_DIR" --dry-run
```

เลือก --skill ซ้ำได้ หรือใช้ --all หรือ --profile เพียงแบบเดียว โปรไฟล์มี core (8),
architect (14 รวม core), security (5), docs-brand (4) และ full (32) การติดตั้ง
ด้วยโปรไฟล์เพิ่มเฉพาะรายการที่ขาด ส่วน update --profile จะอัปเดตรายการที่เลือกด้วย
การใช้ update อย่างเดียวคงชุดเดิมไว้ ไม่ลบทักษะอื่น แยกทักษะที่ติดตั้งผ่าน Python หรือปลั๊กอินออกจากชุดที่ CLI จัดการ

ใช้ init จากรากโครงการเพื่อตรวจเครื่องมือและการตั้งค่า ค่าเริ่มต้นคือ core ใน .agents/skills
ของโครงการโดยไม่สร้างไฟล์คำแนะนำ ใช้ --yes เพื่อรับค่าเริ่มต้น หรือ --non-interactive
เพื่อไม่ให้ถามเพิ่ม ใช้ --stub AGENTS.md หรือ --stub CLAUDE.md เพื่อสร้างไฟล์ที่ยังไม่มี
หลังติดตั้งสำเร็จเท่านั้น หากสร้างไม่ได้ ทักษะที่ติดตั้งแล้วยังคงอยู่ --dry-run ไม่เขียนไฟล์
หรือเรียกเครือข่ายจาก CLI ตั้ง PANDA_SUITE_SKIP_UPDATE_CHECK=1 เพื่อข้ามการตรวจรุ่น

การเปลี่ยนแปลงครั้งแรกจะย้าย .panda-suite-state.json จาก v1 เป็น v2 ซึ่ง CLI เก่าอาจอ่านไม่ได้
หากพบไฟล์ที่แก้เองหรือชื่อชนกับโฟลเดอร์นอกการจัดการ ระบบจะหยุด เก็บโฟลเดอร์ปลายทาง
พร้อมไฟล์สำรองส่วนตัว .panda-suite-<id>.json ที่อยู่ข้างกัน ระบบเก็บรุ่นก่อนหน้าเพียงหนึ่งรุ่น
การทำงานที่ไม่มีการเปลี่ยนแปลงจะไม่แทนที่สำเนานี้ ใช้ doctor เพื่อตรวจแบบอ่านอย่างเดียว
ตรวจผลตัวอย่างก่อนใช้ rollback โดยเอา --dry-run ออก ย้อนกลับได้ครั้งเดียว การย้อนการติดตั้ง
ครั้งแรกจะนำเฉพาะรายการที่ระบบเพิ่มและยังไม่ถูกแก้ไขออก ไฟล์คำแนะนำและไฟล์อื่นยังอยู่
ระหว่างเปลี่ยนโฟลเดอร์อาจเห็นทักษะต่างรุ่นกันหรือบางรายการหายไปชั่วคราว

หากถูกขัดจังหวะให้เก็บปลายทาง ไฟล์สำรอง ล็อก และ .panda-suite-transaction ไว้ทั้งหมด
ตรวจว่าไม่มีโปรเซสเขียนอยู่ เปรียบเทียบ intent.json, state.before, backup และแฮชของสถานะ
หากยืนยันว่าเสร็จแล้วให้คงรุ่นใหม่ หากยังไม่เสร็จให้คืนเฉพาะรายการของธุรกรรมนั้นพร้อมสถานะเดิม
หยุดเมื่อหลักฐานไม่พอ ห้ามลบล็อกหรือบันทึกธุรกรรมที่ยังตรวจสอบไม่ได้

ดู[ตารางการเรียกใช้](docs/invocation-matrix.md) และ[แนวทางทำงาน](docs/usage.md)
ข้อมูล invocation_mode, profile, token_budget และ capabilities เป็นคำแนะนำเมื่อโฮสต์ไม่รองรับ
user-only ต้องเรียกโดยตรง model-allowed เลือกวิเคราะห์งานเฉพาะได้ และ hybrid ต้องมีสิทธิ์ก่อนเขียน
การเลือกทักษะไม่ได้ให้สิทธิ์ดำเนินการภายนอกโดยอัตโนมัติ

## อัปเดต skills ที่ติดตั้งแล้ว

สำหรับ Codex ที่ใช้ Git marketplace ให้อัปเดต marketplace และ plugin:

```sh
codex plugin marketplace upgrade panda-suite
codex plugin add panda-suite@panda-suite
```

สำหรับ Claude Code ที่ใช้ Git marketplace:

```sh
claude plugin marketplace update panda-suite
claude plugin update panda-suite@panda-suite
```

หาก marketplace ใช้ local checkout ให้อัปเดต checkout เป็น release ที่ต้องการก่อน
แล้วรันคำสั่ง plugin ของ host หากใช้ `claude --plugin-dir` ให้เปิด Claude Code ใหม่
จาก checkout ที่อัปเดตแล้ว และ restart host หลังอัปเดต plugin

สำหรับ standalone skills ของ Codex, Claude Code หรือ host อื่น ให้อัปเดต checkout
ก่อน แล้วย้าย directory ของ skill เดิมไปเก็บสำรอง จากนั้นรัน installer จาก checkout
เพราะ installer ไม่เขียนทับ directory ที่มีอยู่ ตัวอย่างอัปเดต `panda-plan`
ระดับ user ของ Codex:

```sh
mkdir -p "$HOME/panda-skill-backups"
mv -i "$HOME/.agents/skills/panda-plan" "$HOME/panda-skill-backups/panda-plan"
python3 scripts/install-skills.py --destination "$HOME/.agents/skills" --skill panda-plan
```

หากชื่อสำรองมีอยู่แล้วให้เลือกชื่อใหม่ สำหรับ host อื่นให้ใช้ skills directory
ตามเอกสารของ host และทำซ้ำกับแต่ละ skill ที่ต้องการอัปเดต แล้ว restart หรือ refresh host

## ตัวอย่าง

```text
$panda-lead อธิบาย function นี้โดยอ้างอิง source code

$panda-security ตรวจ src และ dependency report ระบุ severity หลักฐานและวิธีแก้
ปกปิดค่า secrets ห้ามแก้ไฟล์หรือสแกนระบบภายนอก

$panda-perf วิเคราะห์ operation ที่ช้า เสนอ optimization diff โดยรักษาพฤติกรรม
ทดสอบด้วยข้อมูลจำลองที่ปลอดภัยและระบุข้อจำกัดของผลวัด

$panda-research ตรวจว่า SDK เวอร์ชันที่โครงการใช้รองรับ authentication flow หรือไม่
อ้างอิง source และเอกสารของเวอร์ชันนั้น ระบุสิ่งที่ยังไม่ทราบ ห้ามแก้โค้ด

$panda-write ตรวจทาน docs/integration-guide.md เทียบ implementation
แยกตรวจแต่ละ integration รายงานข้อแก้ไขโดยไม่แก้ไฟล์

$panda-plan วางแผนเพิ่ม rejection flow สำหรับ manager จาก requirements.md
ระบุ acceptance criteria และวิธีทดสอบ ยังไม่ต้องแก้โค้ด

$panda-debugger วิเคราะห์ว่าทำไม transfer สำเร็จแต่ยอดเงินไม่เปลี่ยน
แสดงหลักฐานและระดับความมั่นใจ ห้ามแก้โค้ด

$panda-spec เขียน Backend Technical Specification ภาษาไทย
แยกพฤติกรรมปัจจุบัน ข้อเสนอ และประเด็นที่ยังต้องตัดสินใจ
```

งานที่ขอให้ implement อย่างชัดเจนถือว่าอนุญาตให้แก้ไฟล์ที่เกี่ยวข้องแล้ว
ไม่ถามอนุมัติซ้ำโดยไม่มีเหตุผล แต่การเปลี่ยน scope สำคัญ การลบข้อมูล
การแก้ production การ deploy การ publish และผลกระทบต่อระบบภายนอก
ต้องมีสิทธิ์ครอบคลุมการกระทำนั้น

คู่มือ UI ต้องแยกสิ่งที่สังเกตจริงจากข้อมูลในเอกสาร หากไม่มี browser ให้ส่ง
draft ที่ระบุข้อจำกัด ห้ามสร้าง screenshot หรือผลทดสอบขึ้นเอง

## ตรวจสอบ

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/validate-skills.py
python3 scripts/vendor-upstreams.py
.venv/bin/python -m unittest discover -s tests -p 'test_tooling.py' -v
```

มี scenario สำหรับทุก skill พร้อม fixtures และผลการทดลองจริงใน
[evaluation guide](tests/evaluation.md) และ [ผลประเมิน](tests/results/2026-11-07/summary.md)
ผลเดิมมีข้อผิดพลาดด้าน Unicode แม้ผ่าน test ที่ให้มาครบ จึงไม่ได้อ้างว่า
ชุด skill ทำให้แม่นยำกว่า baseline หรือประหยัด token โดยไม่มีหลักฐาน

ในรุ่นเดิมที่มี 17 skills ทั้ง Research และ Write ผ่าน structural validation และ Codex discovery
ส่วน behavioral comparison ของ Research และ Write ยังเป็น **Not Run**
ใน v1.1.0 แก้ test restore เดิมให้ตรวจไฟล์ snapshot ที่ถูกต้อง และเพิ่ม regression
สำหรับ scenario และการติดตั้งแยกทุก skill ดู [รายงาน v1.1.0](docs/v1.1.0.md)
ดู [ผลตรวจ Research](docs/panda-research.md) และ [ผลปรับปรุง Write](docs/panda-write-refinement.md)

## ที่มาและ license

ใช้ไฟล์ต้นฉบับจาก [Panda Debugger](https://github.com/akkaraponph/panda-debugger)
ส่วนสกิล `buddhist-method` นำมาจาก fork
[akkaraponph/buddhist-method](https://github.com/akkaraponph/buddhist-method)
ขอขอบคุณผู้สร้างสกิลต้นฉบับ [nai0om/buddhist-method](https://github.com/nai0om/buddhist-method)
โดยเก็บ revision และ SHA-256 ของทั้งสองสกิลใน `upstream-lock.json`

ไฟล์ที่เขียนใหม่ของ Suite ใช้ MIT ส่วน Buddhist Method เก็บ MIT เดิมไว้
revision ของ Panda Debugger ที่ตรวจสอบไม่มีไฟล์ LICENSE เจ้าของอนุญาตให้
แจกจ่ายในแพ็กเกจ npm ของ Panda Suite แล้ว และไฟล์ส่วนนั้นไม่อยู่ใน MIT ของ Suite
ดู [รายละเอียด attribution และ license](SOURCE_NOTICES.md)

## ส่วนขยายที่จำเป็น

เพิ่ม `panda-requirements`, `panda-test`, `panda-impact`, `panda-release` และ `panda-skill-lab` พร้อม routing ใน Panda Lead รวมเป็น 16 skills โดย Panda Debugger และ Buddhist Method เป็น skill หลัก และเก็บเอกสารเทคนิคใน `references/` ของแต่ละ skill ดู [รายงานส่วนขยาย](docs/expansion.md) ไม่มีการ commit หรือ deploy

เพิ่ม `panda-research` สำหรับค้นคว้าคำถามทางเทคนิค รวมเป็น 17 skills ดู [ขอบเขตและผลตรวจสอบ](docs/panda-research.md)

เวอร์ชัน 1.2.0 เพิ่ม `panda-refactor` สำหรับปรับโครงสร้างโดยรักษาพฤติกรรม
ดู [แนวทางและการประเมิน candidate](docs/panda-refactor.md) การเปรียบเทียบพฤติกรรม
โมเดลยังเป็น **Not Run** แยกจากผลตรวจโครงสร้างแพ็กเกจ

เวอร์ชัน 1.3.0 เพิ่ม `panda-learn` ตามข้อเสนอ Codebase Learning & Engineering Mentor
เพื่อเรียนรู้ source จริง สร้าง mental model และติดตาม execution flow โดยไม่แก้ repository
รองรับการเรียนแบบมีคำถามทีละข้อ และตอบตรงโดยไม่บังคับ quiz หรือสร้างเอกสาร
ใช้ `$panda-suite:panda-learn` ใน Codex plugin หรือ `/panda-suite:panda-learn` ใน Claude plugin
ดู [วิธีใช้](docs/usage.md#panda-learn), [ผลเปรียบเทียบและข้อจำกัด](docs/panda-learn.md)
และ [release v1.3.0](docs/v1.3.0.md)

เวอร์ชัน 1.4.0 เพิ่ม `panda-craft` สำหรับประสาน skills ที่เลือกไว้อย่างชัดเจน
รักษาขอบเขตสิทธิ์ ส่งต่อหลักฐาน และตรวจผลตาม acceptance criteria โดยใช้ Iddhipāda 4
ดู [release v1.4.0](docs/v1.4.0.md) และ [ผลประเมิน](docs/panda-craft.md)
การทดลองหนึ่งคู่ผ่านทั้ง baseline และ Craft จึงยังไม่ยืนยันว่าดีกว่าวิธีเดิม
ปรับ path เฉพาะเครื่องในบันทึกเป็น relative path พร้อมเก็บคำอธิบาย provenance

เวอร์ชัน 1.5.0 เพิ่ม `panda-git` สำหรับข้อความ Conventional Commit และ Git operations
โดยตรวจ diff จริง แยกการเสนอข้อความจากการ commit และรักษางานที่ไม่เกี่ยวข้อง
ดู [release v1.5.0](docs/v1.5.0.md) และ [ผลประเมิน](docs/panda-git.md)

เวอร์ชัน 1.5.1 บันทึก spec ที่ .panda-suite/specs/ โดยปริยาย ดู [release notes](docs/v1.5.1.md)

เวอร์ชัน 1.6.0 ให้ `panda-plan` ถามให้ตรวจแผนและเลือกวิธีรัน `panda-execute` แบบ subagent-driven หรือ native
`panda-execute` ทำตามแผนที่บันทึกไว้อย่างเคร่งครัดจนครบทุก task และ `panda-write` ถามก่อนเดาข้อมูล ดู [release notes](docs/v1.6.0.md)

เวอร์ชัน 1.6.1 เพิ่มขอบเขตความปลอดภัยให้ `panda-git`: ไฟล์ขนาดใหญ่ต้องได้รับการยืนยันก่อนรวม, secrets จะไม่ถูก commit, และไฟล์ config หรือไฟล์ที่ควรอยู่ใน `.gitignore` ต้องแจ้ง path และขอการยืนยัน ดู [release notes](docs/v1.6.1.md)

## ตรวจสอบแบบอ่านอย่างเดียวในซอร์สรุ่นพัฒนา

ใช้ `node bin/panda-suite.js profiles list --json` เพื่อดูสมาชิกของแต่ละโปรไฟล์
และ `node bin/panda-suite.js explain panda-plan --json` เพื่อดูเงื่อนไขและทักษะที่ใช้ร่วมกัน
เพิ่ม `--destination "$SKILLS_DIR"` เพื่อดูสถานะที่ตัวติดตั้งจัดการ ซึ่งไม่ยืนยันว่าโฮสต์พบทักษะ
ใช้ `node bin/panda-suite.js doctor --json --destination "$SKILLS_DIR"` เพื่อตรวจไฟล์และสถานะกู้คืนโดยไม่แก้ไข

เมื่อติดตั้งชุดตรวจสอบแยกที่ตรงกับรุ่นและแพลตฟอร์มแล้ว ให้รัน
`node bin/panda-suite.js validate plan plan.md --root "$PWD" --json` จากรากโครงการจริง
หาก CLI อยู่ที่อื่นให้ใช้พาธเต็ม ไม่ต้องติดตั้ง Python ในระบบ ตัวตรวจสอบไม่รันคำสั่งในแผน
รหัส 0 รวมแผนเดิมที่ทำตามลำดับ รหัส 1 หมายถึงข้อมูลไม่ถูกต้องหรือพบปัญหา
รหัส 2 หมายถึงใช้คำสั่งผิด อ่านไฟล์ไม่ได้ หรือไม่มีเครื่องมือ ให้ตรวจด้วยตนเองเมื่อเครื่องมือไม่พร้อม
