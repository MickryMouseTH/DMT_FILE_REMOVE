from concurrent.futures import ThreadPoolExecutor
from LogLibrary import Loguru_Logging, Load_Config
from datetime import datetime, timedelta
import time
import os

# ----------------------- Configuration Values -----------------------
Program_Name = "File_Remove"        # Program name for identification and logging.
Program_Version = "3.2.2"           # Program version used for file naming and logging.
# ---------------------------------------------------------------------

default_config = {
    "Directory": [  # รายการโฟลเดอร์ในการลบไฟล์
        {
            "Remove_Directory": "",
            "RemoveEnable": 0,
            "Remove_Time": 0,
            "AllowDeleteEnable": 0,
            "AllowDeleteFileName": "",
            "AllowDeleteFileType": "",
            "DeleteEnable": 0,
            "DeleteFileName": "",
            "DeleteFileType": "",
            "Delete_Time": 0
        }
    ],
    "Exclude_Directories": [
        ""
    ],
    "SkipFolder": 0,
    "DryRun": 0,   # 1 = แสดงรายการไฟล์ที่ "จะลบ" ใน log โดยไม่ลบจริง (ไว้ทดสอบ config)
    # Cron format: "minute hour day-of-month month day-of-week"
    #   ตัวอย่าง:
    #     "0 0 * * *"      => ทุกวัน เวลา 00:00
    #     "*/15 * * * *"   => ทุก ๆ 15 นาที
    #     "30 2 * * 1"     => ทุกวันจันทร์ เวลา 02:30
    #     "0 3 1 * *"      => วันที่ 1 ของทุกเดือน เวลา 03:00
    "Schedule": "0 0 * * *",
    "Log_Console": 1,
    "log_Level": "DEBUG",
    "log_Backup": 90,
    "Log_Size": "10 MB"
}

config = Load_Config(default_config, Program_Name)
logger = Loguru_Logging(config, Program_Name, Program_Version)

# Cache the worker count once at import time (file deletion is I/O bound).
CPU_COUNT = os.cpu_count() or 1
MAX_WORKERS = min(CPU_COUNT * 2, 32)


# ------------------------------------------------------------------------------
# Helper functions
# ------------------------------------------------------------------------------
def _normalize(path):
    """Normalize a path for reliable comparison (absolute, OS-cased, no trailing sep)."""
    return os.path.normcase(os.path.normpath(os.path.abspath(path)))


def _is_excluded(path, exclude_dirs):
    """Return True if `path` is, or lives under, any excluded directory.

    `exclude_dirs` must already be normalized via `_normalize`. Comparison is by
    path segment (not substring) so "/data/keep" never matches "/data/keep2".
    """
    norm = _normalize(path)
    for ex in exclude_dirs:
        if norm == ex or norm.startswith(ex + os.sep):
            return True
    return False


def _delete(file_path, dry_run, reason):
    """Delete a file (or, in dry-run, just report it). Returns True if handled."""
    if dry_run:
        logger.info(f"[DRY-RUN] Would delete {reason}: {file_path}")
        return True
    try:
        os.remove(file_path)
        logger.debug(f"Deleted {reason}: {file_path}")
        return True
    except OSError as e:
        logger.error(f"Error deleting {reason}: {file_path} - {e}")
        return False


def _matches(filename, name_part, file_type):
    """Match a filename against an optional substring and/or extension.

    At least one criterion (name_part or file_type) must be non-empty so that a
    blank configuration never matches every file (which would delete everything).
    """
    has_criteria = bool(name_part) or bool(file_type)
    if not has_criteria:
        return False
    name_ok = (not name_part) or (name_part in filename)
    type_ok = (not file_type) or filename.endswith(file_type)
    return name_ok and type_ok


# ------------------------------------------------------------------------------
# ฟังก์ชันสำหรับประมวลผลไฟล์ภายในโฟลเดอร์ พร้อมการ log ที่เหมาะสม
# ------------------------------------------------------------------------------
def process_file(file_path, directory, old_threshold, delete_old_threshold, exclude_dirs, skip_folder, generic_enabled, dry_run):
    # ข้ามไฟล์ที่อยู่ในโฟลเดอร์ exclude_dirs
    if _is_excluded(file_path, exclude_dirs):
        return

    try:
        file_time = datetime.fromtimestamp(os.path.getctime(file_path))
    except OSError as e:
        logger.error(f"Error getting creation time for {file_path}: {e}")
        return

    filename = os.path.basename(file_path)

    # เงื่อนไขที่ 1: Specific deletion (ไม่เช็ควันเวลา)
    if directory.get("AllowDeleteEnable", 0) == 1 and \
            _matches(filename, directory.get("AllowDeleteFileName", ""), directory.get("AllowDeleteFileType", "")):
        _delete(file_path, dry_run, "specific file (allow delete)")
        return

    # เงื่อนไขที่ 2: Specific old file deletion (เช็ควันเวลา)
    if directory.get("DeleteEnable", 0) == 1 and \
            _matches(filename, directory.get("DeleteFileName", ""), directory.get("DeleteFileType", "")):
        if file_time < delete_old_threshold:
            _delete(file_path, dry_run, "specific old file")
            return
        # ตรงชื่อแต่ยังไม่เก่าพอ -> ตกไปให้เงื่อนไขที่ 3 พิจารณาตามอายุทั่วไป

    # เงื่อนไขที่ 3: Generic deletion (เฉพาะเมื่อเปิด RemoveEnable และไม่ถูก skip โฟลเดอร์)
    if generic_enabled and not skip_folder and file_time < old_threshold:
        _delete(file_path, dry_run, "old file")


def delete_old_files(directory):
    """Walk a configured directory tree and remove files/empty folders per policy."""
    root = directory.get("Remove_Directory", "")
    if not root or not os.path.isdir(root):
        logger.warning(f"Skipping invalid or missing directory: {root!r}")
        return

    logger.info(f"Start processing directory: {root} with Remove_Time: {directory.get('Remove_Time', 0)} days")
    try:
        now = datetime.now()
        remove_time = int(directory.get("Remove_Time", 0))
        old_threshold = now - timedelta(days=remove_time)
        delete_old_threshold = now - timedelta(days=int(directory.get("Delete_Time", 0)))
        folder_skip_threshold = now - timedelta(days=remove_time + 1)
    except (ValueError, TypeError) as e:
        logger.error(f"Invalid time configuration for {root}: {e}")
        return

    # Generic (age-based) deletion runs only when explicitly enabled AND a sane
    # positive age is set. This guards against Remove_Time<=0 wiping every file.
    generic_enabled = int(directory.get("RemoveEnable", 0)) == 1 and remove_time > 0
    if int(directory.get("RemoveEnable", 0)) == 1 and remove_time <= 0:
        logger.warning(f"Generic deletion disabled for {root}: RemoveEnable=1 but Remove_Time={remove_time} (must be > 0).")

    logger.debug(f"Thresholds => old: {old_threshold}, delete_old: {delete_old_threshold}, folder_skip: {folder_skip_threshold}, generic_enabled: {generic_enabled}")
    # Normalize excludes once so the per-file check is a cheap segment comparison.
    exclude_dirs = [_normalize(e) for e in config.get("Exclude_Directories", []) if e]
    skip_folder_enabled = int(config.get("SkipFolder", 0)) == 1
    dry_run = int(config.get("DryRun", 0)) == 1
    if dry_run:
        logger.info(f"DRY-RUN mode enabled — no files will actually be deleted in {root}")

    # ---- Pass 1: collect every file together with its folder's skip flag ----
    tasks = []  # list of (file_path, skip_folder)
    for dirpath, dirnames, filenames in os.walk(root):
        # Prune excluded subfolders in-place so os.walk never descends into them.
        dirnames[:] = [d for d in dirnames if not _is_excluded(os.path.join(dirpath, d), exclude_dirs)]
        if _is_excluded(dirpath, exclude_dirs):
            continue

        skip_folder = False
        if generic_enabled and skip_folder_enabled and dirpath != root:
            try:
                folder_creation = datetime.fromtimestamp(os.path.getctime(dirpath))
                skip_folder = folder_creation > folder_skip_threshold
                if skip_folder:
                    logger.debug(f"Skipping generic deletion in folder (not old enough): {dirpath}")
            except OSError as e:
                logger.error(f"Error checking folder creation time for {dirpath}: {e}")

        for name in filenames:
            tasks.append((os.path.join(dirpath, name), skip_folder))

    # ---- Process all files in a single bounded thread pool (I/O bound) ----
    if tasks:
        logger.debug(f"Processing {len(tasks)} files in {root} using {MAX_WORKERS} threads.")
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = [
                executor.submit(
                    process_file, fp, directory, old_threshold,
                    delete_old_threshold, exclude_dirs, skip, generic_enabled, dry_run
                )
                for fp, skip in tasks
            ]
            for future in futures:
                try:
                    future.result()
                except Exception as e:
                    logger.error(f"Unhandled error processing a file in {root}: {e}")

    # ---- Pass 2: remove now-empty folders, bottom-up ----
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        if dirpath == root or _is_excluded(dirpath, exclude_dirs):
            continue
        try:
            if not os.listdir(dirpath):
                if dry_run:
                    logger.info(f"[DRY-RUN] Would delete empty subfolder: {dirpath}")
                else:
                    os.rmdir(dirpath)
                    logger.info(f"Deleted empty subfolder: {dirpath}")
        except OSError as e:
            logger.error(f"Error deleting empty subfolder: {dirpath} - {e}")

    logger.info(f"Completed processing directory: {root}")


def main():
    logger.info("Starting main deletion process for configured directories")
    # Process each top-level directory sequentially; parallelism happens at the
    # file level inside delete_old_files (avoids nested thread-pool explosion).
    for directory in config.get("Directory", []):
        try:
            delete_old_files(directory)
        except Exception as e:
            logger.error(f"General error in delete_old_files: {e}")
    logger.info("Main deletion process completed")


# ------------------------------------------------------------------------------
# Lightweight cron scheduler (no external dependency)
# Cron format: "minute hour day-of-month month day-of-week"
# Each field supports: *, value, a-b range, */step, a-b/step and comma lists.
# ------------------------------------------------------------------------------
def _parse_cron_field(field, min_val, max_val):
    """Expand one cron field into the set of integers it matches."""
    values = set()
    for part in field.split(","):
        part = part.strip()
        step = 1
        if "/" in part:
            rng, step_str = part.split("/", 1)
            step = int(step_str)
        else:
            rng = part
        if rng == "*":
            start, end = min_val, max_val
        elif "-" in rng:
            start_str, end_str = rng.split("-", 1)
            start, end = int(start_str), int(end_str)
        else:
            start = end = int(rng)
        if step <= 0:
            raise ValueError(f"Cron step must be positive, got: {part!r}")
        for value in range(start, end + 1, step):
            if min_val <= value <= max_val:
                values.add(value)
    if not values:
        raise ValueError(f"Cron field {field!r} produced no valid value in range {min_val}-{max_val}")
    return values


def validate_cron(expr):
    """Parse every field of a cron expression so malformed values fail fast.

    cron_match() short-circuits on the first non-matching field, so it cannot be
    relied on to validate the whole expression. This checks all five fields.
    """
    fields = expr.split()
    if len(fields) != 5:
        raise ValueError(f"Cron expression must have 5 fields, got: {expr!r}")
    bounds = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
    for field, (lo, hi) in zip(fields, bounds):
        _parse_cron_field(field, lo, hi)


def cron_match(expr, dt):
    """Return True if datetime `dt` (minute precision) matches the cron `expr`."""
    fields = expr.split()
    if len(fields) != 5:
        raise ValueError(f"Cron expression must have 5 fields, got: {expr!r}")
    minute_f, hour_f, dom_f, month_f, dow_f = fields

    if dt.minute not in _parse_cron_field(minute_f, 0, 59):
        return False
    if dt.hour not in _parse_cron_field(hour_f, 0, 23):
        return False
    if dt.month not in _parse_cron_field(month_f, 1, 12):
        return False

    # Day-of-week: cron uses 0 or 7 = Sunday, 1 = Monday ... 6 = Saturday.
    dows = {0 if d == 7 else d for d in _parse_cron_field(dow_f, 0, 7)}
    current_dow = dt.isoweekday() % 7  # Sun -> 0, Mon -> 1, ... Sat -> 6
    dom_ok = dt.day in _parse_cron_field(dom_f, 1, 31)
    dow_ok = current_dow in dows

    # Standard cron rule: if both day fields are restricted, either may match.
    if dom_f != "*" and dow_f != "*":
        return dom_ok or dow_ok
    return dom_ok and dow_ok


if __name__ == "__main__":
    schedule_expr = str(config.get("Schedule", "0 0 * * *")).strip()
    try:
        validate_cron(schedule_expr)  # parse every field up-front
        logger.info(f"Scheduler started with cron expression: {schedule_expr!r}")
    except ValueError as e:
        logger.error(f"Invalid Schedule expression {schedule_expr!r}: {e}. Falling back to '0 0 * * *'.")
        schedule_expr = "0 0 * * *"

    logger.info("Initial main execution")
    try:
        main()

        # Seed with the startup minute so an initial run that coincides with a
        # scheduled minute is not immediately repeated by the loop below.
        last_run_minute = datetime.now().replace(second=0, microsecond=0)
        while True:
            now = datetime.now().replace(second=0, microsecond=0)
            if now != last_run_minute:
                try:
                    if cron_match(schedule_expr, now):
                        last_run_minute = now
                        logger.info(f"Schedule matched at {now:%Y-%m-%d %H:%M}. Executing main task...")
                        main()
                except ValueError as e:
                    logger.error(f"Schedule evaluation error: {e}")
            time.sleep(20)
    except KeyboardInterrupt:
        logger.info("Received interrupt signal (Ctrl+C). Shutting down gracefully.")
