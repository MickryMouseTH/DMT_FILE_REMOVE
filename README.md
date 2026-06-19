# DMT_FILE_REMOVE

โปรแกรมลบไฟล์อัตโนมัติตามอายุไฟล์และเงื่อนไขที่กำหนด ทำงานเป็น service ตามตารางเวลาแบบ **cron** พร้อมระบบ logging ผ่าน Loguru

- **Version:** 3.2.2
- **ภาษา:** Python 3.8+
- **ไฟล์หลัก:** `DMT_FILE_REMOVE.py`
- **ไลบรารีช่วย:** `LogLibrary.py` (จัดการ config + logging)

---

## สารบัญ

- [ภาพรวมการทำงาน](#ภาพรวมการทำงาน)
- [การติดตั้ง](#การติดตั้ง)
- [การตั้งค่า (Configuration)](#การตั้งค่า-configuration)
- [ตัวอย่างไฟล์ config](#ตัวอย่างไฟล์-config)
- [ตารางเวลาแบบ Cron](#ตารางเวลาแบบ-cron)
- [ลำดับเงื่อนไขการลบไฟล์](#ลำดับเงื่อนไขการลบไฟล์)
- [การรันโปรแกรม](#การรันโปรแกรม)
- [Logging](#logging)
- [สถาปัตยกรรมภายใน](#สถาปัตยกรรมภายใน)
- [ข้อควรระวัง](#ข้อควรระวัง)
- [Changelog 3.1 → 3.2.2](#changelog-31--322)

---

## ภาพรวมการทำงาน

โปรแกรมจะ:

1. โหลด config จากไฟล์ `File_Remove_config.json` (สร้างอัตโนมัติจากค่า default หากยังไม่มี)
2. ตั้งค่า logger (console + ไฟล์ log แบบหมุนเวียน)
3. รัน `main()` หนึ่งครั้งทันทีตอนเริ่มโปรแกรม
4. เข้าสู่ loop ตรวจสอบเวลาทุก ๆ 20 วินาที และรัน `main()` อีกครั้งเมื่อเวลาปัจจุบันตรงกับ cron expression ใน config

ในแต่ละรอบ `main()` จะวนผ่านทุกโฟลเดอร์ใน `Directory` แล้ว:

- เดินสำรวจไฟล์ทั้งหมด (รวม subfolder) ด้วย `os.walk`
- ลบไฟล์ที่ตรงเงื่อนไข (โดยประมวลผลไฟล์แบบขนานด้วย thread pool)
- ลบโฟลเดอร์ย่อยที่ว่างเปล่าแบบ bottom-up

---

## การติดตั้ง

```bash
pip install loguru
```

> หมายเหตุ: เวอร์ชัน 3.2 **ไม่ต้องใช้** ไลบรารี `schedule` และ `croniter` อีกต่อไป — ระบบ cron ถูกเขียนขึ้นเองภายในโปรแกรม (ไม่มี dependency เพิ่ม)

---

## การตั้งค่า (Configuration)

ไฟล์ config: `File_Remove_config.json` (อยู่ในโฟลเดอร์เดียวกับสคริปต์ หรือข้าง ๆ ไฟล์ `.exe` หากถูก build ด้วย PyInstaller)

### ค่าระดับบนสุด

| Key | ชนิด | ค่าเริ่มต้น | คำอธิบาย |
|-----|------|-----------|----------|
| `Directory` | list | `[...]` | รายการโฟลเดอร์เป้าหมายและเงื่อนไขการลบ (ดูตารางถัดไป) |
| `Exclude_Directories` | list[str] | `[""]` | path ที่ต้องการข้าม (ใช้การจับคู่แบบ substring) |
| `SkipFolder` | int (0/1) | `0` | ถ้า `1` จะ **ข้ามการลบแบบทั่วไป (เงื่อนไขที่ 3)** ในโฟลเดอร์ย่อยที่เพิ่งสร้างใหม่ |
| `DryRun` | int (0/1) | `0` | ถ้า `1` จะ **แสดงรายการไฟล์ที่จะลบใน log โดยไม่ลบจริง** (ไว้ทดสอบ config อย่างปลอดภัย) |
| `Schedule` | str (cron) | `"0 0 * * *"` | ตารางเวลาทำงานรูปแบบ cron 5 ฟิลด์ |
| `Log_Console` | int (0/1) | `1` | เปิด/ปิด log ออกหน้าจอ |
| `log_Level` | str | `"DEBUG"` | ระดับ log: `DEBUG`/`INFO`/`WARNING`/`ERROR` |
| `log_Backup` | int | `90` | จำนวนวันที่เก็บไฟล์ log ย้อนหลัง |
| `Log_Size` | str | `"10 MB"` | ขนาดไฟล์ log สูงสุดก่อนหมุนไฟล์ใหม่ |

### ค่าภายในแต่ละรายการของ `Directory`

| Key | ชนิด | คำอธิบาย |
|-----|------|----------|
| `Remove_Directory` | str | path โฟลเดอร์เป้าหมาย |
| `RemoveEnable` | int (0/1) | เปิดเงื่อนไขที่ 3 (การลบแบบทั่วไปตามอายุ) — **ต้องเป็น `1`** ถึงจะลบไฟล์ทั่วไปตามอายุ |
| `Remove_Time` | int | อายุไฟล์ (วัน) สำหรับการลบแบบทั่วไป — ไฟล์เก่ากว่านี้จะถูกลบ (**ต้อง > 0**) |
| `AllowDeleteEnable` | int (0/1) | เปิดเงื่อนไขที่ 1: ลบไฟล์ตามชื่อ/นามสกุล **โดยไม่สนใจวันที่** |
| `AllowDeleteFileName` | str | ข้อความบางส่วนในชื่อไฟล์ที่ต้องตรง |
| `AllowDeleteFileType` | str | นามสกุลไฟล์ที่ต้องตรง (เช่น `.tmp`) |
| `DeleteEnable` | int (0/1) | เปิดเงื่อนไขที่ 2: ลบไฟล์ตามชื่อ/นามสกุล **เฉพาะที่เก่ากว่า** `Delete_Time` |
| `DeleteFileName` | str | ข้อความบางส่วนในชื่อไฟล์ที่ต้องตรง |
| `DeleteFileType` | str | นามสกุลไฟล์ที่ต้องตรง |
| `Delete_Time` | int | อายุไฟล์ (วัน) สำหรับเงื่อนไขที่ 2 |

> **ความปลอดภัย:** หาก `AllowDeleteFileName` และ `AllowDeleteFileType` **ว่างทั้งคู่** เงื่อนไขนั้นจะ **ไม่ทำงาน** (จะไม่ลบไฟล์ทั้งหมดโดยไม่ตั้งใจ) เช่นเดียวกับ `DeleteFileName`/`DeleteFileType`

---

## ตัวอย่างไฟล์ config

```json
{
    "Directory": [
        {
            "Remove_Directory": "D:/Logs/App",
            "RemoveEnable": 1,
            "Remove_Time": 30,
            "AllowDeleteEnable": 1,
            "AllowDeleteFileName": "temp",
            "AllowDeleteFileType": ".tmp",
            "DeleteEnable": 1,
            "DeleteFileName": "backup",
            "DeleteFileType": ".bak",
            "Delete_Time": 7
        }
    ],
    "Exclude_Directories": [
        "D:/Logs/App/keep"
    ],
    "SkipFolder": 0,
    "Schedule": "0 0 * * *",
    "Log_Console": 1,
    "log_Level": "INFO",
    "log_Backup": 90,
    "Log_Size": "10 MB"
}
```

---

## ตารางเวลาแบบ Cron

ฟิลด์ `Schedule` ใช้รูปแบบ cron มาตรฐาน 5 ฟิลด์:

```
┌───────────── minute        (0-59)
│ ┌─────────── hour          (0-23)
│ │ ┌───────── day-of-month  (1-31)
│ │ │ ┌─────── month         (1-12)
│ │ │ │ ┌───── day-of-week   (0-7, 0 หรือ 7 = อาทิตย์)
│ │ │ │ │
* * * * *
```

รองรับ: `*`, ค่าเดี่ยว, ช่วง `a-b`, สเต็ป `*/n`, `a-b/n` และลิสต์ `a,b,c`

| ตัวอย่าง | ความหมาย |
|----------|----------|
| `0 0 * * *` | ทุกวัน เวลา 00:00 |
| `*/15 * * * *` | ทุก ๆ 15 นาที |
| `30 2 * * 1` | ทุกวันจันทร์ เวลา 02:30 |
| `0 3 1 * *` | วันที่ 1 ของทุกเดือน เวลา 03:00 |
| `0 9-17 * * 1-5` | ทุกชั่วโมงเต็มระหว่าง 09:00–17:00 จันทร์–ศุกร์ |

> หากทั้งฟิลด์ day-of-month และ day-of-week ถูกกำหนด (ไม่ใช่ `*`) จะใช้กฎ cron มาตรฐาน คือ "ตรงเงื่อนไขใดเงื่อนไขหนึ่งก็พอ" (OR)

---

## ลำดับเงื่อนไขการลบไฟล์

โปรแกรมตรวจแต่ละไฟล์ตามลำดับนี้ — เมื่อไฟล์ถูกลบในขั้นใดขั้นหนึ่งแล้วจะหยุดทันที:

1. **เงื่อนไขที่ 1 — Allow Delete** (`AllowDeleteEnable = 1`)
   ลบทันทีหากชื่อ/นามสกุลตรง **โดยไม่สนใจอายุไฟล์**

2. **เงื่อนไขที่ 2 — Specific Old Delete** (`DeleteEnable = 1`)
   ลบหากชื่อ/นามสกุลตรง **และ** ไฟล์เก่ากว่า `Delete_Time` วัน

3. **เงื่อนไขที่ 3 — Generic Delete** (`RemoveEnable = 1` **และ** `Remove_Time > 0`)
   ลบหากไฟล์เก่ากว่า `Remove_Time` วัน
   - จะ **ไม่ทำงานเลย** ถ้า `RemoveEnable = 0` (ค่า default) — ป้องกันการลบไฟล์ทั่วไปโดยไม่ตั้งใจ
   - จะถูก **ปิดพร้อม log warning** ถ้า `Remove_Time <= 0` — ป้องกันการลบไฟล์ทั้งหมด (mass wipe)
   - จะถูกข้ามเฉพาะบางโฟลเดอร์ถ้า `SkipFolder = 1` และโฟลเดอร์นั้นยังใหม่อยู่

> อายุไฟล์คำนวณจาก **creation time** (`os.path.getctime`) ตามที่กำหนดตั้งแต่เวอร์ชัน 3.1

หลังประมวลผลไฟล์เสร็จ โฟลเดอร์ย่อยที่ว่างเปล่าจะถูกลบแบบ bottom-up (โฟลเดอร์ราก `Remove_Directory` จะไม่ถูกลบ)

---

## การรันโปรแกรม

```bash
python DMT_FILE_REMOVE.py
```

โปรแกรมจะรันค้างไว้เป็น service — กด `Ctrl+C` เพื่อหยุด
สามารถ build เป็น executable ด้วย PyInstaller ได้ (โปรแกรมตรวจจับ `sys.frozen` และวาง config/log ข้างไฟล์ `.exe` ให้อัตโนมัติ)

---

## Logging

- ไฟล์ log: `logs/File_Remove_3.2.2.log`
- หมุนไฟล์เมื่อถึงขนาด `Log_Size`, บีบอัดเป็น `.zip`, เก็บย้อนหลังตาม `log_Backup` วัน
- รูปแบบ: `time | level | thread.id | function | message`
- **การลบไฟล์/โฟลเดอร์ทุกครั้งถูกบันทึกที่ระดับ `INFO`** (audit trail) — ตั้ง `log_Level: INFO` ใน production จะเห็นเฉพาะรายการที่ถูกลบจริง ไม่มี DEBUG รายไฟล์ จึงเร็วและอ่านง่าย

---

## สถาปัตยกรรมภายใน

| ฟังก์ชัน | หน้าที่ |
|----------|---------|
| `Load_Config` (LogLibrary) | โหลด/สร้าง config, เติม key ที่ขาด, กันไฟล์ JSON เสีย |
| `Loguru_Logging` (LogLibrary) | ตั้งค่า sink ของ Loguru |
| `_is_excluded` / `_normalize` | ตรวจว่า path อยู่ใน exclude list หรือไม่ (เทียบแบบ path segment ไม่ใช่ substring) |
| `_delete` | ลบไฟล์จริง หรือรายงานใน DryRun พร้อม log ระดับ INFO |
| `_matches` | จับคู่ชื่อไฟล์กับ substring/นามสกุล (กันการ match ทุกไฟล์) |
| `process_file` | ตัดสินใจและลบไฟล์เดี่ยวตาม 3 เงื่อนไข |
| `delete_old_files` | เดินสำรวจ tree หนึ่งโฟลเดอร์, ลบไฟล์แบบขนาน, ลบโฟลเดอร์ว่าง |
| `main` | วนทุกโฟลเดอร์ใน config (แบบ sequential) |
| `_parse_cron_field` / `cron_match` | parser และ matcher สำหรับ cron |

**โมเดล concurrency:** โฟลเดอร์ระดับบนสุดถูกประมวลผลแบบ sequential ส่วนการลบไฟล์ภายในแต่ละ tree ทำแบบขนานด้วย `ThreadPoolExecutor` (จำนวน worker = `min(cpu*2, 32)`) — ออกแบบมาเพื่อหลีกเลี่ยง thread pool ซ้อนกันแบบ recursive ที่เคยทำให้จำนวน thread ระเบิด

---

## ข้อควรระวัง

- **โปรแกรมนี้ลบไฟล์จริงและถาวร** — ทดสอบ config บนโฟลเดอร์ทดลองก่อนใช้งานจริงเสมอ
- การลบแบบทั่วไป (เงื่อนไขที่ 3) จะทำงานเฉพาะเมื่อ `RemoveEnable = 1` **และ** `Remove_Time > 0` เท่านั้น (มี guard กันการลบทั้งหมด)
- `Exclude_Directories` เทียบแบบ **path segment** (normalize + เทียบทั้งโฟลเดอร์) — `/data/keep` จะไม่ไปโดน `/data/keep2` โดยไม่ตั้งใจ ควรใส่เป็น path เต็มของโฟลเดอร์
- บน Windows `getctime` คือเวลาสร้างไฟล์ แต่บน Unix อาจเป็น metadata change time
- หากไฟล์ config มี JSON เสีย โปรแกรมจะ fallback ไปใช้ค่า default แทน (มีแจ้งใน log)

---

## Changelog 3.1 → 3.2.2

### แก้บั๊ก
- **SkipFolder ใช้งานไม่ได้:** เดิมเปรียบเทียบ `str(...).lower() == 1` (string เทียบ int → เป็นเท็จเสมอ) ทำให้ฟีเจอร์ไม่เคยทำงาน → แก้เป็นการเทียบ integer
- **Thread pool ซ้อนแบบ recursive:** เดิม `process_directory` สร้าง `ThreadPoolExecutor` ใหม่ทุกระดับของ subfolder ทำให้จำนวน thread เพิ่มแบบทวีคูณและเสี่ยงค้าง → เปลี่ยนเป็น `os.walk` รวบรวมไฟล์แล้วใช้ pool เดียวต่อ tree
- **อันตรายลบไฟล์ทั้งหมด:** เดิมถ้า `AllowDeleteFileName`/`FileType` ว่าง เงื่อนไข `"" in filename` เป็นจริงเสมอ → เพิ่ม `_matches` ที่บังคับต้องมีเกณฑ์อย่างน้อยหนึ่งอย่าง
- **ตารางเวลาเดิมพัง:** `RunType` ค่า default เป็น `"MONTH,WEEK,DAY,HOUR,MINUTE"` ไม่ตรงกับ branch ใด ๆ, `.at(RunTime)` ได้ int แทน string, และ `RunType`/`RunTime` อาจ undefined หาก config โหลดล้มเหลว → แทนที่ทั้งหมดด้วยระบบ cron
- **KeyError จาก config เก่า:** เพิ่มการเติม key ที่ขาดใน `Load_Config` และจัดการไฟล์ JSON เสีย

### ปรับปรุง
- เพิ่ม **`RemoveEnable` flag** + guard `Remove_Time > 0` สำหรับเงื่อนไขที่ 3 — ป้องกันการลบไฟล์ทั่วไปโดยไม่ตั้งใจ และกัน mass wipe เมื่อ `Remove_Time <= 0`
- เพิ่ม `validate_cron()` ตรวจ cron ครบทุกฟิลด์ตอน startup + กัน step ≤ 0 และค่านอกช่วง
- กันการรัน `main()` ซ้ำตอน startup เมื่อบังเอิญตรงนาทีที่ schedule
- เปลี่ยนระบบตารางเวลาเป็น **cron** (`Schedule`) — ยืดหยุ่นกว่าและลบ dependency `schedule`
- ลบโค้ดที่ไม่ใช้ (`EXTRA_PROCESS_STATUS`, `Keep_Alive`, `global script_dir`, no-op assignment)
- จับ exception ให้เจาะจงขึ้น (`OSError`, `ValueError`) แทน `except Exception` กว้าง ๆ
- ตรวจสอบ path ที่ไม่มีอยู่จริงก่อนประมวลผล พร้อมรองรับ UTF-8 ในไฟล์ config

### 3.2.2
- **แก้ exclude จับคู่ผิด:** `_is_excluded` เดิมใช้ substring (`ex in path`) ทำให้ `/data/keep` ไปโดน `/data/keep2` → เปลี่ยนเป็นเทียบแบบ path segment (normalize + เทียบทั้งโฟลเดอร์)
- **เพิ่ม DryRun mode:** `DryRun: 1` แสดงรายการไฟล์ที่จะลบใน log โดยไม่ลบจริง — ทดสอบ config ได้ปลอดภัย
- **ลบไฟล์ log ที่ระดับ INFO:** บันทึกการลบจริงเป็น audit trail + ตัด DEBUG รายไฟล์ที่ซ้ำซ้อนออก → เร็วขึ้นใน production
- **รับ Ctrl+C:** ปิดโปรแกรมอย่างนุ่มนวล (log "Shutting down") แทนการโยน traceback
