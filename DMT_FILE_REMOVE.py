from concurrent.futures import ThreadPoolExecutor
from LogLibrary import Loguru_Logging, Load_Config
from datetime import datetime,timedelta
import multiprocessing
import schedule
import time
import sys
import os

# ----------------------- Configuration Values -----------------------
Program_Name = "File_Remove"        # Program name for identification and logging.
Program_Version = "3.0"            # Program version used for file naming and logging.
# ---------------------------------------------------------------------

# Determine the directory of the script or executable.
if getattr(sys, 'frozen', False):
    script_dir = os.path.dirname(sys.executable)
else:
    script_dir = os.path.dirname(os.path.abspath(__file__))

default_config = {
    "Directory": [  # รายการโฟลเดอร์ในการลบไฟล์
        {
            "Remove_Directory": "",
            "Remove_Time": 0,
            "AllowDeleteEnable": "false",
            "AllowDeleteFileName": "",
            "AllowDeleteFileType": "",
            "DeleteEnable": "false",
            "DeleteFileName": "",
            "DeleteFileType": "",
            "Delete_Time": 0
        },
        {
            "Remove_Directory": "",
            "Remove_Time": 0,
            "AllowDeleteEnable": "false",
            "AllowDeleteFileName": "",
            "AllowDeleteFileType": "",
            "DeleteEnable": "false",
            "DeleteFileName": "",
            "DeleteFileType": "",
            "Delete_Time": 0
        }
    ],
    "Exclude_Directories": [
        ""
    ],
    "SkipFolder": "false",
    "RunType": "MONTH,WEEK,DAY,HOUR,MINUTE",
    "RunTime": "00:00:00",
    "Log_Console": 1,
    "log_Level": "DEBUG",
    "log_Backup": 90,
    "Log_Size": "10 MB"
}

config = Load_Config(default_config, Program_Name, script_dir)
logger = Loguru_Logging(config, Program_Name, Program_Version, script_dir)

EXTRA_PROCESS_STATUS = []

# ------------------------------------------------------------------------------
# ฟังก์ชันสำหรับประมวลผลไฟล์ภายในโฟลเดอร์ พร้อมการ log ที่เหมาะสม
# ------------------------------------------------------------------------------
def process_file(file_path, directory, old_threshold, delete_old_threshold, exclude_dirs, skip_folder):
    logger.debug(f"Starting processing file: {file_path}")
    # ข้ามไฟล์ที่อยู่ในโฟลเดอร์ exclude_dirs
    if any(ex_dir and ex_dir in file_path for ex_dir in exclude_dirs):
        logger.debug(f"Skipping file in excluded folder: {file_path}")
        return

    file_deleted = False
    try:
        mod_time = datetime.fromtimestamp(os.path.getmtime(file_path))
        logger.debug(f"File modification time for {file_path}: {mod_time}")
    except Exception as e:
        logger.error(f"Error getting modification time for {file_path}: {e}")
        return
    filename = os.path.basename(file_path)
    logger.debug(f"Filename: {filename}")

    # เงื่อนไขที่ 1: Specific deletion (ไม่เช็ควันเวลา)
    if str(directory.get("AllowDeleteEnable", "false")).lower() == "true":
        logger.debug("Checking AllowDelete condition")
        if directory.get("AllowDeleteFileName", "") in filename and filename.endswith(directory.get("AllowDeleteFileType", "")):
            try:
                os.remove(file_path)
                logger.debug(f"Deleted specific file (allow delete): {file_path}")
                file_deleted = True
            except Exception as e:
                logger.error(f"Error deleting specific file (allow delete): {file_path} - {e}")

    # เงื่อนไขที่ 2: Specific old file deletion (เช็ควันเวลา)
    if not file_deleted and str(directory.get("DeleteEnable", "false")).lower() == "true":
        logger.debug("Checking DeleteEnable condition")
        if directory.get("DeleteFileName", "") in filename and filename.endswith(directory.get("DeleteFileType", "")):
            if mod_time < delete_old_threshold:
                try:
                    os.remove(file_path)
                    logger.debug(f"Deleted specific old file: {file_path}")
                    file_deleted = True
                except Exception as e:
                    logger.error(f"Error deleting specific old file: {file_path} - {e}")
            else:
                logger.debug(f"File {file_path} does not exceed delete threshold ({delete_old_threshold})")

    # เงื่อนไขที่ 3: Generic deletion (เฉพาะเมื่อไม่ถูก skip โฟลเดอร์)
    if not file_deleted and (not skip_folder):
        logger.debug("Checking generic deletion condition")
        if mod_time < old_threshold:
            try:
                os.remove(file_path)
                logger.debug(f"Deleted old file: {file_path}")
            except Exception as e:
                logger.error(f"Error deleting old file: {file_path} - {e}")
        else:
            logger.debug(f"File {file_path} is not older than old_threshold ({old_threshold})")

def process_directory(path, directory, old_threshold, delete_old_threshold, folder_skip_threshold, exclude_dirs):
    logger.debug(f"Entering processing path: {path} with thresholds old: {old_threshold}, delete_old: {delete_old_threshold}, folder_skip: {folder_skip_threshold}")
    skip_folder = False
    try:
        folder_creation = datetime.fromtimestamp(os.path.getctime(path))
        logger.debug(f"Folder creation time for {path}: {folder_creation}")
        if str(config.get("SkipFolder", "false")).lower() == "true" and folder_creation > folder_skip_threshold:
            skip_folder = True
            logger.debug(f"Skipping generic deletion in folder (not old enough): {path} (Creation: {folder_creation}, Threshold: {folder_skip_threshold})")
    except Exception as e:
        logger.error(f"Error checking folder creation time for {path}: {e}")

    entries = []
    try:
        with os.scandir(path) as it:
            for entry in it:
                entries.append(entry)
        logger.debug(f"Scanned {len(entries)} entries in directory: {path}")
    except Exception as e:
        logger.error(f"Error scanning directory {path}: {e}")

    # ประมวลผลไฟล์ในโฟลเดอร์
    for entry in entries:
        try:
            if entry.is_file(follow_symlinks=False):
                logger.debug(f"Processing file: {entry.path}")
                process_file(entry.path, directory, old_threshold, delete_old_threshold, exclude_dirs, skip_folder)
        except Exception as e:
            logger.error(f"Error processing file in {path}: {e}")

    # รวบรวม subfolder ที่ต้องประมวลผล (ยกเว้นโฟลเดอร์ที่อยู่ใน exclude_dirs)
    subdirectories = []
    for entry in entries:
        try:
            if entry.is_dir(follow_symlinks=False):
                if entry.path in exclude_dirs:
                    logger.debug(f"Skipping excluded folder: {entry.path}")
                    continue
                subdirectories.append(entry)
        except Exception as e:
            logger.error(f"Error retrieving subdirectory in {path}: {e}")

    # หากพบ subdirectory ให้ใช้ ThreadPoolExecutor เพื่อประมวลผลแบบขนาน
    if subdirectories:
        cpu_cores = multiprocessing.cpu_count()
        logger.debug(f"Found {len(subdirectories)} subdirectories in {path}. Using {cpu_cores} threads for parallel processing.")
        with ThreadPoolExecutor(max_workers=cpu_cores) as executor:
            futures = []
            for subdir in subdirectories:
                logger.debug(f"Submitting subdirectory {subdir.path} for processing")
                futures.append(executor.submit(process_directory, subdir.path, directory, old_threshold, delete_old_threshold, folder_skip_threshold, exclude_dirs))
            for future in futures:
                future.result()
        # ลบ subdirectory ที่ว่างเปล่า (ถ้ามี)
        for subdir in subdirectories:
            try:
                if not os.listdir(subdir.path):
                    os.rmdir(subdir.path)
                    logger.info(f"Deleted empty subfolder: {subdir.path}")
                else:
                    logger.debug(f"Subfolder {subdir.path} is not empty, skipping deletion")
            except Exception as e:
                logger.error(f"Error deleting empty subfolder: {subdir.path} - {e}")
    logger.debug(f"Completed processing path: {path}")

def delete_old_files(directory):
    logger.info(f"Start processing directory: {directory['Remove_Directory']} with Remove_Time: {directory['Remove_Time']} days")
    try:
        now = datetime.now()
        old_threshold = now - timedelta(days=int(directory['Remove_Time']))
        delete_old_threshold = now - timedelta(days=int(directory['Delete_Time']))
        folder_skip_threshold = now - timedelta(days=int(directory['Remove_Time']) + 1)
        logger.debug(f"Calculated thresholds => old_threshold: {old_threshold}, delete_old_threshold: {delete_old_threshold}, folder_skip_threshold: {folder_skip_threshold}")
        exclude_dirs = config.get("Exclude_Directories", [])
        process_directory(directory['Remove_Directory'], directory, old_threshold, delete_old_threshold, folder_skip_threshold, exclude_dirs)
        logger.info(f"Completed processing directory: {directory['Remove_Directory']}")
    except Exception as e:
        logger.error(f"General error in delete_old_files: {e}")

def Keep_Alive():
    logger.debug('Keep Alive')

def main():
    logger.info("Starting main deletion process for configured directories")
    # Cache the CPU count to avoid repeated calls.
    CPU_COUNT = os.cpu_count() or 1
    MAX_WORKERS_IO = min(CPU_COUNT * 2, 32)
    logger.debug(f"CPU_COUNT = {CPU_COUNT}, MAX_WORKERS_IO = {MAX_WORKERS_IO}")
    with ThreadPoolExecutor(max_workers=MAX_WORKERS_IO) as executor:
        executor.map(delete_old_files, config['Directory'])
    logger.info("Main deletion process completed")

def monthly_task():
    current_time = datetime.now()
    logger.debug(f"Monthly task check at {current_time}")
    if current_time.day == config.get("Day", 1) and current_time.strftime("%H:%M") == config.get("RunTime", "00:00"):
        logger.info("Monthly schedule matched. Executing main task...")
        main()

if __name__ == "__main__":
    try:
        RunTime = config.get('RunTime', '00:00:00')
        RunType = config.get('RunType', 'MINUTE').upper()
        logger.debug(f"Scheduling config: RunTime={RunTime}, RunType={RunType}")
    except Exception as e:
        logger.error(f'Error loading scheduling config: {e}')

    logger.info("Setting up schedule based on RunType configuration")
    if RunType == 'DAY':
        logger.info(f'Start Remove Every Day at Run time : {RunTime}')
        schedule.every().day.at(RunTime).do(main)
    elif RunType == 'HOUR':
        logger.info(f'Start Remove Every {int(RunTime)} Hour(s)')
        schedule.every(int(RunTime)).hours.do(main)
    elif RunType == 'MINUTE':
        logger.info(f'Start Remove Every {int(RunTime)} Minute(s)')
        schedule.every(int(RunTime)).minutes.do(main)
    elif RunType == 'WEEK':
        logger.info(f'Start Remove Every Week at Day {RunTime} Run Time {RunTime}')
        schedule.every().week.at(RunTime).do(main)
    elif RunType == 'MONTH':
        logger.info(f'Start Remove Every Month at Run Time {RunTime}')
        schedule.every().minute.do(monthly_task)
    else:
        logger.error('Invalid RunType in configuration')

    schedule.every(300).seconds.do(Keep_Alive)
    logger.info("Initial main execution")
    main()

    while True:
        schedule.run_pending()
        time.sleep(10)
