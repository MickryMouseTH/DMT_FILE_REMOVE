@echo off
REM ===========================================================================
REM install_service.bat - Install the PyInstaller-built DMT_FILE_REMOVE.exe as a
REM Windows service using NSSM (the Non-Sucking Service Manager).
REM
REM Why NSSM: the built exe is a plain console program and does not talk to the
REM Windows Service Control Manager. NSSM wraps it into a proper service and
REM handles auto-restart. Get it from https://nssm.cc and put nssm.exe on PATH
REM (or set NSSM=C:\path\to\nssm.exe before running).
REM
REM What it does:
REM   1. Copies dist\DMT_FILE_REMOVE.exe to an install dir
REM      (default %ProgramData%\DMT-FILE-REMOVE) so config + logs live beside it.
REM   2. Registers a service via NSSM, sets its working dir, and starts it.
REM
REM Run as Administrator:  install_service.bat
REM ===========================================================================
setlocal enabledelayedexpansion

cd /d "%~dp0"

if not defined SERVICE_NAME set "SERVICE_NAME=DMT_FILE_REMOVE"
if not defined INSTALL_DIR set "INSTALL_DIR=%ProgramData%\DMT-FILE-REMOVE"
set "APP_NAME=DMT_FILE_REMOVE"
set "SRC_BIN=%~dp0dist\%APP_NAME%.exe"

REM Require administrator privileges.
net session >nul 2>&1
if errorlevel 1 (
    echo ERROR: must run as Administrator. Right-click - Run as administrator. 1>&2
    exit /b 1
)

REM Locate nssm.
if not defined NSSM set "NSSM=nssm"
"%NSSM%" version >nul 2>&1
if errorlevel 1 (
    echo ERROR: nssm not found. Download from https://nssm.cc and add nssm.exe 1>&2
    echo        to PATH, or set NSSM=C:\path\to\nssm.exe before running. 1>&2
    exit /b 1
)

if not exist "%SRC_BIN%" (
    echo ERROR: built exe not found at %SRC_BIN% 1>&2
    echo        Build it first with: build.bat 1>&2
    exit /b 1
)

echo ==^> Installing binary to %INSTALL_DIR%
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
copy /y "%SRC_BIN%" "%INSTALL_DIR%\%APP_NAME%.exe" >nul

REM Preserve an existing config across re-installs.
if exist "%~dp0File_Remove_config.json" if not exist "%INSTALL_DIR%\File_Remove_config.json" (
    copy /y "%~dp0File_Remove_config.json" "%INSTALL_DIR%\" >nul
)

REM Remove any previous registration so re-running is idempotent.
"%NSSM%" stop "%SERVICE_NAME%" >nul 2>&1
"%NSSM%" remove "%SERVICE_NAME%" confirm >nul 2>&1

echo ==^> Registering service "%SERVICE_NAME%"
"%NSSM%" install "%SERVICE_NAME%" "%INSTALL_DIR%\%APP_NAME%.exe"
"%NSSM%" set "%SERVICE_NAME%" AppDirectory "%INSTALL_DIR%"
"%NSSM%" set "%SERVICE_NAME%" DisplayName "DMT File Remove"
"%NSSM%" set "%SERVICE_NAME%" Description "Scheduled file cleanup service (DMT_FILE_REMOVE)."
"%NSSM%" set "%SERVICE_NAME%" Start SERVICE_AUTO_START
"%NSSM%" set "%SERVICE_NAME%" AppStdout "%INSTALL_DIR%\logs\service.out.log"
"%NSSM%" set "%SERVICE_NAME%" AppStderr "%INSTALL_DIR%\logs\service.err.log"

echo ==^> Starting service
"%NSSM%" start "%SERVICE_NAME%"

echo.
echo ==^> Installed and started: %SERVICE_NAME%
echo     Config:  %INSTALL_DIR%\File_Remove_config.json
echo     Logs:    %INSTALL_DIR%\logs\
echo     Status:  sc query "%SERVICE_NAME%"
echo     Edit the config above, then: nssm restart "%SERVICE_NAME%"

endlocal
